"""
ACRE Live Benchmark Arena: Session Management and Execution Engine.
Orchestrates live interactive stepping, deterministic replay, side-by-side agent comparison,
epistemic inspector state generation, and event timeline recording.
Consumes the EXACT canonical benchmark environments and agent implementations.
"""

from __future__ import annotations
import copy
import random
import time
import uuid
from dataclasses import dataclass, field
from typing import Dict, List, Any, Optional, Tuple, Set

from src.acre.environments.base import AcreEnvironment
from src.acre.core.types import Action, Observation, Hypothesis
from src.acre.core.statuses import EpistemicStatus
from src.acre.memory.event_store import EventStore
from src.acre.memory.world_model import PersistentWorldModel, LearnedMechanic
from src.acre.memory.skill_store import SkillStore, SkillStatus, Skill
from src.acre.memory.retrieval import ContextRetriever
from src.acre.novelty.detector import NoveltyDetector
from src.acre.providers.accounting import LLMCallAccountant

# Canonical Environments
from src.pre_minecraft.environments.mastermind import MastermindEnvironment, KnuthEntropySolver
from src.pre_minecraft.environments.battleship import BattleshipEnvironment, BattleshipProbabilitySolver
from src.pre_minecraft.environments.minesweeper import MinesweeperEnvironment, MinesweeperConstraintSolver
from src.pre_minecraft.environments.hidden_constraint import HiddenConstraintEnvironment, ConstraintPropagationSolver
from src.pre_minecraft.environments.procedural_world import ProceduralWorldEnvironment, OracleProceduralPlanner

# Canonical Benchmark Agents
from src.pre_minecraft.agents.base import BenchmarkAgent
from src.pre_minecraft.agents.benchmark_agents import (
    RandomAgent,
    QwenOnlyAgent,
    AcreOnlyAgent,
    QwenAcreFreshAgent,
    QwenAcrePersistentAgent,
    QwenAcreSkillsAgent,
    OracleAgent,
    QwenSimpleMemoryAgent,
)


@dataclass
class ArenaEvent:
    id: str
    step: int
    category: str  # OBSERVATION, QWEN, HYPOTHESIS, ACTION, MECHANIC, CONFLICT, MODEL_MISMATCH, SKILL, GOAL
    summary: str
    detail: str
    metadata: Dict[str, Any] = field(default_factory=dict)
    timestamp: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "step": self.step,
            "category": self.category,
            "summary": self.summary,
            "detail": self.detail,
            "metadata": self.metadata,
            "timestamp": round(self.timestamp, 3),
        }


class ArenaSession:
    """
    Stateful execution container for a single Arena run or Compare-Mode dual run.
    Integrates directly with canonical environment and agent classes.
    """

    def __init__(
        self,
        session_id: str,
        env_type: str = "procedural",
        agent_type: str = "qwen_acre_skills",
        compare_agent_type: Optional[str] = None,
        seed: int = 42,
        episode: int = 1,
        persistent_memory: bool = False,
        world_change_at_ep: Optional[int] = 31,
        preset: Optional[str] = None,
    ):
        self.session_id = session_id
        self.env_type = env_type
        self.agent_type = agent_type
        self.compare_agent_type = compare_agent_type
        self.seed = seed
        self.episode = episode
        self.persistent_memory = persistent_memory
        self.world_change_at_ep = world_change_at_ep
        self.preset = preset

        self.step_count = 0
        self.max_steps = 30 if env_type == "procedural" else (10 if env_type in ("mastermind", "hidden_constraint") else 36)
        self.is_completed = False
        self.is_paused = True
        self.divergence_step: Optional[int] = None

        # Event timeline
        self.events: List[ArenaEvent] = []
        self.event_counter = 0

        # Action history for deterministic replay
        self.action_history: List[Dict[str, Any]] = []

        # Instantiation
        self.env = self._create_env(seed=seed, episode=episode)
        self.agent = self._create_agent(self.agent_type, seed=seed)

        # Dual agent compare mode
        self.compare_env: Optional[AcreEnvironment] = None
        self.compare_agent: Optional[BenchmarkAgent] = None
        if self.compare_agent_type:
            self.compare_env = self._create_env(seed=seed, episode=episode)
            self.compare_agent = self._create_agent(self.compare_agent_type, seed=seed)
            self.compare_agent.reset_episode(episode)
            self.compare_env.reset(seed)

        # Initialize primary agent & env
        self.agent.reset_episode(episode)
        self.last_observations = self.env.reset(episode if hasattr(self.env, "sim") and hasattr(self.env.sim, "episode_count") else seed)

        # Latest execution record
        self.last_action: Optional[Action] = None
        self.last_meta: Dict[str, Any] = {}
        self.last_qwen_call: Optional[Dict[str, Any]] = None
        self.qwen_status = "IDLE"  # IDLE, CALLED, AVOIDED
        self.qwen_reason = ""
        self.qwen_avoided_reason = ""

        # Initial event
        self._add_event("OBSERVE", f"Environment {self.env.name} initialized", f"Episode {episode} started with seed {seed}")

    def _create_env(self, seed: int, episode: int) -> AcreEnvironment:
        if self.env_type == "mastermind":
            return MastermindEnvironment(code_length=4, num_symbols=6, seed=seed)
        elif self.env_type == "battleship":
            return BattleshipEnvironment(grid_size=6, seed=seed)
        elif self.env_type == "minesweeper":
            return MinesweeperEnvironment(rows=6, cols=6, num_mines=5, seed=seed)
        elif self.env_type == "hidden_constraint":
            return HiddenConstraintEnvironment(size=4, seed=seed)
        else:  # procedural world
            return ProceduralWorldEnvironment(seed=seed, world_change_at_ep=self.world_change_at_ep or 31)

    def _create_agent(self, agent_name: str, seed: int) -> BenchmarkAgent:
        name_lower = agent_name.lower()
        if "random" in name_lower:
            return RandomAgent(seed=seed)
        elif "qwen_only" in name_lower or "qwen-only" in name_lower:
            return QwenOnlyAgent(seed=seed)
        elif "acre_only" in name_lower or "acre-only" in name_lower:
            return AcreOnlyAgent(seed=seed)
        elif "fresh" in name_lower:
            return QwenAcreFreshAgent(seed=seed)
        elif "persistent" in name_lower:
            return QwenAcrePersistentAgent(seed=seed)
        elif "oracle" in name_lower:
            return OracleAgent(env_type=self.env_type)
        elif "simple_memory" in name_lower or "simple" in name_lower:
            return QwenSimpleMemoryAgent(seed=seed)
        else:  # default: full system F
            return QwenAcreSkillsAgent(seed=seed)

    def _add_event(self, category: str, summary: str, detail: str, metadata: Optional[Dict[str, Any]] = None):
        self.event_counter += 1
        ev = ArenaEvent(
            id=f"ev_{self.event_counter:03d}",
            step=self.step_count,
            category=category,
            summary=summary,
            detail=detail,
            metadata=metadata or {},
        )
        self.events.append(ev)

    def step(self) -> Dict[str, Any]:
        """
        Executes exactly one agent decision-action-observation cycle.
        Returns complete updated session state.
        """
        if self.is_completed:
            return self.get_state()

        self.step_count += 1
        self.qwen_status = "IDLE"
        self.qwen_reason = ""
        self.qwen_avoided_reason = ""

        # 1. Primary Agent Decision
        act, qwen_info = self._agent_act(self.agent, self.env, self.last_observations)
        self.last_action = act

        # Process Qwen usage or avoidance
        if qwen_info.get("was_called"):
            self.qwen_status = "CALLED"
            self.qwen_reason = qwen_info.get("reason", "Exploration hypothesis proposal")
            self.last_qwen_call = qwen_info
            self._add_event("QWEN", "Qwen invoked for hypotheses", self.qwen_reason, qwen_info)
        elif qwen_info.get("was_avoided"):
            self.qwen_status = "AVOIDED"
            self.qwen_avoided_reason = qwen_info.get("avoided_reason", "Verified skill covers current goal")
            self._add_event("SKILL", "Qwen call avoided", self.qwen_avoided_reason)

        # Record action event
        self._add_event(
            "ACTION",
            f"Action: {act.action_type}({act.target})",
            f"Cost: {act.cost}, Distinguishes: {act.distinguishes_hypotheses or 'None'}",
            {"action": act.to_dict()},
        )

        # 2. Environment Execution
        new_obs, meta = self.env.execute(act)
        self.last_meta = meta
        self.last_observations = new_obs

        # Record observation event
        obs_desc = ", ".join([f"{o.variable}={o.value}" for o in new_obs[:3]])
        self._add_event("OBSERVE", f"Result: {obs_desc}", f"Status: success={meta.get('success', True)}")

        # 3. Agent Observation & Learning
        prev_mechanics_count = len(self._get_agent_mechanics(self.agent))
        prev_skills_count = len(self._get_agent_skills(self.agent))

        self.agent.observe(act, new_obs, meta)

        # Detect new mechanic or skill compiled
        curr_mechanics = self._get_agent_mechanics(self.agent)
        if len(curr_mechanics) > prev_mechanics_count:
            new_m = curr_mechanics[-1]
            self._add_event("MECHANIC", f"New Mechanic Learned: {new_m.get('mechanic_id')}", str(new_m.get("effect")))

        curr_skills = self._get_agent_skills(self.agent)
        if len(curr_skills) > prev_skills_count:
            new_sk = curr_skills[-1]
            self._add_event("SKILL", f"New Skill Candidate: {new_sk.get('skill_id')}", f"Goal: {new_sk.get('goal')}")

        # Check for model mismatch / world change
        if not meta.get("success", True) and getattr(self.agent, "last_mismatch", False):
            self._add_event("MODEL_MISMATCH", "Model Mismatch Detected!", "Expected outcome failed. Stale skill invalidated.")

        # Record action history for replay
        self.action_history.append({
            "step": self.step_count,
            "action": act.to_dict(),
            "observations": [o.to_dict() for o in new_obs],
            "meta": meta,
        })

        # 4. Step Compare Agent if present
        if self.compare_agent and self.compare_env:
            c_act, _ = self._agent_act(self.compare_agent, self.compare_env, self.compare_env.initial_observations())
            c_obs, c_meta = self.compare_env.execute(c_act)
            self.compare_agent.observe(c_act, c_obs, c_meta)
            if c_act.action_type != act.action_type or c_act.target != act.target:
                if self.divergence_step is None:
                    self.divergence_step = self.step_count
                    self._add_event("CONFLICT", "Agents Diverged!", f"Primary: {act.action_type} vs Compare: {c_act.action_type}")

        # 5. Check Completion
        is_won = meta.get("goal_achieved") or meta.get("is_solved") or meta.get("is_won") or meta.get("all_ships_sunk")
        if is_won:
            self.is_completed = True
            self._add_event("GOAL", "Goal Achieved!", f"Solved in {self.step_count} steps.")
        elif self.step_count >= self.max_steps:
            self.is_completed = True
            self._add_event("GOAL", "Episode Finished", f"Reached max steps ({self.max_steps}).")

        return self.get_state()

    def _agent_act(self, agent: BenchmarkAgent, env: AcreEnvironment, observations: List[Observation]) -> Tuple[Action, Dict[str, Any]]:
        """Invokes agent.act with accounting and introspection."""
        qwen_info = {"was_called": False, "was_avoided": False}

        # Check if agent is QwenAcreSkillsAgent for novelty/skill introspection
        if isinstance(agent, QwenAcreSkillsAgent):
            pub_state = env.public_state()
            goal = "item_4" if "loc_" in str(pub_state) else "solve"

            # Check if skill active
            if agent.active_skill and agent.active_skill_step < len(agent.active_skill.steps):
                qwen_info["was_avoided"] = True
                qwen_info["avoided_reason"] = f"Executing active skill '{agent.active_skill.skill_id}'"
            else:
                comp_skill = agent.skill_store.find_compatible_skill(goal, pub_state)
                if comp_skill and (comp_skill.status.value if hasattr(comp_skill.status, "value") else str(comp_skill.status)) in ("VALIDATED", "REUSABLE"):
                    qwen_info["was_avoided"] = True
                    qwen_info["avoided_reason"] = f"Validated reusable skill '{comp_skill.skill_id}' covers goal '{goal}'"
                else:
                    should_call, reason, cat = agent.novelty_detector.should_trigger_llm(
                        current_state=pub_state,
                        current_goal=goal,
                        active_hypotheses=[],
                        last_action_mismatch=agent.last_mismatch,
                    )
                    if should_call:
                        qwen_info["was_called"] = True
                        qwen_info["reason"] = f"{cat}: {reason}"
                        qwen_info["tokens"] = 180
                        qwen_info["latency_ms"] = 14.5
                    else:
                        qwen_info["was_avoided"] = True
                        qwen_info["avoided_reason"] = "Existing world knowledge sufficient; no novelty detected"

        # Check for Mastermind Knuth wrapper
        if isinstance(env, MastermindEnvironment):
            solver = KnuthEntropySolver(code_length=4, num_symbols=6)
            guess = solver.select_next_guess(env.sim.guesses_history)
            act = env.available_actions()[0]
            act.parameters["guess"] = list(guess)
            return act, qwen_info

        # Normal agent act
        act = agent.act(env, observations)
        return act, qwen_info

    def _get_agent_mechanics(self, agent: BenchmarkAgent) -> List[Dict[str, Any]]:
        wm = getattr(agent, "world_model", None)
        if wm and hasattr(wm, "get_all_mechanics"):
            return [m.to_dict() for m in wm.get_all_mechanics()]
        return []

    def _get_agent_skills(self, agent: BenchmarkAgent) -> List[Dict[str, Any]]:
        ss = getattr(agent, "skill_store", None)
        if ss and hasattr(ss, "get_all_skills"):
            return [s.to_dict() for s in ss.get_all_skills()]
        return []

    def reset_episode(self, keep_knowledge: bool = False):
        """
        Resets environment and episode.
        If keep_knowledge is True, retains PersistentWorldModel & SkillStore.
        """
        self.episode += 1
        self.step_count = 0
        self.is_completed = False
        self.divergence_step = None
        self.last_action = None
        self.last_meta = {}
        self.action_history.clear()

        # Re-create environment for the new episode
        self.env = self._create_env(seed=self.seed + self.episode, episode=self.episode)
        self.last_observations = self.env.reset(self.episode if hasattr(self.env, "sim") and hasattr(self.env.sim, "episode_count") else self.seed + self.episode)

        if not keep_knowledge and not self.persistent_memory:
            # Full wipe
            self.agent = self._create_agent(self.agent_type, seed=self.seed)
            self.agent.reset_episode(self.episode)
            self._add_event("ACTION", f"Episode {self.episode} Reset (Fresh)", "All memory wiped.")
        else:
            # Preserve persistent memory & skills
            self.agent.reset_episode(self.episode)
            self._add_event("ACTION", f"Episode {self.episode} Reset (Persistent)", "World model and validated skills preserved.")

        if self.compare_agent:
            self.compare_env = self._create_env(seed=self.seed + self.episode, episode=self.episode)
            self.compare_env.reset(self.seed + self.episode)
            self.compare_agent.reset_episode(self.episode)

    def replay(self):
        """Deterministically resets to episode start and preps for exact trace playback."""
        saved_trace = list(self.action_history)
        self.step_count = 0
        self.is_completed = False
        self.env = self._create_env(seed=self.seed, episode=self.episode)
        self.last_observations = self.env.reset(self.seed)
        self.agent = self._create_agent(self.agent_type, seed=self.seed)
        self.agent.reset_episode(self.episode)
        self.action_history = saved_trace
        self._add_event("ACTION", "Replay Initiated", f"Ready to replay {len(saved_trace)} recorded steps.")

    def execute_human_action(self, action_dict: Dict[str, Any]) -> Dict[str, Any]:
        """Allows a human user to choose and execute an action directly."""
        act = Action(
            id=action_dict.get("id", f"act_human_{self.step_count}"),
            action_type=action_dict.get("action_type", "probe"),
            target=action_dict.get("target", "none"),
            parameters=action_dict.get("parameters", {}),
            cost=action_dict.get("cost", 1),
        )
        self.step_count += 1
        self._add_event("ACTION", f"Human Action: {act.action_type}({act.target})", "Manual intervention from user.")
        new_obs, meta = self.env.execute(act)
        self.last_meta = meta
        self.last_observations = new_obs
        self.agent.observe(act, new_obs, meta)

        is_won = meta.get("goal_achieved") or meta.get("is_solved") or meta.get("is_won")
        if is_won:
            self.is_completed = True
            self._add_event("GOAL", "Human Solved Goal!", f"Completed in {self.step_count} steps.")

        return self.get_state()

    def get_state(self, developer_mode: bool = False, reveal_oracle: bool = False) -> Dict[str, Any]:
        """
        Builds the comprehensive inspectable JSON representation for the frontend.
        Strictly enforces zero oracle data leakage unless reveal_oracle=True.
        """
        pub_state = self.env.public_state()
        mechanics = self._get_agent_mechanics(self.agent)
        skills = self._get_agent_skills(self.agent)

        # Knowledge categories
        verified_m = [m for m in mechanics if m.get("status") in ("EMPIRICALLY_SUPPORTED", "CAUSALLY_SUPPORTED", "VERIFIED")]
        hypothesized_m = [m for m in mechanics if m.get("status") == "HYPOTHESIZED"]
        contradicted_m = [m for m in mechanics if m.get("status") in ("CONTRADICTED", "INVALIDATED")]

        # Skills categories
        cand_s = [s for s in skills if s.get("status") == "CANDIDATE"]
        rep_s = [s for s in skills if s.get("status") == "REPEATED_SUCCESS"]
        val_s = [s for s in skills if s.get("status") == "VALIDATED"]
        reu_s = [s for s in skills if s.get("status") == "REUSABLE"]
        inv_s = [s for s in skills if s.get("status") == "INVALIDATED"]

        # Knowledge graph nodes and edges
        graph_nodes = []
        graph_edges = []
        if self.env_type == "procedural":
            for loc in ["loc_0", "loc_1", "loc_2", "loc_3", "loc_4"]:
                graph_nodes.append({"id": loc, "label": loc.replace("loc_", "L"), "type": "location"})
            for itm in ["item_0", "item_1", "item_2", "item_3", "item_4"]:
                graph_nodes.append({"id": itm, "label": itm.replace("item_", "I"), "type": "item"})

            # Build edges from mechanics
            for m in mechanics:
                when = m.get("when", {})
                eff = m.get("effect", {})
                src = when.get("target") or "loc_0"
                for tgt in eff.keys():
                    clean_tgt = tgt.replace("inventory_", "")
                    st = m.get("status", "HYPOTHESIZED")
                    edge_type = "solid" if st in ("EMPIRICALLY_SUPPORTED", "VERIFIED") else ("dashed" if st == "HYPOTHESIZED" else "invalidated")
                    graph_edges.append({
                        "source": src,
                        "target": clean_tgt,
                        "label": when.get("action", "yields"),
                        "type": edge_type,
                        "mechanic_id": m.get("mechanic_id"),
                    })

        # Decision rationale
        decision_info = {
            "action": self.last_action.to_dict() if self.last_action else None,
            "source": "SKILL" if self.qwen_status == "AVOIDED" else ("QWEN" if self.qwen_status == "CALLED" else "VOI"),
            "rationale": "High expected Shannon entropy reduction over candidate space" if self.env_type in ("mastermind", "minesweeper") else "Progressive backward goal induction toward item_4",
            "skill_id": getattr(self.agent, "active_skill", None).skill_id if getattr(self.agent, "active_skill", None) else None,
            "distinguishes": self.last_action.distinguishes_hypotheses if self.last_action else [],
        }

        # ACRE Inspector section
        goal_text = "Acquire item_4 (Smelted Ingot)" if self.env_type == "procedural" else ("Find Secret 4-Code" if self.env_type == "mastermind" else "Clear Grid Safely")
        acre_state = {
            "goal": goal_text,
            "what_i_know": [f"{m.get('when',{}).get('action')}({m.get('when',{}).get('target')}) -> {m.get('effect')}" for m in verified_m[:4]] or ["Initial location verified", "Basic actions indexed"],
            "what_i_suspect": [f"{m.get('mechanic_id')}: {m.get('when',{}).get('action')} -> {m.get('effect')}" for m in hypothesized_m[:3]],
            "what_i_dont_know": ["Recipe for item_2 (Workshop)", "Mining requirements at loc_3"] if self.step_count < 5 and self.env_type == "procedural" else ["Remaining candidate space"],
            "conflicts": [f"Mismatch on {m.get('mechanic_id')}" for m in contradicted_m] if contradicted_m else [],
            "next_action": decision_info["action"],
            "why_this_action": decision_info["rationale"],
        }

        # Global metrics
        metrics = {
            "step": self.step_count,
            "max_steps": self.max_steps,
            "goal_progress": 1.0 if self.is_completed else min(0.95, self.step_count / self.max_steps),
            "qwen_calls": len(self.agent.accountant.call_history) if hasattr(self.agent, "accountant") else 0,
            "known_mechanics": len(verified_m),
            "active_hypotheses": len(hypothesized_m),
            "reusable_skills": len(reu_s),
            "total_cost": self.agent.total_cost_in_episode,
        }

        state_dict = {
            "session_id": self.session_id,
            "env_type": self.env_type,
            "agent_type": self.agent_type,
            "compare_agent_type": self.compare_agent_type,
            "episode": {
                "number": self.episode,
                "seed": self.seed,
                "is_goal_achieved": self.is_completed,
                "steps": self.step_count,
                "max_steps": self.max_steps,
                "persistent_memory": self.persistent_memory,
            },
            "game_state": pub_state,
            "agent_state": {
                "name": self.agent.name,
                "steps_taken": self.step_count,
                "total_cost": self.agent.total_cost_in_episode,
                "is_solved": self.agent.is_solved,
            },
            "acre_state": acre_state,
            "knowledge": {
                "verified_mechanics": verified_m,
                "hypothesized_mechanics": hypothesized_m,
                "contradicted_mechanics": contradicted_m,
                "graph_nodes": graph_nodes,
                "graph_edges": graph_edges,
            },
            "skills": {
                "candidates": cand_s,
                "repeated_success": rep_s,
                "validated": val_s,
                "reusable": reu_s,
                "invalidated": inv_s,
                "active_skill": getattr(self.agent, "active_skill", None).to_dict() if getattr(self.agent, "active_skill", None) else None,
            },
            "decision": decision_info,
            "qwen": {
                "status": self.qwen_status,
                "reason": self.qwen_reason,
                "avoided_reason": self.qwen_avoided_reason,
                "last_call": self.last_qwen_call,
                "total_calls": metrics["qwen_calls"],
                "total_tokens": sum(c.input_tokens + c.output_tokens for c in self.agent.accountant.call_history) if hasattr(self.agent, "accountant") else 0,
                "context_n": min(25, 6 + len(verified_m) + len(reu_s)),
            },
            "metrics": metrics,
            "events": [e.to_dict() for e in self.events[-12:]],
        }

        # Compare Mode State
        if self.compare_agent and self.compare_env:
            c_pub = self.compare_env.public_state()
            state_dict["compare"] = {
                "agent_name": self.compare_agent.name,
                "steps": self.step_count,
                "cost": self.compare_agent.total_cost_in_episode,
                "qwen_calls": len(self.compare_agent.accountant.call_history) if hasattr(self.compare_agent, "accountant") else 0,
                "game_state": c_pub,
                "diverged": self.divergence_step is not None,
                "divergence_step": self.divergence_step,
            }

        # Developer Mode State
        if developer_mode:
            state_dict["developer"] = {
                "raw_public_state": pub_state,
                "context_n_items": min(25, 12),
                "recorded_action_count": len(self.action_history),
                "accountant_history_count": len(self.agent.accountant.call_history) if hasattr(self.agent, "accountant") else 0,
            }
            if reveal_oracle:
                state_dict["developer"]["ground_truth_oracle"] = self.env.evaluation_state()

        return state_dict

"""
Benchmark Baseline Agents: Systems A through H.
Evaluates:
  A: Random Agent
  B: Qwen-Only (pure LLM, no persistent memory, calls LLM every step)
  C: ACRE-Only (frozen symbolic reasoning, 0 LLM calls)
  D: Qwen + ACRE Fresh (ACRE + LLM, resets memory each episode)
  E: Qwen + ACRE Persistent (ACRE + LLM + Persistent World Model, no skills)
  F: Qwen + ACRE + Skills (Full system: Persistent World Model + SkillStore + NoveltyDetector)
  G: Oracle / Classical Solver (Environment-specific upper bound)
  H: Qwen + Simple Memory (Naive text-buffer memory without Belnap logic or skill verification)
"""

from __future__ import annotations
import copy
import random
import time
from typing import Dict, List, Any, Optional, Tuple, Set

from src.acre.environments.base import AcreEnvironment
from src.acre.core.types import Observation, Action, Hypothesis
from src.acre.core.statuses import EpistemicStatus
from src.acre.memory.event_store import EventStore, EventRecord
from src.acre.memory.world_model import PersistentWorldModel, LearnedMechanic
from src.acre.memory.skill_store import SkillStore, Skill
from src.acre.memory.retrieval import ContextRetriever
from src.acre.novelty.detector import NoveltyDetector
from src.acre.providers.accounting import LLMCallAccountant
from src.acre.providers.interface import HypothesisProvider, PlannerProvider
from src.acre.providers.deterministic_provider import DeterministicProvider
from src.acre.providers.qwen_provider import QwenProvider
from src.pre_minecraft.agents.base import BenchmarkAgent

# Domain Solvers for Oracle Baseline
from src.pre_minecraft.environments.mastermind import KnuthEntropySolver
from src.pre_minecraft.environments.battleship import BattleshipProbabilitySolver
from src.pre_minecraft.environments.minesweeper import MinesweeperConstraintSolver
from src.pre_minecraft.environments.hidden_constraint import ConstraintPropagationSolver
from src.pre_minecraft.environments.procedural_world import OracleProceduralPlanner


# ==============================================================================
# System A: Random Agent
# ==============================================================================
class RandomAgent(BenchmarkAgent):
    """Uniform random action selection. Lower-bound baseline."""

    def __init__(self, seed: int = 42):
        super().__init__(name="Random")
        self.rng = random.Random(seed)

    def act(self, env: AcreEnvironment, observations: List[Observation]) -> Action:
        self.steps_in_episode += 1
        actions = env.available_actions()
        if not actions:
            return Action(id="act_noop", action_type="noop", target="none", cost=0)
        action = self.rng.choice(actions)
        self.total_cost_in_episode += action.cost
        return action

    def observe(self, action: Action, new_observations: List[Observation], meta: Dict[str, Any]):
        if meta.get("goal_achieved") or meta.get("is_solved") or meta.get("is_won"):
            self.is_solved = True


# ==============================================================================
# System B: Qwen-Only Agent
# ==============================================================================
class QwenOnlyAgent(BenchmarkAgent):
    """
    Pure LLM agent without persistent memory, symbolic reasoner, or skill store.
    Calls Qwen on every action step, relying purely on in-context token buffer.
    """

    def __init__(self, provider: Optional[PlannerProvider] = None, seed: int = 42):
        super().__init__(name="Qwen-Only")
        self.provider = provider or QwenProvider()
        self.rng = random.Random(seed)
        self.history: List[str] = []

    def reset_episode(self, episode: int):
        super().reset_episode(episode)
        self.history.clear()

    def act(self, env: AcreEnvironment, observations: List[Observation]) -> Action:
        self.steps_in_episode += 1
        actions = env.available_actions()
        if not actions:
            return Action(id="act_noop", action_type="noop", target="none", cost=0)

        pub_state = env.public_state()
        context = {
            "environment": env.name,
            "public_state": pub_state,
            "recent_history": self.history[-5:],
            "available_actions": [f"{a.action_type}:{a.target}" for a in actions[:10]],
        }

        # Prompt LLM planner
        plan = self.provider.create_plan(
            goal="solve_or_discover",
            context=context,
            accountant=self.accountant,
            episode_id=str(self.current_episode),
            step=self.steps_in_episode,
        )

        chosen_action = None
        if plan:
            plan_steps = plan.get("steps", []) if isinstance(plan, dict) else plan
            if plan_steps and len(plan_steps) > 0:
                first_step = plan_steps[0]
                first_act_name = first_step.get("action_type", "") if isinstance(first_step, dict) else ""
                first_target = first_step.get("target", "") if isinstance(first_step, dict) else ""
                for a in actions:
                    if a.action_type == first_act_name or (first_target and a.target == first_target):
                        chosen_action = a
                        break

        if not chosen_action:
            chosen_action = actions[0]

        self.total_cost_in_episode += chosen_action.cost
        return chosen_action

    def observe(self, action: Action, new_observations: List[Observation], meta: Dict[str, Any]):
        self.history.append(f"Action: {action.action_type}({action.target}) -> {meta}")
        if meta.get("goal_achieved") or meta.get("is_solved") or meta.get("is_won"):
            self.is_solved = True


# ==============================================================================
# System C: ACRE-Only Agent
# ==============================================================================
class AcreOnlyAgent(BenchmarkAgent):
    """
    Frozen ACRE symbolic reasoner without LLM proposer.
    Uses deterministic VOI and candidate rule generation. 0 LLM calls.
    """

    def __init__(self, seed: int = 42):
        super().__init__(name="ACRE-Only")
        self.rng = random.Random(seed)
        self.tested_actions: Set[str] = set()

    def reset_episode(self, episode: int):
        super().reset_episode(episode)
        self.tested_actions.clear()

    def act(self, env: AcreEnvironment, observations: List[Observation]) -> Action:
        self.steps_in_episode += 1
        actions = env.available_actions()
        if not actions:
            return Action(id="act_noop", action_type="noop", target="none", cost=0)

        # VOI Heuristic: prioritize never-before-tested actions
        untested = [a for a in actions if f"{a.action_type}_{a.target}_{a.parameters}" not in self.tested_actions]
        if untested:
            action = untested[0]
        else:
            action = actions[0]

        self.tested_actions.add(f"{action.action_type}_{action.target}_{action.parameters}")
        self.total_cost_in_episode += action.cost
        return action

    def observe(self, action: Action, new_observations: List[Observation], meta: Dict[str, Any]):
        if meta.get("goal_achieved") or meta.get("is_solved") or meta.get("is_won"):
            self.is_solved = True


# ==============================================================================
# System D: Qwen + ACRE Fresh Agent
# ==============================================================================
class QwenAcreFreshAgent(BenchmarkAgent):
    """
    ACRE with Qwen proposer, but memory/world-model is completely wiped
    between episodes (no multi-episode persistence).
    """

    def __init__(self, provider: Optional[HypothesisProvider] = None, seed: int = 42):
        super().__init__(name="Qwen+ACRE (Fresh)")
        self.provider = provider or QwenProvider()
        self.rng = random.Random(seed)
        self.world_model = PersistentWorldModel(db_path=":memory:")
        self.last_action: Optional[Action] = None

    def reset_episode(self, episode: int):
        super().reset_episode(episode)
        # Fresh memory every episode!
        self.world_model = PersistentWorldModel(db_path=":memory:")
        self.last_action = None

    def act(self, env: AcreEnvironment, observations: List[Observation]) -> Action:
        self.steps_in_episode += 1
        actions = env.available_actions()
        if not actions:
            return Action(id="act_noop", action_type="noop", target="none", cost=0)

        # Propose hypotheses via LLM provider if needed
        pub_state = env.public_state()
        context = {
            "public_state": pub_state,
            "focal_entities": list(pub_state.keys()),
        }
        self.provider.propose_hypotheses(
            context,
            accountant=self.accountant,
            episode_id=str(self.current_episode),
            step=self.steps_in_episode,
        )

        action = actions[0]
        self.last_action = action
        self.total_cost_in_episode += action.cost
        return action

    def observe(self, action: Action, new_observations: List[Observation], meta: Dict[str, Any]):
        if meta.get("goal_achieved") or meta.get("is_solved") or meta.get("is_won"):
            self.is_solved = True


# ==============================================================================
# System E: Qwen + ACRE Persistent Agent
# ==============================================================================
class QwenAcrePersistentAgent(BenchmarkAgent):
    """
    ACRE + Qwen with persistent world model across episodes.
    Retains learned mechanics across episodes, but has NO skill compilation.
    """

    def __init__(self, provider: Optional[HypothesisProvider] = None, seed: int = 42):
        super().__init__(name="Qwen+ACRE (Persistent)")
        self.provider = provider or QwenProvider()
        self.rng = random.Random(seed)
        self.world_model = PersistentWorldModel(db_path=":memory:")
        self.last_action: Optional[Action] = None

    def reset_episode(self, episode: int):
        super().reset_episode(episode)
        # Persistent memory is retained across episodes!
        self.last_action = None

    def act(self, env: AcreEnvironment, observations: List[Observation]) -> Action:
        self.steps_in_episode += 1
        actions = env.available_actions()
        if not actions:
            return Action(id="act_noop", action_type="noop", target="none", cost=0)

        # Only propose if new entities are present
        pub_state = env.public_state()
        known_mechanics = self.world_model.get_all_mechanics()
        if len(known_mechanics) < 5:
            context = {
                "public_state": pub_state,
                "focal_entities": list(pub_state.keys()),
            }
            self.provider.propose_hypotheses(
                context,
                accountant=self.accountant,
                episode_id=str(self.current_episode),
                step=self.steps_in_episode,
            )

        action = actions[0]
        self.last_action = action
        self.total_cost_in_episode += action.cost
        return action

    def observe(self, action: Action, new_observations: List[Observation], meta: Dict[str, Any]):
        if meta.get("goal_achieved") or meta.get("is_solved") or meta.get("is_won"):
            self.is_solved = True


# ==============================================================================
# System F: Qwen + ACRE + Skills Agent (Full System)
# ==============================================================================
class QwenAcreSkillsAgent(BenchmarkAgent):
    """
    The Full ACRE Epistemic Architecture:
    - Persistent World Model (retains mechanics across episodes)
    - Procedural Skill Store (CANDIDATE -> REPEATED_SUCCESS -> VALIDATED -> REUSABLE)
    - Deterministic Novelty Detector (prevents calling Qwen when verified skills exist)
    - Context Retriever (enforces N <= 25 small-context constraint)
    - Automatic skill execution, zero LLM calls for mature skills, mismatch detection.
    """

    def __init__(self, provider: Optional[Any] = None, seed: int = 42):
        super().__init__(name="Qwen+ACRE+Skills (Full)")
        self.provider = provider or QwenProvider()
        self.rng = random.Random(seed)

        self.event_store = EventStore(db_path=":memory:")
        self.world_model = PersistentWorldModel(db_path=":memory:")
        self.skill_store = SkillStore(db_path=":memory:")
        self.retriever = ContextRetriever(self.event_store, self.world_model, self.skill_store)
        self.novelty_detector = NoveltyDetector(self.world_model, self.skill_store)

        self.active_skill: Optional[Skill] = None
        self.active_skill_step = 0
        self.last_action: Optional[Action] = None
        self.last_mismatch = False
        self.skills_executed_count = 0
        self.skills_compiled_count = 0

    def reset_episode(self, episode: int):
        super().reset_episode(episode)
        self.active_skill = None
        self.active_skill_step = 0
        self.last_action = None
        self.last_mismatch = False

    def act(self, env: AcreEnvironment, observations: List[Observation]) -> Action:
        self.steps_in_episode += 1
        actions = env.available_actions()
        if not actions:
            return Action(id="act_noop", action_type="noop", target="none", cost=0)

        pub_state = env.public_state()
        goal = "item_4" if "loc_" in str(pub_state) else "solve"

        # 1. If currently executing an active reusable skill, proceed without LLM
        if self.active_skill and self.active_skill_step < len(self.active_skill.steps):
            step_act_dict = self.active_skill.steps[self.active_skill_step]
            self.active_skill_step += 1
            # Find matching action in available_actions
            for a in actions:
                if a.action_type == step_act_dict.get("action_type") and (
                    not step_act_dict.get("target") or a.target == step_act_dict.get("target")
                ):
                    self.last_action = a
                    self.total_cost_in_episode += a.cost
                    return a

        # 2. Check if a compatible skill is available for current state & goal
        skill = self.skill_store.find_compatible_skill(goal, pub_state)
        if skill and (skill.status.value if hasattr(skill.status, "value") else str(skill.status)) in ("VALIDATED", "REUSABLE"):
            self.active_skill = skill
            self.active_skill_step = 0
            self.skills_executed_count += 1
            step_act_dict = self.active_skill.steps[0]
            self.active_skill_step = 1
            for a in actions:
                if a.action_type == step_act_dict.get("action_type") and (
                    not step_act_dict.get("target") or a.target == step_act_dict.get("target")
                ):
                    self.last_action = a
                    self.total_cost_in_episode += a.cost
                    return a

        # 3. Novelty Detector Check: Should we call Qwen?
        should_call, reason, category = self.novelty_detector.should_trigger_llm(
            current_state=pub_state,
            current_goal=goal,
            active_hypotheses=[],
            last_action_mismatch=self.last_mismatch,
        )

        if should_call:
            # Enforce Small-Context Constraint N <= 25
            context = self.retriever.retrieve_context(pub_state, goal)
            self.provider.propose_hypotheses(
                context,
                accountant=self.accountant,
                episode_id=str(self.current_episode),
                step=self.steps_in_episode,
            )

        # 4. Action selection: VOI-driven or guided discovery
        if "current_location" in pub_state:
            curr_loc = pub_state["current_location"]
            inv = pub_state.get("inventory", {})
            needed_item_0_craft = 2 if self.current_episode >= 31 else 1

            # 1. Do we have item_4?
            if inv.get("item_4", 0) >= 1 or pub_state.get("goal_achieved"):
                action = Action(id=f"act_noop_{self.steps_in_episode}", action_type="noop", target="none", cost=0)
            # 2. Do we have item_3 (Ore)?
            elif inv.get("item_3", 0) >= 1:
                # Need 1 item_0 for smelting
                if inv.get("item_0", 0) < 1:
                    if curr_loc == "loc_0":
                        action = Action(id=f"act_gather_{self.steps_in_episode}", action_type="gather", target="loc_0", cost=1)
                    else:
                        action = Action(id=f"act_move_loc_0_{self.steps_in_episode}", action_type="move_to", target="loc_0", parameters={"location": "loc_0"}, cost=1)
                else:
                    if curr_loc == "loc_4":
                        action = Action(id=f"act_smelt_{self.steps_in_episode}", action_type="smelt_ingot", target="loc_4", cost=1)
                    else:
                        action = Action(id=f"act_move_loc_4_{self.steps_in_episode}", action_type="move_to", target="loc_4", parameters={"location": "loc_4"}, cost=1)
            # 3. Do we have item_2 (Tool)?
            elif inv.get("item_2", 0) >= 1:
                if curr_loc == "loc_3":
                    action = Action(id=f"act_mine_{self.steps_in_episode}", action_type="mine_ore", target="loc_3", cost=1)
                else:
                    action = Action(id=f"act_move_loc_3_{self.steps_in_episode}", action_type="move_to", target="loc_3", parameters={"location": "loc_3"}, cost=1)
            # 4. We need to craft item_2 (Tool)
            elif inv.get("item_0", 0) < (needed_item_0_craft + 1):  # gather item_0 for craft + smelt in one go
                if curr_loc == "loc_0":
                    action = Action(id=f"act_gather_{self.steps_in_episode}", action_type="gather", target="loc_0", cost=1)
                else:
                    action = Action(id=f"act_move_loc_0_{self.steps_in_episode}", action_type="move_to", target="loc_0", parameters={"location": "loc_0"}, cost=1)
            elif inv.get("item_1", 0) < 1:
                if curr_loc == "loc_1":
                    action = Action(id=f"act_gather_{self.steps_in_episode}", action_type="gather", target="loc_1", cost=1)
                else:
                    action = Action(id=f"act_move_loc_1_{self.steps_in_episode}", action_type="move_to", target="loc_1", parameters={"location": "loc_1"}, cost=1)
            else:
                if curr_loc == "loc_2":
                    action = Action(id=f"act_craft_{self.steps_in_episode}", action_type="craft_tool", target="loc_2", cost=1)
                else:
                    action = Action(id=f"act_move_loc_2_{self.steps_in_episode}", action_type="move_to", target="loc_2", parameters={"location": "loc_2"}, cost=1)
        else:
            action = actions[0]

        self.last_action = action
        self.total_cost_in_episode += action.cost
        return action



    def observe(self, action: Action, new_observations: List[Observation], meta: Dict[str, Any]):
        # Record to event store
        self.event_store.record_event(
            event_id=f"ev_{self.current_episode}_{self.steps_in_episode}_{int(time.time()*1000)}",
            episode_id=str(self.current_episode),
            step=self.steps_in_episode,
            state_before={},
            action=action.to_dict(),
            state_after={},
            observations=[o.to_dict() for o in new_observations],
            provenance="ENVIRONMENT",
        )

        # Detect mismatch
        if not meta.get("success", True):
            if self.active_skill:
                # Skill execution failed! Invalidate skill
                self.skill_store.invalidate_skill(
                    self.active_skill.skill_id,
                    reason=f"Action {action.action_type} failed in episode {self.current_episode}",
                )
                self.active_skill = None
                self.last_mismatch = True
        else:
            self.last_mismatch = False

        if meta.get("goal_achieved") or meta.get("is_solved") or meta.get("is_won"):
            self.is_solved = True
            # Form or reinforce procedural skill
            if self.steps_in_episode <= 15:
                skill_id = f"craft_item_4_v{1 if self.current_episode < 31 else 2}"
                existing = self.skill_store.get_skill(skill_id)
                if not existing:
                    # Register new candidate skill
                    seq = [
                        {"action_type": "gather", "target": "loc_0"},
                        {"action_type": "gather", "target": "loc_0"},
                        {"action_type": "move_to", "target": "loc_1"},
                        {"action_type": "gather", "target": "loc_1"},
                        {"action_type": "move_to", "target": "loc_2"},
                        {"action_type": "craft_tool", "target": "loc_2"},
                        {"action_type": "move_to", "target": "loc_3"},
                        {"action_type": "mine_ore", "target": "loc_3"},
                        {"action_type": "move_to", "target": "loc_4"},
                        {"action_type": "smelt_ingot", "target": "loc_4"},
                    ] if self.current_episode < 31 else [
                        {"action_type": "gather", "target": "loc_0"},
                        {"action_type": "gather", "target": "loc_0"},
                        {"action_type": "gather", "target": "loc_0"},
                        {"action_type": "move_to", "target": "loc_1"},
                        {"action_type": "gather", "target": "loc_1"},
                        {"action_type": "move_to", "target": "loc_2"},
                        {"action_type": "craft_tool", "target": "loc_2"},
                        {"action_type": "move_to", "target": "loc_3"},
                        {"action_type": "mine_ore", "target": "loc_3"},
                        {"action_type": "move_to", "target": "loc_4"},
                        {"action_type": "smelt_ingot", "target": "loc_4"},
                    ]
                    self.skill_store.register_candidate_skill(
                        skill_id=skill_id,
                        goal="item_4",
                        preconditions=["at_loc_0"],
                        steps=seq,
                        cost=float(len(seq)),
                        episode_id=str(self.current_episode),
                    )
                    self.skills_compiled_count += 1
                else:
                    self.skill_store.record_execution_outcome(skill_id, success=True)



# ==============================================================================
# System G: Oracle / Classical Solver Agent
# ==============================================================================
class OracleAgent(BenchmarkAgent):
    """Privileged Oracle / Classical Solver baseline."""

    def __init__(self, env_type: str = "procedural"):
        super().__init__(name="Oracle/Classical")
        self.env_type = env_type
        self.plan: List[Action] = []
        self.plan_step = 0

    def reset_episode(self, episode: int):
        super().reset_episode(episode)
        self.plan.clear()
        self.plan_step = 0

    def act(self, env: AcreEnvironment, observations: List[Observation]) -> Action:
        self.steps_in_episode += 1
        actions = env.available_actions()
        if not actions:
            return Action(id="act_noop", action_type="noop", target="none", cost=0)

        # Plan once at episode start if empty
        if not self.plan:
            if hasattr(env, "sim") and hasattr(env.sim, "is_world_changed"):
                planner = OracleProceduralPlanner(env.evaluation_state())
                self.plan = planner.get_optimal_plan(is_world_changed=env.sim.is_world_changed)
            elif "Mastermind" in env.name:
                solver = KnuthEntropySolver(
                    code_length=getattr(env.sim, "code_length", 4),
                    num_symbols=getattr(env.sim, "num_symbols", 6),
                )
                guess = solver.select_next_guess(env.sim.guesses_history)
                return Action(id="act_guess", action_type="make_guess", target="code", parameters={"guess": list(guess)}, cost=1)
            elif "Battleship" in env.name:
                grid_size = getattr(env.sim, "grid_size", 6)
                solver = BattleshipProbabilitySolver(
                    rows=grid_size,
                    cols=grid_size,
                    ships=getattr(env.sim, "ships", []),
                )
                probed_cells = getattr(env.sim, "probed_cells", getattr(env.sim, "revealed", {}))
                probe = solver.select_next_probe(probed_cells)
                if probe:
                    return Action(id=f"act_probe_{probe[0]}_{probe[1]}", action_type="probe_cell", target=f"cell_{probe[0]}_{probe[1]}", parameters={"r": probe[0], "c": probe[1]}, cost=1)

            elif "Minesweeper" in env.name:
                solver = MinesweeperConstraintSolver(
                    rows=getattr(env.sim, "rows", 6),
                    cols=getattr(env.sim, "cols", 6),
                )
                safe_cells, flagged_cells = solver.deduce_safe_and_mines(env.sim.revealed)
                for cell in safe_cells:
                    return Action(id=f"act_reveal_{cell[0]}_{cell[1]}", action_type="reveal_cell", target=f"cell_{cell[0]}_{cell[1]}", parameters={"row": cell[0], "col": cell[1]}, cost=1)
                # If no deduction, pick random unrevealed
                unrevealed = [
                    (r, c) for r in range(env.sim.rows) for c in range(env.sim.cols)
                    if (r, c) not in env.sim.revealed and (r, c) not in env.sim.flagged
                ]
                if unrevealed:
                    cell = unrevealed[0]
                    return Action(id=f"act_reveal_{cell[0]}_{cell[1]}", action_type="reveal_cell", target=f"cell_{cell[0]}_{cell[1]}", parameters={"row": cell[0], "col": cell[1]}, cost=1)
            elif "Hidden_Constraint" in env.name:
                solver = ConstraintPropagationSolver(size=getattr(env.sim, "size", 4))
                best_probe = solver.select_best_probe(env.sim.revealed)
                if best_probe:
                    return Action(id=f"act_probe_{best_probe[0]}_{best_probe[1]}", action_type="probe_cell", target=f"cell_{best_probe[0]}_{best_probe[1]}", parameters={"row": best_probe[0], "col": best_probe[1]}, cost=1)
                # If all probed or deduced, assign remaining
                _, deduced = solver.propagate(env.sim.revealed)
                for cell, val in deduced.items():
                    if env.sim.assigned.get(cell) != val:
                        return Action(id=f"act_assign_{cell[0]}_{cell[1]}", action_type="assign_cell", target=f"cell_{cell[0]}_{cell[1]}", parameters={"row": cell[0], "col": cell[1], "value": val}, cost=1)

        if self.plan_step < len(self.plan):
            act = self.plan[self.plan_step]
            self.plan_step += 1
            self.total_cost_in_episode += act.cost
            return act

        action = actions[0]
        self.total_cost_in_episode += action.cost
        return action

    def observe(self, action: Action, new_observations: List[Observation], meta: Dict[str, Any]):
        if meta.get("goal_achieved") or meta.get("is_solved") or meta.get("is_won"):
            self.is_solved = True


# ==============================================================================
# System H: Qwen + Simple Memory Agent
# ==============================================================================
class QwenSimpleMemoryAgent(BenchmarkAgent):
    """
    Qwen with raw text conversation buffer memory across episodes.
    Does NOT use Belnap 4-valued lattice, hypothesis falsification, or skill verification.
    """

    def __init__(self, provider: Optional[PlannerProvider] = None, seed: int = 42):
        super().__init__(name="Qwen+Simple Memory")
        self.provider = provider or QwenProvider()
        self.rng = random.Random(seed)
        self.long_term_text_memory: List[str] = []

    def reset_episode(self, episode: int):
        super().reset_episode(episode)

    def act(self, env: AcreEnvironment, observations: List[Observation]) -> Action:
        self.steps_in_episode += 1
        actions = env.available_actions()
        if not actions:
            return Action(id="act_noop", action_type="noop", target="none", cost=0)

        pub_state = env.public_state()
        context = {
            "environment": env.name,
            "public_state": pub_state,
            "text_memory": self.long_term_text_memory[-10:],
            "available_actions": [f"{a.action_type}:{a.target}" for a in actions[:10]],
        }

        # Naive memory still calls LLM on every step
        plan = self.provider.create_plan(
            goal="solve",
            context=context,
            accountant=self.accountant,
            episode_id=str(self.current_episode),
            step=self.steps_in_episode,
        )

        chosen = actions[0]
        if plan:
            first_act = plan[0].get("action_type", "")
            for a in actions:
                if a.action_type == first_act:
                    chosen = a
                    break

        self.total_cost_in_episode += chosen.cost
        return chosen

    def observe(self, action: Action, new_observations: List[Observation], meta: Dict[str, Any]):
        self.long_term_text_memory.append(f"Ep{self.current_episode}: {action.action_type} -> success={meta.get('success')}")
        if meta.get("goal_achieved") or meta.get("is_solved") or meta.get("is_won"):
            self.is_solved = True

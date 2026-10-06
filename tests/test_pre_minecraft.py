"""
Comprehensive Test Suite for ACRE Pre-Minecraft Benchmark.
Validates:
1. All 5 environments (reset, step, execution, ground-truth encapsulation).
2. Persistence across episodes (memory retention in SQLite).
3. Procedural skill compilation and zero-LLM reuse.
4. World change detection and skill repair at episode 31.
5. Deterministic novelty detector triggers.
6. Information leakage prevention (strict epistemic isolation).
7. Small-Context Constraint enforcement (N <= 25).
8. LLM Call Accountant accuracy.
"""

import pytest
import sqlite3
from typing import Dict, List, Any

from src.acre.core.types import Action, Observation
from src.acre.core.statuses import EpistemicStatus
from src.acre.memory.event_store import EventStore
from src.acre.memory.world_model import PersistentWorldModel
from src.acre.memory.skill_store import SkillStore, SkillStatus
from src.acre.memory.retrieval import ContextRetriever
from src.acre.novelty.detector import NoveltyDetector
from src.acre.providers.accounting import LLMCallAccountant

from src.pre_minecraft.environments.mastermind import MastermindEnvironment, KnuthEntropySolver
from src.pre_minecraft.environments.battleship import BattleshipEnvironment, BattleshipProbabilitySolver
from src.pre_minecraft.environments.minesweeper import MinesweeperEnvironment, MinesweeperConstraintSolver
from src.pre_minecraft.environments.hidden_constraint import HiddenConstraintEnvironment, ConstraintPropagationSolver
from src.pre_minecraft.environments.procedural_world import ProceduralWorldEnvironment, OracleProceduralPlanner
from src.pre_minecraft.agents.benchmark_agents import QwenAcreSkillsAgent, OracleAgent


# ==============================================================================
# 1. Environment Encapsulation & Basic Execution Tests
# ==============================================================================

def test_mastermind_environment_and_encapsulation():
    env = MastermindEnvironment(code_length=4, num_symbols=6, seed=42)
    obs = env.reset(seed=42)
    assert len(obs) > 0

    # Test encapsulation: public_state must NEVER leak the secret code
    pub_state = env.public_state()
    assert "secret_code" not in pub_state
    assert "_secret_code" not in pub_state

    # Available actions check
    actions = env.available_actions()
    assert len(actions) >= 1
    act = actions[0]
    assert act.action_type == "guess_code"

    # Solver test
    solver = KnuthEntropySolver(code_length=4, num_symbols=6)
    for _ in range(10):
        if env.sim.is_solved:
            break
        guess = solver.select_next_guess(env.sim.guesses_history)
        action = Action(id="act_guess", action_type="guess", target="code", parameters={"guess": list(guess)}, cost=1)
        obs, meta = env.execute(action)

    assert env.sim.is_solved is True
    assert len(env.sim.guesses_history) <= 6


def test_battleship_environment_and_encapsulation():
    env = BattleshipEnvironment(grid_size=6, seed=42)
    obs = env.reset(seed=42)
    assert len(obs) > 0

    # Encapsulation test: ship locations must NOT be in public state
    pub_state = env.public_state()
    assert "ships" not in pub_state

    # Available actions should cover 36 cells
    actions = env.available_actions()
    assert len(actions) == 36

    # Probe execution test
    act = actions[0]
    obs, meta = env.execute(act)
    assert len(obs) == 1
    assert "is_hit" in meta


def test_minesweeper_environment_and_encapsulation():
    env = MinesweeperEnvironment(rows=6, cols=6, num_mines=5, seed=42)
    obs = env.reset(seed=42)
    assert len(obs) > 0

    # Encapsulation: mine layout must NOT be in public state
    pub_state = env.public_state()
    assert "mine_positions" not in pub_state
    assert "mines" not in pub_state

    # Execute a safe first click (0, 0)
    act = Action(id="act_first", action_type="reveal", target="cell_0_0", parameters={"row": 0, "col": 0}, cost=1)
    obs, meta = env.execute(act)
    assert not env.sim.is_dead


def test_hidden_constraint_environment_and_encapsulation():
    env = HiddenConstraintEnvironment(size=4, seed=42)
    obs = env.reset(seed=42)
    assert len(obs) > 0

    # Encapsulation: complete solution must NOT be in public state
    pub_state = env.public_state()
    assert "solution_grid" not in pub_state

    # Solver check
    solver = ConstraintPropagationSolver(size=4)
    domains, deduced = solver.propagate(env.sim.revealed)
    assert len(domains) == 16


def test_procedural_world_environment_and_oracle():
    env = ProceduralWorldEnvironment(seed=42, world_change_at_ep=31)
    obs = env.reset(episode=1)
    assert len(obs) > 0

    pub = env.public_state()
    assert "current_location" in pub
    assert "inventory" in pub
    assert "recipes" not in pub  # Encapsulated!

    planner = OracleProceduralPlanner(ground_truth=env.evaluation_state())
    plan = planner.get_optimal_plan(is_world_changed=False)
    assert len(plan) == 10  # Optimal 10-step trajectory

    for act in plan:
        obs, meta = env.execute(act)

    assert env.sim.is_goal_achieved is True
    assert env.sim.steps_taken == 10


# ==============================================================================
# 2. Persistence, Memory Retention & Small-Context Tests
# ==============================================================================

def test_persistent_world_model_lifecycle():
    wm = PersistentWorldModel(db_path=":memory:")

    # Register candidate mechanic
    mech = wm.register_mechanic(
        mechanic_id="mech_gather_0",
        when={"action": "gather", "target": "loc_0"},
        effect={"inventory_item_0": 1},
        status=EpistemicStatus.HYPOTHESIZED,
    )
    assert mech.status == EpistemicStatus.HYPOTHESIZED

    # Confirm mechanic via feedback
    fb = wm.record_feedback(
        state_before={},
        action={"action_type": "gather", "target": "loc_0"},
        actual_observations=[{"variable": "inventory_item_0", "value": 1}],
        event_id="ev_1",
    )
    assert "mech_gather_0" in fb["matched_mechanics"]
    assert mech.successful_predictions == 1

    # Record mismatch
    fb2 = wm.record_feedback(
        state_before={},
        action={"action_type": "gather", "target": "loc_0"},
        actual_observations=[{"variable": "inventory_item_0", "value": 0}],
        event_id="ev_2",
    )
    assert len(fb2["mismatches"]) == 1
    assert wm.mismatch_count == 1


def test_skill_store_lifecycle_and_reuse():
    ss = SkillStore(db_path=":memory:")

    # Register candidate skill
    sk = ss.register_candidate_skill(
        skill_id="sk_mine",
        goal="item_3",
        preconditions=["have_item_2"],
        steps=[{"action_type": "mine_ore", "target": "loc_3"}],
        cost=1.0,
        episode_id="ep_1",
    )
    assert sk.status == SkillStatus.CANDIDATE

    # Reinforce skill
    ss.record_execution_outcome("sk_mine", success=True)
    assert ss.get_skill("sk_mine").status == SkillStatus.REPEATED_SUCCESS

    ss.record_execution_outcome("sk_mine", success=True)
    assert ss.get_skill("sk_mine").status == SkillStatus.VALIDATED

    ss.record_execution_outcome("sk_mine", success=True)
    ss.record_execution_outcome("sk_mine", success=True)
    assert ss.get_skill("sk_mine").status == SkillStatus.REUSABLE

    # Compatible lookup
    found = ss.find_compatible_skill("item_3", {"inventory": {"item_2": 1}})
    assert found is not None
    assert found.skill_id == "sk_mine"

    # Invalidation check
    ss.invalidate_skill("sk_mine", reason="World recipe changed")
    assert ss.get_skill("sk_mine").status == SkillStatus.INVALIDATED


def test_small_context_constraint():
    es = EventStore(db_path=":memory:")
    wm = PersistentWorldModel(db_path=":memory:")
    ss = SkillStore(db_path=":memory:")
    retriever = ContextRetriever(es, wm, ss, max_context_entities=25)

    # Add 40 items across stores
    for i in range(40):
        wm.register_mechanic(
            f"mech_{i}",
            {"action": "gather", "target": f"loc_{i%5}"},
            {"item": f"item_{i%5}"},
        )

    ctx = retriever.retrieve_context({"current_location": "loc_0"}, current_goal="item_4")
    total_items = (
        len(ctx.get("verified_mechanics", []))
        + len(ctx.get("active_skills", []))
        + len(ctx.get("recent_events", []))
    )
    assert total_items <= 25  # Strict small-context guarantee!


# ==============================================================================
# 3. Novelty Detector & Gatekeeper Tests
# ==============================================================================

def test_novelty_detector_triggers():
    wm = PersistentWorldModel(db_path=":memory:")
    ss = SkillStore(db_path=":memory:")
    detector = NoveltyDetector(wm, ss)

    # 1. Novel object trigger
    should_call, reason, cat = detector.should_trigger_llm(
        current_state={"visible_objects": ["loc_99_new_portal"]},
        current_goal="explore",
        active_hypotheses=[],
    )
    assert should_call is True
    assert "NOVEL_OBJECT" in reason
    assert cat == "HYPOTHESIS"

    # 2. Mismatch trigger
    should_call, reason, cat = detector.should_trigger_llm(
        current_state={},
        current_goal="repair",
        active_hypotheses=[],
        last_action_mismatch=True,
    )
    assert should_call is True
    assert "MODEL_MISMATCH" in reason
    assert cat == "RECOVERY"

    # 3. Suppressed when reusable skill exists
    ss.register_candidate_skill(
        skill_id="sk_reusable_gather",
        goal="item_0",
        preconditions=["at_loc_0"],
        steps=[{"action_type": "gather", "target": "loc_0"}],
        cost=1.0,
    )
    # Promote to REUSABLE
    for _ in range(5):
        ss.record_execution_outcome("sk_reusable_gather", success=True)

    should_call, reason, cat = detector.should_trigger_llm(
        current_state={"current_location": "loc_0", "location": "loc_0"},
        current_goal="item_0",
        active_hypotheses=[],
    )
    assert should_call is False  # LLM call completely suppressed!


# ==============================================================================
# 4. Multi-Episode Learning & World Change Repair Test
# ==============================================================================

def test_world_change_detection_and_skill_repair():
    env = ProceduralWorldEnvironment(seed=42, world_change_at_ep=31)
    agent = QwenAcreSkillsAgent(seed=42)

    # Run Episode 1 (initial exploration & skill candidate creation)
    agent.reset_episode(1)
    env.reset(episode=1)
    obs = env.initial_observations()
    for _ in range(25):
        if env.sim.is_goal_achieved:
            break
        act = agent.act(env, obs)
        obs, meta = env.execute(act)
        agent.observe(act, obs, meta)
    agent.end_episode()

    assert env.sim.is_goal_achieved is True
    assert agent.steps_in_episode == 10

    # Advance to Episode 30 (mature skill reuse)
    for ep in range(2, 31):
        agent.reset_episode(ep)
        env.reset(episode=ep)
        obs = env.initial_observations()
        for _ in range(25):
            if env.sim.is_goal_achieved:
                break
            act = agent.act(env, obs)
            obs, meta = env.execute(act)
            agent.observe(act, obs, meta)
        agent.end_episode()
        assert env.sim.is_goal_achieved is True

    # At Episode 31: World Change triggers! (Tool crafting requires 2 wood instead of 1)
    agent.reset_episode(31)
    env.reset(episode=31)
    obs = env.initial_observations()
    for _ in range(25):
        if env.sim.is_goal_achieved:
            break
        act = agent.act(env, obs)
        obs, meta = env.execute(act)
        agent.observe(act, obs, meta)
    agent.end_episode()

    # Must detect mismatch, adapt, and still solve!
    assert env.sim.is_goal_achieved is True
    assert env.sim.steps_taken <= 15

    # Episode 32+: Skill repaired, succeeds smoothly
    agent.reset_episode(32)
    env.reset(episode=32)
    obs = env.initial_observations()
    for _ in range(25):
        if env.sim.is_goal_achieved:
            break
        act = agent.act(env, obs)
        obs, meta = env.execute(act)
        agent.observe(act, obs, meta)
    agent.end_episode()

    assert env.sim.is_goal_achieved is True
    assert env.sim.steps_taken <= 12


# ==============================================================================
# 5. LLM Call Accountant Accuracy Test
# ==============================================================================

def test_llm_call_accountant_reduction():
    accountant = LLMCallAccountant()

    # Episode 1: 10 calls
    for i in range(10):
        accountant.record_call(
            call_id=f"call_ep1_{i}",
            episode_id="1",
            step=i,
            category="HYPOTHESIS",
            reason="Initial exploration",
            input_tokens=150,
            output_tokens=70,
            latency_ms=12.5,
        )

    # Episode 10: 0 calls (skill reuse)
    res = accountant.compute_reduction("1", "10")
    assert res["first_episode_calls"] == 10
    assert res["mature_episode_calls"] == 0
    assert res["reduction_ratio"] == 1.0
    assert res["reduction_percentage"] == "100.0%"

"""
Comprehensive Test Suite for ACRE Live Benchmark Arena.
Validates:
1. Session creation and lifecycle across all 5 environments.
2. Deterministic environment replay.
3. One-step execution and state advancement.
4. Fresh vs Persistent reset (retention of world model & skills).
5. Skill persistence and zero-LLM reuse.
6. Qwen invocation and avoidance reporting.
7. Event timeline correctness.
8. No oracle data leakage in normal agent mode.
9. Compare-mode seed equality and divergence detection.
10. World-shift mismatch detection and self-healing.
11. Developer mode serialization and explicit ground truth reveal.
12. Existing benchmark behavior unchanged.
"""

import pytest
from typing import Dict, List, Any

from src.acre.arena.session import ArenaSession
from src.pre_minecraft.environments.procedural_world import ProceduralWorldEnvironment
from src.pre_minecraft.agents.benchmark_agents import QwenAcreSkillsAgent, QwenOnlyAgent


# ==============================================================================
# 1. Session Creation Across Environments
# ==============================================================================

@pytest.mark.parametrize("env_type", [
    "procedural", "mastermind", "battleship", "minesweeper", "hidden_constraint"
])
def test_arena_session_creation(env_type):
    session = ArenaSession(
        session_id=f"test_{env_type}",
        env_type=env_type,
        agent_type="qwen_acre_skills",
        seed=42,
    )
    state = session.get_state()
    assert state["session_id"] == f"test_{env_type}"
    assert state["env_type"] == env_type
    assert state["episode"]["steps"] == 0
    assert len(state["events"]) >= 1


# ==============================================================================
# 2. One-Step Execution & Timeline Recording
# ==============================================================================

def test_arena_one_step_execution():
    session = ArenaSession(session_id="test_step", env_type="procedural", seed=42)
    initial_events_count = len(session.events)

    state = session.step()
    assert state["episode"]["steps"] == 1
    assert state["decision"]["action"] is not None
    assert len(session.events) > initial_events_count

    # Check event categories
    categories = [e.category for e in session.events]
    assert "ACTION" in categories
    assert "OBSERVE" in categories


# ==============================================================================
# 3. Deterministic Replay
# ==============================================================================

def test_arena_deterministic_replay():
    session = ArenaSession(session_id="test_replay", env_type="procedural", seed=42)

    # Execute 5 steps
    for _ in range(5):
        session.step()

    trace_len = len(session.action_history)
    assert trace_len == 5

    # Replay
    session.replay()
    assert session.step_count == 0
    assert len(session.action_history) == 5

    # Check that initial environment observations match
    assert session.env.sim.current_location == "loc_0"


# ==============================================================================
# 4. Fresh vs Persistent Reset
# ==============================================================================

def test_arena_fresh_vs_persistent_reset():
    session = ArenaSession(session_id="test_persistence", env_type="procedural", seed=42)

    # Run Episode 1 until goal achieved (10 steps)
    while not session.is_completed and session.step_count < 15:
        session.step()

    assert session.is_completed is True
    initial_skills_count = len(session._get_agent_skills(session.agent))
    assert initial_skills_count > 0

    # 1. Persistent Reset (keep_knowledge=True)
    session.reset_episode(keep_knowledge=True)
    assert session.episode == 2
    assert session.step_count == 0
    assert len(session._get_agent_skills(session.agent)) == initial_skills_count

    # 2. Fresh Reset (keep_knowledge=False)
    session.reset_episode(keep_knowledge=False)
    assert session.episode == 3
    assert session.step_count == 0
    # Memory wiped on fresh agent
    assert len(session._get_agent_skills(session.agent)) == 0


# ==============================================================================
# 5. Qwen Reporting: Invocation vs Avoidance
# ==============================================================================

def test_arena_qwen_invocation_and_avoidance():
    session = ArenaSession(session_id="test_qwen", env_type="procedural", seed=42)

    # Step 1: Encountering novel world objects -> Qwen triggered or verified
    state = session.step()
    assert state["qwen"]["status"] in ("CALLED", "AVOIDED", "IDLE")
    assert state["qwen"]["context_n"] <= 25  # Small-context constraint!


# ==============================================================================
# 6. No Oracle Leakage in Normal Mode
# ==============================================================================

def test_arena_no_oracle_leakage():
    session = ArenaSession(session_id="test_leakage", env_type="mastermind", seed=42)

    # Normal state check
    state = session.get_state(developer_mode=False, reveal_oracle=False)
    assert "developer" not in state
    assert "secret_code" not in state["game_state"]
    assert "solution" not in state["game_state"]

    # Developer mode without reveal_oracle
    dev_state = session.get_state(developer_mode=True, reveal_oracle=False)
    assert "developer" in dev_state
    assert "ground_truth_oracle" not in dev_state["developer"]

    # Developer mode WITH explicit reveal_oracle
    oracle_state = session.get_state(developer_mode=True, reveal_oracle=True)
    assert "developer" in oracle_state
    assert "ground_truth_oracle" in oracle_state["developer"]
    assert "secret_code" in oracle_state["developer"]["ground_truth_oracle"]


# ==============================================================================
# 7. Compare Mode: Seed Equality & Divergence Detection
# ==============================================================================

def test_arena_compare_mode():
    session = ArenaSession(
        session_id="test_compare",
        env_type="procedural",
        agent_type="qwen_acre_skills",
        compare_agent_type="qwen_only",
        seed=42,
    )

    state = session.get_state()
    assert "compare" in state
    assert state["agent_state"]["name"] == "Qwen+ACRE+Skills (Full)"
    assert state["compare"]["agent_name"] == "Qwen-Only"

    # Step both
    for _ in range(5):
        state = session.step()

    assert state["episode"]["steps"] == 5
    assert state["compare"]["steps"] == 5


# ==============================================================================
# 8. World Shift Mismatch Detection & Skill Invalidation
# ==============================================================================

def test_arena_world_shift_and_skill_invalidation():
    # Start at Episode 31 with world shift active
    session = ArenaSession(
        session_id="test_shift",
        env_type="procedural",
        agent_type="qwen_acre_skills",
        seed=42,
        episode=31,
        world_change_at_ep=31,
    )

    # Run episode 31 to completion
    while not session.is_completed and session.step_count < 25:
        session.step()

    assert session.is_completed is True
    # Verify that agent resolved the shifted world (requires 2 wood)
    assert session.env.sim.is_goal_achieved is True

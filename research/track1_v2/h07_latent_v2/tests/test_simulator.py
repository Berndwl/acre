"""Unit tests for ACRE v2 Simulator."""

import pytest
from research.track1_v2.h07_latent_v2.simulator import (
    ALL_ACTIONS,
    ActionType,
    WorkflowEnvironment,
    WorkflowState,
)


def test_environment_reset_and_detour():
    env = WorkflowEnvironment("FAM_DETOUR_RESOURCE", seed=42)
    state = env.state
    assert state.family == "FAM_DETOUR_RESOURCE"
    assert state.buffer_dirty
    assert not state.detour_cleared

    # Lock cannot be acquired while buffer is dirty
    is_legal, reason = env.check_preconditions(state, ActionType.ACQUIRE_LOCK)
    assert not is_legal
    assert "Dirty buffer must be cleared" in reason

    # Clear detour buffer
    state, r, done, info = env.step(ActionType.CLEAR_DETOUR_BUFFER)
    assert info["legal"]
    assert not state.buffer_dirty
    assert state.detour_cleared

    # Now lock can be acquired
    state, r, done, info = env.step(ActionType.ACQUIRE_LOCK)
    assert info["legal"]
    assert state.lock_held


def test_oracle_vs_partial_simulation():
    env = WorkflowEnvironment("FAM_DOC_INGEST", seed=42)
    state = env.state

    # Oracle knows full transition
    oracle_next, is_leg, _ = env.oracle_simulate_transition(state, ActionType.VALIDATE_SCHEMA)
    assert is_leg
    assert oracle_next.schema_valid

    # Partial baseline also knows schema validation
    partial_next, is_leg, _ = env.partial_simulate_transition(state, ActionType.VALIDATE_SCHEMA)
    assert is_leg
    assert partial_next.schema_valid

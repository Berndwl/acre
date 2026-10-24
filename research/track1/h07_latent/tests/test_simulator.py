"""Unit tests for ACRE Transition Simulator."""

import pytest
from research.track1.h07_latent.simulator import (
    ALL_ACTIONS,
    ActionType,
    WorkflowEnvironment,
    WorkflowState,
)


def test_environment_reset():
    env = WorkflowEnvironment(family="FAM_DOC_INGEST", seed=42)
    state = env.state
    assert state.family == "FAM_DOC_INGEST"
    assert state.step_idx == 0
    assert not state.goal_completed
    assert not state.lock_held


def test_doc_ingest_transitions():
    env = WorkflowEnvironment(family="FAM_DOC_INGEST", seed=42)

    # Valid step 1: Validate schema
    state, r, done, info = env.step(ActionType.VALIDATE_SCHEMA)
    assert info["legal"]
    assert state.schema_valid
    assert not done

    # Illegal step: Acquire lock without spans extracted
    state, r, done, info = env.step(ActionType.ACQUIRE_LOCK)
    assert not info["legal"]
    assert state.in_error

    # Valid step 2: Extract spans
    state, r, done, info = env.step(ActionType.EXTRACT_SPANS)
    assert info["legal"]
    assert state.spans_extracted


def test_dead_end_trigger():
    env = WorkflowEnvironment(family="FAM_DB_MIGRATION", seed=42)

    # Illegal fatal step: drop deprecated column before backfill
    state, r, done, info = env.step(ActionType.DROP_DEPRECATED)
    assert not info["legal"]
    assert state.in_dead_end
    assert done


def test_symbolic_simulation():
    env = WorkflowEnvironment(family="FAM_UI_PATCH", seed=42)
    state = env.state

    sim_state, is_legal, reason = env.simulate_transition(state, ActionType.VALIDATE_SCHEMA)
    assert is_legal
    assert sim_state.schema_valid

    sim_illegal, is_legal, reason = env.simulate_transition(state, ActionType.APPLY_PATCH)
    assert not is_legal


def test_generate_dataset():
    from research.track1.h07_latent.experiment import generate_dataset
    data = generate_dataset(["FAM_DOC_INGEST", "FAM_UI_PATCH"], num_episodes=5, seed=42)
    assert len(data) > 0
    assert "state_feat" in data[0]
    assert "action_idx" in data[0]

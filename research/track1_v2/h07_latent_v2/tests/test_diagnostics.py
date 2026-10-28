"""Unit tests for pre-flight diagnostics."""

import pytest
from research.track1_v2.h07_latent_v2.diagnostics import (
    audit_goal_distance_monotonicity,
    audit_teacher_coverage,
    run_overfit_test,
)
from research.track1_v2.h07_latent_v2.experiment import generate_replay_dataset
from research.track1_v2.h07_latent_v2.models import LatentJEPAWorldModel


def test_diagnostics_coverage_and_overfit():
    train_data, train_eps = generate_replay_dataset(["FAM_DOC_INGEST"], num_episodes=5, seed=42)
    audit = audit_teacher_coverage(train_data)
    assert audit["total_transitions"] > 0
    assert audit["total_episodes"] == 5

    # Test overfit on 2 trajectories with small epochs
    sample = [ep for ep in train_eps if ep][:2]
    res = run_overfit_test(sample, epochs=10)
    assert "final_mse" in res
    assert "final_cosine_similarity" in res


def test_detour_monotonicity_audit():
    model = LatentJEPAWorldModel()
    audit = audit_goal_distance_monotonicity(model)
    assert "normal_workflow_distances" in audit
    assert "detour_workflow_distances" in audit

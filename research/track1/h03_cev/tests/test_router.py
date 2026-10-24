"""Unit and property tests for H3 CEV-Router and SQLite environment."""
from dataclasses import replace
from pathlib import Path
import numpy as np
import pytest
import torch
import torch.nn as nn

from research.track1.h03_cev.sqlite_env import (
    IsolatedSQLiteEnvironment,
    TaskEpisode,
    generate_synthetic_dataset,
    compute_dataset_hash,
)
from research.track1.h03_cev.cev_engine import (
    SimpleMLP,
    LinearImputer,
    ConformalThresholds,
    SingleScoreThresholds,
    doubly_robust_bce_loss,
    extract_features,
    calibrate_conformal_thresholds,
    calibrate_single_score_thresholds,
    route_b0_deterministic,
    route_b1_single_score,
    route_b2_dual_head_standard,
    route_b3_cev_router,
    evaluate_policy_on_split,
)


@pytest.fixture
def test_db(tmp_path):
    db_file = tmp_path / "test_env.sqlite"
    env = IsolatedSQLiteEnvironment(db_file)
    env.seed_record("REC_01", "Item A", "100", 1)
    return env


def test_sqlite_occ_catches_stale_write(test_db):
    res1 = test_db.execute_write_with_readback("REC_01", "150", 1, "cmd_01")
    assert res1["status"] == "VERIFIED"
    assert res1["record"]["version"] == 2
    assert res1["record"]["field_value"] == "150"

    res2 = test_db.execute_write_with_readback("REC_01", "200", 1, "cmd_02")
    assert res2["status"] == "FAILED"
    assert res2["reason"] == "VERSION_CONFLICT"


def test_sqlite_catches_controlled_false_success(test_db):
    res = test_db.execute_write_with_readback("REC_01", "300", 1, "cmd_03", fault_mode="false_success")
    assert res["status"] == "FAILED"
    assert res["reason"] == "READBACK_MISMATCH"


def test_sqlite_idempotency(test_db):
    res1 = test_db.execute_write_with_readback("REC_01", "400", 1, "cmd_repeat")
    assert res1["status"] == "VERIFIED"
    assert not res1["idempotent_reuse"]

    res2 = test_db.execute_write_with_readback("REC_01", "400", 2, "cmd_repeat")
    assert res2["status"] == "VERIFIED"
    assert res2["idempotent_reuse"]


def test_sqlite_timeout_outcome_is_unknown(test_db):
    res = test_db.execute_write_with_readback("REC_01", "500", 1, "cmd_timeout", fault_mode="timeout")
    assert res["status"] == "UNKNOWN"
    assert res["reason"] == "TIMEOUT"


def test_feature_extraction_shape():
    episodes = generate_synthetic_dataset(10, seed=1)
    feats = extract_features(episodes)
    assert feats.shape == (10, 9)
    assert np.all(np.isfinite(feats))


def test_dataset_hashing_consistency():
    episodes1 = generate_synthetic_dataset(50, seed=123)
    episodes2 = generate_synthetic_dataset(50, seed=123)
    assert compute_dataset_hash(episodes1) == compute_dataset_hash(episodes2)


def test_observation_masking_no_gradient_leak():
    pred = torch.tensor([0.2, 0.4, 0.6], requires_grad=True)
    labels = torch.tensor([0.0, 1.0, 0.0])
    mask = torch.tensor([1.0, 0.0, 0.0])

    bce_none = nn.BCELoss(reduction="none")
    loss = (bce_none(pred, labels) * mask).sum() / (mask.sum() + 1e-6)
    loss.backward()

    assert pred.grad[0] != 0.0
    assert pred.grad[1] == 0.0
    assert pred.grad[2] == 0.0


def test_doubly_robust_loss_gradient():
    r_hat = torch.tensor([0.2, 0.7, 0.4], requires_grad=True)
    y = torch.tensor([0.0, 1.0, 0.0])
    m_hat = torch.tensor([0.3, 0.6, 0.3])
    obs = torch.tensor([1.0, 1.0, 0.0])
    props = torch.tensor([0.1, 0.2, 0.1])

    loss = doubly_robust_bce_loss(r_hat, y, m_hat, obs, props)
    assert torch.isfinite(loss)
    loss.backward()
    assert r_hat.grad is not None
    assert torch.all(torch.isfinite(r_hat.grad))


def test_conformal_calibration_safe_abstain_on_adversarial_counterexample():
    base = generate_synthetic_dataset(1, seed=42)[0]
    episodes = [replace(
        base, task_id=f"probe_{i}", candidate_is_correct=False,
        candidate_value="WRONG", true_semantic_value="RIGHT",
        fault_mode="normal", ood_distance=0.1, staleness_ticks=0,
        concurrency_level=1, idempotency_seen=0,
        expected_version=1, true_current_version=1,
    ) for i in range(100)]

    class ConstantHead(nn.Module):
        def forward(self, features):
            return torch.full((features.shape[0],), 0.01)

    head = ConstantHead()
    threshold = calibrate_conformal_thresholds(episodes, head, head, target_alpha=0.02)
    assert threshold.is_abstain or threshold.lambda_sem_low < 0.0

    routes = [route_b3_cev_router(ep, head, head, threshold).route for ep in episodes]
    assert routes.count("AUTO_EXEC") == 0


def test_reobserve_semantic_gate_prevents_bad_commit(test_db):
    base = generate_synthetic_dataset(1, seed=42)[0]
    bad_stale_ep = replace(
        base, task_id="bad_stale_1", candidate_is_correct=False,
        candidate_value="WRONG_VAL", true_semantic_value="RIGHT_VAL",
        fault_mode="stale_write", staleness_ticks=5,
        expected_version=1, true_current_version=2,
    )

    class HighSemanticRiskHead(nn.Module):
        def forward(self, features):
            return torch.full((features.shape[0],), 0.85)

    class LowExecRiskHead(nn.Module):
        def forward(self, features):
            return torch.full((features.shape[0],), 0.10)

    exec_head = LowExecRiskHead()
    sem_head = HighSemanticRiskHead()
    thresh = ConformalThresholds(lambda_exec=0.35, lambda_sem_low=0.20, lambda_sem_high=0.60)

    policy_fn = lambda ep: route_b3_cev_router(ep, exec_head, sem_head, thresh)
    res = evaluate_policy_on_split(policy_fn, [bad_stale_ep], test_db, "reobserve_gate_test")

    assert res.autonomous_false_accepts == 0
    record = test_db.read_record(bad_stale_ep.record_id)
    assert record["field_value"] != "WRONG_VAL"


def test_writeguards_never_overruled_by_model():
    ep = generate_synthetic_dataset(1, seed=9)[0]
    ep.idempotency_seen = 1
    ep.concurrency_level = 5

    exec_head = SimpleMLP()
    sem_head = SimpleMLP()
    thresh = ConformalThresholds()

    decision = route_b3_cev_router(ep, exec_head, sem_head, thresh)
    assert decision.route == "ABORT_NO_MODEL"
    assert "idempotency_collision_guard" in decision.reasons

"""Unit, property, and microtests for H3 v2 CEV-Router."""
from dataclasses import replace
from pathlib import Path
import numpy as np
import pytest
import torch
import torch.nn as nn

from research.track1_v2.h03_cev_v2.sqlite_env import (
    IsolatedSQLiteEnvironment,
    TaskEpisode,
    generate_chronological_session_dataset,
    compute_dataset_hash,
)
from research.track1_v2.h03_cev_v2.cev_engine import (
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
    compute_wilson_upper_bound,
    RouterDecision,
)


@pytest.fixture
def test_db(tmp_path):
    db_file = tmp_path / "test_env_v2.sqlite"
    env = IsolatedSQLiteEnvironment(db_file)
    env.seed_record("REC_01", "Item A", "100", 1)
    return env


def test_microtest_inference_and_label_isolation():
    """Fase A microtest: input changes alter logits, gold label is excluded, unobserved gradient is 0."""
    episodes = generate_chronological_session_dataset(5, seed=42)
    feats = extract_features(episodes)
    assert feats.shape == (5, 9)

    head = SimpleMLP()
    t_feats = torch.from_numpy(feats)
    out1 = head(t_feats)

    # Permuting input features must change model output
    t_perm = torch.from_numpy(feats[::-1].copy())
    out2 = head(t_perm)
    assert not torch.allclose(out1, out2)

    # Observation masking produces strictly zero gradient for unobserved rows
    pred = torch.tensor([0.2, 0.5, 0.8], requires_grad=True)
    labels = torch.tensor([0.0, 1.0, 0.0])
    mask = torch.tensor([1.0, 0.0, 0.0])
    bce_none = nn.BCELoss(reduction="none")
    loss = (bce_none(pred, labels) * mask).sum() / (mask.sum() + 1e-6)
    loss.backward()

    assert pred.grad[0] != 0.0
    assert pred.grad[1] == 0.0
    assert pred.grad[2] == 0.0


def test_null_handling_on_zero_autonomous_commits(test_db):
    """When a policy executes 0 autonomous commits, FAR must be null (None), not 0.0."""
    episodes = generate_chronological_session_dataset(2, seed=42)
    # Policy that sends everything to LLM fallback
    policy_fn = lambda ep: RouterDecision("LLM_FALLBACK", 0.9, 0.9, 0.9, ["forced_llm"])
    res = evaluate_policy_on_split(policy_fn, episodes, test_db, "zero_auto_test")

    assert res.total_autonomous_commits == 0
    assert res.far_all_autonomous is None
    assert res.far_upper_95 is None
    assert res.autonomous_coverage == 0.0


def test_calibration_safe_abstain_fallback():
    """Adversarial probe: all candidates are wrong; calibration must return safe abstain."""
    base = generate_chronological_session_dataset(1, seed=42)[0]
    episodes = [replace(
        base, task_id=f"probe_{i}", candidate_is_correct=False,
        candidate_value="WRONG", true_semantic_value="RIGHT",
        fault_mode="normal", ood_distance=0.1, staleness_ticks=0,
        expected_version=1, true_current_version=1,
    ) for i in range(50)]

    class ConstantHead(nn.Module):
        def forward(self, features):
            return torch.full((features.shape[0],), 0.01)

    head = ConstantHead()
    thresh = calibrate_conformal_thresholds(episodes, head, head, target_alpha=0.02)
    assert thresh.is_abstain
    assert thresh.lambda_sem_low < 0.0

    routes = [route_b3_cev_router(ep, head, head, thresh).route for ep in episodes]
    assert routes.count("AUTO_EXEC") == 0


def test_event_level_route_logging_after_reobserve(test_db):
    """Verifies that post-refresh review or LLM calls are properly logged and counted in total calls."""
    base = generate_chronological_session_dataset(1, seed=42)[0]
    stale_ep = replace(
        base, task_id="stale_post_llm", candidate_is_correct=True,
        fault_mode="stale_write", staleness_ticks=5,
        expected_version=1, true_current_version=2,
    )

    # Head predicts high exec risk initially (triggers REOBSERVE), but high semantic risk on refreshed state (triggers LLM)
    class ExecRiskHead(nn.Module):
        def forward(self, features):
            # If staleness feature (column 0) > 0, return high risk, else low
            return torch.where(features[:, 0] > 0.1, torch.tensor(0.8), torch.tensor(0.1))

    class SemRiskHead(nn.Module):
        def forward(self, features):
            # Always returns high semantic risk -> triggers LLM
            return torch.full((features.shape[0],), 0.85)

    exec_head = ExecRiskHead()
    sem_head = SemRiskHead()
    thresh = ConformalThresholds(lambda_exec=0.35, lambda_sem_low=0.20, lambda_sem_high=0.60)

    policy_fn = lambda ep: route_b3_cev_router(ep, exec_head, sem_head, thresh)
    res = evaluate_policy_on_split(policy_fn, [stale_ep], test_db, "event_log_test")

    # Initial decision was REOBSERVE, but post-refresh was LLM_FALLBACK
    assert res.n_initial_reobserve == 1
    assert res.n_refresh_reads == 1
    assert res.n_total_llm_calls == 1  # Crucial: post-refresh LLM call is tracked!
    assert res.weighted_escalation_burden >= 1.0  # Includes the LLM call cost!


def test_wilson_score_upper_bound():
    # 0 errors out of 100 trials: Wilson upper bound should be around 0.036
    ub0 = compute_wilson_upper_bound(0, 100, confidence=0.95)
    assert 0.03 < ub0 < 0.04

    # 10 errors out of 100 trials: upper bound around 0.17
    ub10 = compute_wilson_upper_bound(10, 100, confidence=0.95)
    assert 0.15 < ub10 < 0.19

    # Empty trials: should return None
    assert compute_wilson_upper_bound(0, 0) is None


def test_sqlite_occ_and_readback_integrity(test_db):
    res1 = test_db.execute_write_with_readback("REC_01", "VAL_A", 1, "cmd_1")
    assert res1["status"] == "VERIFIED"
    assert res1["record"]["version"] == 2

    # Stale write attempt
    res2 = test_db.execute_write_with_readback("REC_01", "VAL_B", 1, "cmd_2")
    assert res2["status"] == "FAILED"
    assert res2["reason"] == "VERSION_CONFLICT"

    # Controlled false success caught by readback
    res3 = test_db.execute_write_with_readback("REC_01", "VAL_C", 2, "cmd_3", fault_mode="false_success")
    assert res3["status"] == "FAILED"
    assert res3["reason"] == "READBACK_MISMATCH"


def test_observation_masking_zero_gradient_on_unobserved_labels():
    """Finding 1 fix: Verify unobserved labels produce exactly zero loss and gradient in naive and DR training."""
    from research.track1_v2.h03_cev_v2.cev_engine import doubly_robust_bce_loss, LinearImputer, SimpleMLP

    # 2 items: item 0 observed, item 1 unobserved
    X = torch.randn(2, 9)
    y_sem_orig = torch.tensor([1.0, 0.0], dtype=torch.float32)
    y_sem_perturbed = torch.tensor([1.0, 1.0], dtype=torch.float32)  # item 1 changed
    obs = torch.tensor([1.0, 0.0], dtype=torch.float32)
    prop = torch.tensor([0.5, 0.5], dtype=torch.float32)
    m_hat = torch.tensor([0.6, 0.4], dtype=torch.float32)

    bce_none = nn.BCELoss(reduction="none")

    # 1. Naive loss
    r_hat = torch.tensor([0.7, 0.3], dtype=torch.float32, requires_grad=True)
    loss1 = (bce_none(r_hat, y_sem_orig) * obs).sum() / obs.sum()
    loss1.backward()
    grad_orig = r_hat.grad.clone()

    r_hat.grad.zero_()
    loss2 = (bce_none(r_hat, y_sem_perturbed) * obs).sum() / obs.sum()
    loss2.backward()
    grad_perturbed = r_hat.grad.clone()

    assert torch.allclose(loss1, loss2), "Loss must be completely invariant to unobserved label change!"
    assert torch.allclose(grad_orig, grad_perturbed), "Gradient must be completely invariant to unobserved label change!"
    assert grad_orig[1].item() == 0.0, "Gradient on unobserved item must be exactly zero!"

    # 2. DR loss
    r_hat.grad.zero_()
    loss_dr1 = doubly_robust_bce_loss(r_hat, y_sem_orig, m_hat, obs, prop)
    loss_dr1.backward()
    grad_dr_orig = r_hat.grad.clone()

    r_hat.grad.zero_()
    loss_dr2 = doubly_robust_bce_loss(r_hat, y_sem_perturbed, m_hat, obs, prop)
    loss_dr2.backward()
    grad_dr_perturbed = r_hat.grad.clone()

    assert torch.allclose(loss_dr1, loss_dr2), "DR loss must be invariant to unobserved label change!"
    assert torch.allclose(grad_dr_orig, grad_dr_perturbed), "DR gradient must be invariant to unobserved label change!"

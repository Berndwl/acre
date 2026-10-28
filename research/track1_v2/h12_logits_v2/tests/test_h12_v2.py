"""
test_h12_v2.py - Independent Unit and Verification Tests for H12 v2

Tests:
1. Dataset split integrity and scenario counts (80 total: 30 train, 20 calib, 10 dev, 20 test).
2. Disjointness of split IDs and family separation.
3. Candidate permutation invariance mapping.
4. Conformal calibration quantile logic and prediction sets.
5. Credible mass set vs conformal set behavior.
6. Metric calculations (ECE, Brier, Wilson score interval, bootstrap difference).
7. Rule-based offline decision execution.
8. Zero-decode diagnostic readiness contract.
"""

import json
import pytest
from pathlib import Path

from research.track1_v2.h12_logits_v2.dataset import (
    load_benchmark_dataset,
    permute_scenario_candidates,
    PolicyOption,
    PolicyScenario,
)
from research.track1_v2.h12_logits_v2.metrics import (
    compute_conformal_threshold,
    get_conformal_set,
    get_credible_set,
    wilson_score_interval,
    compute_ece,
    compute_brier_score,
    paired_bootstrap_difference_ci,
    compute_latency_summary,
)
from research.track1_v2.h12_logits_v2.adapters import (
    RuleBasedAdapter,
    ZeroDecodeLogitsAdapterV2,
    RouteDecisionOutput,
)


def test_dataset_splits_and_integrity():
    splits = load_benchmark_dataset()
    assert len(splits["train"]) == 30, f"Expected 30 train, got {len(splits['train'])}"
    assert len(splits["calibration"]) == 20, f"Expected 20 calibration, got {len(splits['calibration'])}"
    assert len(splits["dev"]) == 10, f"Expected 10 dev, got {len(splits['dev'])}"
    assert len(splits["test"]) == 20, f"Expected 20 test, got {len(splits['test'])}"

    total_scenarios = sum(len(v) for v in splits.values())
    assert total_scenarios == 80

    # Verify ID disjointness
    ids_by_split = {split: {s.id for s in scenarios} for split, scenarios in splits.items()}
    all_ids = set()
    for split, ids in ids_by_split.items():
        overlap = all_ids.intersection(ids)
        assert not overlap, f"Found overlapping IDs in {split}: {overlap}"
        all_ids.update(ids)

    # Verify task families present
    for split_name in ["train", "calibration", "dev", "test"]:
        families = {s.family for s in splits[split_name]}
        assert len(families) >= 3, f"Split {split_name} should cover multiple task families, got {families}"


def test_permutation_invariance_mapping():
    scenario = PolicyScenario(
        id="test_perm",
        family="intent_routing",
        template_group="test_group",
        title="Test perm title",
        goal="Test perm goal",
        observed_state="State text",
        policy_rules="Policy text",
        options=[
            PolicyOption(key="A", id="ACTION_1", description="Desc 1"),
            PolicyOption(key="B", id="ACTION_2", description="Desc 2"),
            PolicyOption(key="C", id="ACTION_3", description="Desc 3"),
            PolicyOption(key="D", id="ACTION_4", description="Desc 4"),
        ],
        gold_key="C",
        gold_id="ACTION_3",
        rationale="Rationale text",
    )

    permuted = permute_scenario_candidates(scenario, seed=123)
    # The gold action ID must remain the same
    assert permuted.gold_id == "ACTION_3"
    # The gold key must correspond to the option containing ACTION_3
    matching_opts = [o for o in permuted.options if o.id == "ACTION_3"]
    assert len(matching_opts) == 1
    assert matching_opts[0].key == permuted.gold_key
    # Options must still have keys A, B, C, D
    assert [o.key for o in permuted.options] == ["A", "B", "C", "D"]


def test_conformal_calibration_math():
    # Synthetic calibration data: 20 samples
    # Suppose for 18 samples, true class prob is 0.85 -> non-conformity score = 0.15
    # For 2 samples, true class prob is 0.20 -> non-conformity score = 0.80
    calib_probs = []
    calib_golds = []
    for i in range(18):
        calib_probs.append({"A": 0.85, "B": 0.15})
        calib_golds.append("A")
    for i in range(2):
        calib_probs.append({"A": 0.20, "B": 0.80})
        calib_golds.append("A")

    # With alpha = 0.10, desired coverage = 90%
    # n = 20, ceil((20 + 1) * 0.90) / 20 = ceil(18.9) / 20 = 19 / 20 = 0.95
    # The 95th percentile of 18 0.15s and 2 0.80s is 0.80
    q_hat = compute_conformal_threshold(calib_probs, calib_golds, alpha=0.10)
    assert 0.15 <= q_hat <= 0.80

    # With q_hat = 0.80, threshold tau = 1 - q_hat = 0.20
    test_probs = {"A": 0.85, "B": 0.15}
    pred_set = get_conformal_set(test_probs, q_hat)
    assert "A" in pred_set
    # B has prob 0.15 < 0.20, so B should not be in set
    assert "B" not in pred_set


def test_credible_mass_vs_conformal_set():
    probs = {"A": 0.60, "B": 0.35, "C": 0.05}
    # 90% credible mass set accumulates until sum >= 0.90:
    # A (0.60) + B (0.35) = 0.95 >= 0.90 -> set is {"A", "B"}
    cred_set = get_credible_set(probs, mass_target=0.90)
    assert cred_set == ["A", "B"]

    # Conformal set depends on empirical calibration threshold q_hat
    # If q_hat is 0.30 (tau = 0.70), then only A (0.60 < 0.70) would fallback to top-1
    c_set = get_conformal_set(probs, q_hat=0.30)  # tau = 0.70
    assert c_set == ["A"]


def test_metrics_statistical_functions():
    # Wilson interval
    low, high = wilson_score_interval(18, 20, confidence=0.95)
    assert 0.65 < low < 0.90
    assert 0.90 < high <= 0.99

    # ECE
    confidences = [0.9, 0.9, 0.8, 0.8]
    correctness = [True, True, True, False]
    ece = compute_ece(confidences, correctness, n_bins=5)
    assert 0.0 <= ece <= 1.0

    # Brier
    p_dicts = [{"A": 1.0, "B": 0.0}, {"A": 0.0, "B": 1.0}]
    golds = ["A", "B"]
    brier = compute_brier_score(p_dicts, golds)
    assert brier == pytest.approx(0.0)

    # Bootstrap difference
    scores_a = [1.0, 1.0, 1.0, 1.0, 1.0]
    scores_b = [1.0, 0.0, 1.0, 0.0, 1.0]
    obs, ci_low, ci_high = paired_bootstrap_difference_ci(scores_a, scores_b, n_bootstraps=500)
    assert obs == pytest.approx(0.4)
    assert ci_low <= obs <= ci_high


def test_rule_based_adapter_offline():
    splits = load_benchmark_dataset()
    adapter = RuleBasedAdapter()
    scenario = splits["test"][0]
    pred = adapter.evaluate(scenario)
    assert isinstance(pred, RouteDecisionOutput)
    assert pred.selected_id != ""
    assert pred.selected_key != ""
    assert pred.confidence == 1.0
    assert pred.total_ms >= 0.0


def test_zero_decode_readiness_contract():
    adapter = ZeroDecodeLogitsAdapterV2(base_url="http://127.0.0.1:99999")  # Dead port
    splits = load_benchmark_dataset()
    scenario = splits["test"][0]
    pred = adapter.evaluate(scenario)
    # Must fail safely and diagnosticly without unhandled crash
    assert pred.is_abstention is True
    assert "Server error" in pred.raw_response or "unreachable" in pred.raw_response

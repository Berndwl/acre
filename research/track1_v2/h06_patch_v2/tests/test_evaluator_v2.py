"""Unit Tests for H6 v2 Evaluator: Semantics, Rejection, and Bootstrap Confidence Intervals."""
import pytest
import sys
from pathlib import Path

TRACK_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = Path(__file__).resolve().parents[4] / "src"
for p in [str(TRACK_DIR), str(SRC_DIR)]:
    if p not in sys.path:
        sys.path.insert(0, p)

from dataset_v2 import BenchmarkTurn, make_block, make_spec
from evaluator_v2 import evaluate_selector_on_v2_turns, compute_paired_bootstrap_ci
from patch_engine import UIPatch


class MockWrongSelector:
    """Always emits an update to the wrong target block."""
    def predict(self, prompt, current_spec):
        return UIPatch(op="update", target_id="chart-wrong-instance", title="Fout"), 0.05


def test_valid_but_semantically_wrong_patch_fails():
    """A patch that is syntactically valid Pydantic-wise but targets the wrong instance must fail CTA."""
    b1 = make_block("BarChart", "chart-correct-instance", "Juiste Grafiek")
    b2 = make_block("BarChart", "chart-wrong-instance", "Verkeerde Grafiek")
    spec = make_spec([b1, b2])

    turn = BenchmarkTurn(
        turn_id="turn_test_wrong_target",
        workflow_family="wf_analytics_metrics_charts",
        session_id="s_test",
        turn_index=1,
        prompt="Wijzig de eerste grafiek",
        initial_spec=spec,
        initial_client_state={},
        expected_op="update",
        expected_target_id="chart-correct-instance",
        expected_component="BarChart",
        expected_clarification=False,
        expected_rejection=False
    )

    metrics = evaluate_selector_on_v2_turns(MockWrongSelector(), [turn])
    assert metrics["valid_patch_rate_pct"] == 100.0
    assert metrics["complete_task_accuracy_pct"] == 0.0  # Must fail complete task accuracy!


def test_bootstrap_confidence_interval_calculation():
    """Bootstrap confidence intervals must correctly reflect difference and bounds."""
    scores_a = [True] * 30 + [False] * 10  # 75%
    scores_b = [True] * 20 + [False] * 20  # 50%

    mean_diff, ci_lower, ci_upper = compute_paired_bootstrap_ci(scores_a, scores_b, n_bootstraps=500, seed=42)
    assert mean_diff == 25.0
    assert ci_lower > 0.0  # Statistically significant advantage
    assert ci_upper > ci_lower

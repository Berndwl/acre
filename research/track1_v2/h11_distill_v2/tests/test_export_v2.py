"""Unit tests for programmatic verdict and status derivation."""
from __future__ import annotations

import json
from pathlib import Path
import pytest
from research.track1_v2.h11_distill_v2.run import derive_verdict_and_status


def test_verdict_missing_real_teacher_logs_never_supported():
    """Mock/synthetic or missing real teacher logs MUST produce PARTIAL and INCONCLUSIVE."""
    dummy_agg = {
        "gating_ablations": {
            "no_gate": {"mean_poison_rate_pct": 25.0},
            "technical_only": {"mean_poison_rate_pct": 15.0},
            "dual_gate": {"mean_poison_rate_pct": 2.0},
        },
        "model_comparisons": {
            "incremental_head": {"mean_coverage_pct": 80.0, "mean_legacy_loss_pct": 0.5},
            "tenant_scoped_knn": {"mean_coverage_pct": 70.0},
        },
        "paired_differences": {
            "incremental_vs_knn": {"ci95_lower": 4.5},
        },
    }

    # Case 1: All metrics met, but real teacher logs are MISSING
    status, verdict, criteria = derive_verdict_and_status(
        has_real_teacher_logs=False,
        aggregated=dummy_agg,
        smoke=False,
    )
    assert status == "PARTIAL", "Missing real teacher logs must produce PARTIAL"
    assert verdict == "INCONCLUSIVE", "Missing real teacher logs must produce INCONCLUSIVE"
    assert criteria["criterion_5_real_teacher_logs_present"] is False


def test_verdict_smoke_mode_never_supported():
    """Smoke mode must produce PARTIAL and INCONCLUSIVE."""
    dummy_agg = {
        "gating_ablations": {
            "no_gate": {"mean_poison_rate_pct": 25.0},
            "technical_only": {"mean_poison_rate_pct": 15.0},
            "dual_gate": {"mean_poison_rate_pct": 2.0},
        },
        "model_comparisons": {
            "incremental_head": {"mean_coverage_pct": 80.0, "mean_legacy_loss_pct": 0.5},
            "tenant_scoped_knn": {"mean_coverage_pct": 70.0},
        },
        "paired_differences": {
            "incremental_vs_knn": {"ci95_lower": 4.5},
        },
    }

    status, verdict, criteria = derive_verdict_and_status(
        has_real_teacher_logs=True,
        aggregated=dummy_agg,
        smoke=True,
    )
    assert status == "PARTIAL"
    assert verdict == "INCONCLUSIVE"
    assert criteria["criterion_6_smoke_mode_false"] is False


def test_verdict_complete_when_real_logs_present():
    """When real logs are present and smoke is false, status is COMPLETE."""
    dummy_agg = {
        "gating_ablations": {
            "no_gate": {"mean_poison_rate_pct": 25.0},
            "technical_only": {"mean_poison_rate_pct": 15.0},
            "dual_gate": {"mean_poison_rate_pct": 2.0},
        },
        "model_comparisons": {
            "incremental_head": {"mean_coverage_pct": 80.0, "mean_legacy_loss_pct": 0.5},
            "tenant_scoped_knn": {"mean_coverage_pct": 70.0},
        },
        "paired_differences": {
            "incremental_vs_knn": {"ci95_lower": 4.5},
        },
    }

    status, verdict, _ = derive_verdict_and_status(
        has_real_teacher_logs=True,
        aggregated=dummy_agg,
        smoke=False,
    )
    assert status == "COMPLETE"
    assert verdict == "SUPPORTED"

"""Unit tests for prequential stream, chronological monotonicity, and tenant conflict."""
from __future__ import annotations

import pytest
from research.track1_v2.h11_distill_v2.dataset import (
    generate_prequential_dataset,
    CONFLICTING_TENANT_QUERIES,
)
from research.track1_v2.h11_distill_v2.gates import DualVerificationGate, GateMode
from research.track1_v2.h11_distill_v2.models import FastFeatureEncoder, IncrementalSmallHead
from research.track1_v2.h11_distill_v2.run import run_prequential_replay


def test_chronological_ordering():
    _, stream, _ = generate_prequential_dataset(seed=42, base_count=10, stream_count=30, eval_count=5)
    timestamps = [ev.timestamp for ev in stream]
    for i in range(1, len(timestamps)):
        assert timestamps[i] >= timestamps[i - 1], "Prequential stream must be monotonically non-decreasing in time"


def test_prequential_predict_then_observe_then_update():
    enc = FastFeatureEncoder(use_real_model=False)
    base_train, stream, eval_suites = generate_prequential_dataset(seed=42, base_count=10, stream_count=15, eval_count=5)

    model = IncrementalSmallHead(enc, use_replay=True)
    model.fit_base(base_train, epochs=3)

    gate = DualVerificationGate(GateMode.DUAL_GATE)
    replay_stats = run_prequential_replay(stream, model, gate, budget=10, seed=42)

    assert replay_stats["total_stream_events"] == len(stream)
    assert replay_stats["accepted_training_items"] <= 10
    assert replay_stats["adaptation_time_ms"] > 0.0


def test_tenant_conflict_queries():
    """Verifies that identical query texts map to conflicting ground-truth per tenant."""
    for item in CONFLICTING_TENANT_QUERIES:
        q_retail_gt = item["tenant_retail"]
        q_logistics_gt = item["tenant_logistics"]
        assert q_retail_gt != q_logistics_gt, "Tenant conflict query must have different actions per tenant"

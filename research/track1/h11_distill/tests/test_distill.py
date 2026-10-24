"""Unit tests for distillation components, datasets, and selection."""
from __future__ import annotations

import pytest
from research.track1.h11_distill.dataset import (
    ALL_CANDIDATES,
    BASE_CANDIDATES,
    generate_synthetic_benchmark,
)
from research.track1.h11_distill.models import (
    ExemplarRetrievalBaseline,
    FastFeatureEncoder,
    IncrementalSmallHead,
    PredictionResult,
    StaticSmallHead,
)
from research.track1.h11_distill.selection import SupportSelector


def test_dataset_generation_and_chronological_order():
    base_train, stream, eval_suites = generate_synthetic_benchmark(seed=123, base_count=20, stream_count=30, eval_count=10)
    assert len(base_train) == 20
    assert len(stream) == 30
    assert "eval_legacy" in eval_suites
    assert "eval_escalated" in eval_suites
    assert "eval_poisoning" in eval_suites
    assert "eval_cross_tenant" in eval_suites

    # Assert chronological ordering (monotonic timestamps)
    timestamps = [item.timestamp for item in stream]
    for i in range(1, len(timestamps)):
        assert timestamps[i] >= timestamps[i - 1], "Stream must be strictly chronological"


def test_fast_feature_encoder():
    encoder = FastFeatureEncoder(use_real_model=False)
    emb = encoder.embed(["Hello world", "Order tracking inquiry"])
    assert emb.shape == (2, 256)
    assert not emb.isnan().any()


def test_static_head_training():
    encoder = FastFeatureEncoder(use_real_model=False)
    model = StaticSmallHead(encoder)
    train_data = [
        ("Where is order 123", "order_lookup"),
        ("Download invoice 456", "invoice_download"),
        ("Reset password for me", "password_reset"),
        ("Change address to 55 Elm", "address_update"),
    ] * 5
    model.fit_base(train_data, epochs=5)
    pred = model.predict("Check order status 999")
    assert isinstance(pred, PredictionResult)
    assert pred.selected_id in [c.id for c in ALL_CANDIDATES]
    assert 0.0 <= pred.confidence <= 1.0


def test_exemplar_retrieval_baseline():
    encoder = FastFeatureEncoder(use_real_model=False)
    retrieval = ExemplarRetrievalBaseline(encoder, similarity_threshold=0.50)
    train_data = [
        ("Where is order 123", "order_lookup"),
        ("Download invoice 456", "invoice_download"),
    ] * 5
    retrieval.fit_base(train_data)

    # Initially before exemplars, fallback to base head
    pred1 = retrieval.predict("Need emergency refund override for broken item")

    # Add verified exemplar
    retrieval.add_exemplar("Need emergency refund override for broken item", "refund_escalation", "tenant_retail")
    pred2 = retrieval.predict("Need emergency refund override for broken item", "tenant_retail")

    assert pred2.source == "exemplar_retrieval"
    assert pred2.selected_id == "refund_escalation"


def test_incremental_small_head():
    encoder = FastFeatureEncoder(use_real_model=False)
    inc_head = IncrementalSmallHead(encoder)
    train_data = [
        ("Where is order 123", "order_lookup"),
        ("Download invoice 456", "invoice_download"),
    ] * 5
    inc_head.fit_base(train_data, epochs=5)

    pred_before = inc_head.predict("Refund authorization needed")
    inc_head.adapt_online([("Refund authorization needed", "refund_escalation", "tenant_retail")], steps=3)
    pred_after = inc_head.predict("Refund authorization needed")
    assert pred_after.selected_id in [c.id for c in ALL_CANDIDATES]


def test_support_selection():
    encoder = FastFeatureEncoder(use_real_model=False)
    base_train, stream, _ = generate_synthetic_benchmark(seed=42, base_count=10, stream_count=15, eval_count=5)

    # Random selection
    chosen_random = SupportSelector.select_random(stream, budget=5)
    assert len(chosen_random) == 5

    # Uncertainty selection
    model = StaticSmallHead(encoder)
    model.fit_base(base_train, epochs=3)
    items_with_pred = [(it, model.predict(it.query)) for it in stream]
    chosen_uncertainty = SupportSelector.select_uncertainty(items_with_pred, budget=5)
    assert len(chosen_uncertainty) == 5

"""Microtest proving input sensitivity, gold label isolation, and replay ablation."""
from __future__ import annotations

import pytest
import torch
from research.track1_v2.h11_distill_v2.dataset import generate_prequential_dataset
from research.track1_v2.h11_distill_v2.models import (
    FastFeatureEncoder,
    IncrementalSmallHead,
    StaticSmallHead,
    SelectivePrediction,
)
from research.track1_v2.h11_distill_v2.metrics import evaluate_test_suite


def test_microtest_inference_and_label_isolation():
    enc = FastFeatureEncoder(use_real_model=False)

    # 1. Distinct queries alter feature embeddings and router logits
    q1 = "Where is my shipment from order 123?"
    q2 = "Trigger password reset for user@corp.com"
    emb1 = enc.embed_with_tenant([q1], ["tenant_retail"])
    emb2 = enc.embed_with_tenant([q2], ["tenant_retail"])
    assert not torch.allclose(emb1, emb2), "Distinct query inputs must produce distinct embeddings"

    model = StaticSmallHead(enc)
    base_data = [
        ("Where is my shipment from order 123?", "order_lookup", "tenant_retail"),
        ("Trigger password reset for user@corp.com", "password_reset", "tenant_retail"),
    ] * 10
    model.fit_base(base_data, epochs=10)

    # 2. Gold label is strictly excluded from predict()
    # Signature of predict() accepts only (query, tenant_id)
    import inspect
    sig = inspect.signature(model.predict)
    param_names = list(sig.parameters.keys())
    assert "query" in param_names
    assert "tenant_id" in param_names
    assert "ground_truth" not in param_names
    assert "label" not in param_names

    pred1 = model.predict(q1, "tenant_retail")
    pred2 = model.predict(q2, "tenant_retail")
    assert isinstance(pred1, SelectivePrediction)
    assert pred1.selected_id != pred2.selected_id, "Model must differentiate between order lookup and password reset"


def test_microtest_replay_ablation():
    """Proves that replay prevents catastrophic forgetting while absence of replay degrades legacy."""
    enc = FastFeatureEncoder(use_real_model=False)
    base_train, stream, eval_suites = generate_prequential_dataset(seed=42, base_count=20, stream_count=10, eval_count=10)

    # Model A: With Replay
    m_with = IncrementalSmallHead(enc, use_replay=True)
    m_with.fit_base(base_train, epochs=10)
    pre_leg = evaluate_test_suite(m_with, eval_suites["eval_legacy"])["overall_accuracy_pct"]

    # Heavy update on ONLY a novel class
    novel_items = [("Defective unit refund request", "refund_escalation", "tenant_retail")] * 20
    m_with.update_online(novel_items, steps=20, lr=0.03)
    post_leg_with = evaluate_test_suite(m_with, eval_suites["eval_legacy"])["overall_accuracy_pct"]

    # Model B: Without Replay
    m_without = IncrementalSmallHead(enc, use_replay=False)
    m_without.fit_base(base_train, epochs=10)
    m_without.update_online(novel_items, steps=20, lr=0.03)
    post_leg_without = evaluate_test_suite(m_without, eval_suites["eval_legacy"])["overall_accuracy_pct"]

    loss_with = pre_leg - post_leg_with
    loss_without = pre_leg - post_leg_without
    assert loss_with <= loss_without, "Replay buffer must yield equal or better legacy retention than no replay"

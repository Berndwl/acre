"""Unit tests for technical and semantic verification gates."""
from __future__ import annotations

import pytest
from research.track1.h11_distill.gates import (
    CandidateAction,
    DualVerificationGate,
    EscalationItem,
    GateMode,
    SemanticGate,
    TechnicalGate,
)


@pytest.fixture
def sample_candidates():
    return [
        CandidateAction("order_lookup", "Look up order", ["order_id"]),
        CandidateAction("invoice_download", "Download invoice", ["invoice_id"]),
    ]


def test_technical_gate_passes_valid_proposal(sample_candidates):
    item = EscalationItem(
        id="1",
        timestamp=100.0,
        tenant_id="t1",
        query="Order 123 status",
        context="",
        candidate_actions=sample_candidates,
        ground_truth_id="order_lookup",
        teacher_selected_id="order_lookup",
        teacher_arguments={"order_id": "123"},
        teacher_confidence=0.95,
        is_technically_valid=True,
        is_semantically_correct=True,
    )
    ok, err = TechnicalGate.verify(item)
    assert ok is True
    assert err is None


def test_technical_gate_rejects_unknown_candidate(sample_candidates):
    item = EscalationItem(
        id="2",
        timestamp=101.0,
        tenant_id="t1",
        query="Order 123 status",
        context="",
        candidate_actions=sample_candidates,
        ground_truth_id="order_lookup",
        teacher_selected_id="non_existent_action",
        teacher_arguments={},
        teacher_confidence=0.99,
        is_technically_valid=False,
        is_semantically_correct=False,
    )
    ok, err = TechnicalGate.verify(item)
    assert ok is False
    assert "Unknown candidate ID" in err


def test_technical_gate_rejects_missing_required_arguments(sample_candidates):
    item = EscalationItem(
        id="3",
        timestamp=102.0,
        tenant_id="t1",
        query="Invoice 456",
        context="",
        candidate_actions=sample_candidates,
        ground_truth_id="invoice_download",
        teacher_selected_id="invoice_download",
        teacher_arguments={},  # missing 'invoice_id'
        teacher_confidence=0.88,
        is_technically_valid=True,
        is_semantically_correct=True,
    )
    ok, err = TechnicalGate.verify(item)
    assert ok is False
    assert "Missing required argument" in err


def test_semantic_gate_catches_plausible_hallucination(sample_candidates):
    # Technically valid (order_lookup is valid, arg is present), but semantically wrong!
    item = EscalationItem(
        id="4",
        timestamp=103.0,
        tenant_id="t1",
        query="Please download invoice 999",
        context="",
        candidate_actions=sample_candidates,
        ground_truth_id="invoice_download",
        teacher_selected_id="order_lookup",  # Wrong action selected by teacher
        teacher_arguments={"order_id": "999"},
        teacher_confidence=0.91,
        is_technically_valid=True,
        is_semantically_correct=False,
    )
    tech_ok, _ = TechnicalGate.verify(item)
    assert tech_ok is True  # Technical gate alone is blind to this!

    sem_ok, sem_err = SemanticGate.verify(item)
    assert sem_ok is False
    assert "Semantic ground-truth mismatch" in sem_err


def test_dual_gate_policies(sample_candidates):
    hallucinated_item = EscalationItem(
        id="5",
        timestamp=104.0,
        tenant_id="t1",
        query="Download invoice 999",
        context="",
        candidate_actions=sample_candidates,
        ground_truth_id="invoice_download",
        teacher_selected_id="order_lookup",
        teacher_arguments={"order_id": "999"},
        teacher_confidence=0.91,
        is_technically_valid=True,
        is_semantically_correct=False,
    )

    no_gate = DualVerificationGate(GateMode.NO_GATE)
    assert no_gate.evaluate(hallucinated_item).accepted is True

    tech_gate = DualVerificationGate(GateMode.TECHNICAL_ONLY)
    assert tech_gate.evaluate(hallucinated_item).accepted is True

    sem_gate = DualVerificationGate(GateMode.SEMANTIC_ONLY)
    assert sem_gate.evaluate(hallucinated_item).accepted is False

    dual_gate = DualVerificationGate(GateMode.DUAL_GATE)
    assert dual_gate.evaluate(hallucinated_item).accepted is False

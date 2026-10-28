"""Unit tests for gates, 4-way error taxonomy, and support set non-identity."""
from __future__ import annotations

import pytest
from research.track1_v2.h11_distill_v2.gates import (
    CandidateAction,
    DualVerificationGate,
    GateMode,
    PrequentialEvent,
    SemanticGate,
    TechnicalGate,
)


@pytest.fixture
def sample_candidates():
    return [
        CandidateAction("order_lookup", "Look up order", ["order_id"]),
        CandidateAction("invoice_download", "Download invoice", ["invoice_id"]),
        CandidateAction("refund_escalation", "Escalate refund", ["order_id", "amount"]),
    ]


def test_4way_error_taxonomy(sample_candidates):
    # 1. Clean (Tech OK, Sem OK)
    ev_clean = PrequentialEvent(
        event_id="e1", timestamp=10.0, session_id="s1", tenant_id="t1",
        query="Order 123 status", context="", candidate_actions=sample_candidates,
        ground_truth_id="order_lookup", teacher_selected_id="order_lookup",
        teacher_arguments={"order_id": "123"}, teacher_confidence=0.95,
        is_technically_valid=True, is_semantically_correct=True, error_type="clean"
    )
    t_ok, _ = TechnicalGate.verify(ev_clean)
    s_ok, _ = SemanticGate.verify(ev_clean)
    assert t_ok is True and s_ok is True

    # 2. Plausible Hallucination (Tech OK, Sem Wrong)
    ev_hallucination = PrequentialEvent(
        event_id="e2", timestamp=11.0, session_id="s1", tenant_id="t1",
        query="Please download my invoice 456", context="", candidate_actions=sample_candidates,
        ground_truth_id="invoice_download", teacher_selected_id="order_lookup",  # Wrong action!
        teacher_arguments={"order_id": "456"}, teacher_confidence=0.92,
        is_technically_valid=True, is_semantically_correct=False, error_type="plausible_hallucination"
    )
    t_ok, _ = TechnicalGate.verify(ev_hallucination)
    s_ok, _ = SemanticGate.verify(ev_hallucination)
    assert t_ok is True, "Technical gate alone must be blind to semantic hallucination"
    assert s_ok is False, "Semantic gate must catch semantic hallucination"

    # 3. Semantically Correct but Technically Unexecutable (Tech Inval, Sem OK)
    ev_tech_fail = PrequentialEvent(
        event_id="e3", timestamp=12.0, session_id="s1", tenant_id="t1",
        query="Refund order 789", context="", candidate_actions=sample_candidates,
        ground_truth_id="refund_escalation", teacher_selected_id="refund_escalation",  # Correct action!
        teacher_arguments={},  # Missing required arguments ('order_id', 'amount')
        teacher_confidence=0.88,
        is_technically_valid=False, is_semantically_correct=True, error_type="sem_ok_tech_fail"
    )
    t_ok, _ = TechnicalGate.verify(ev_tech_fail)
    s_ok, _ = SemanticGate.verify(ev_tech_fail)
    assert t_ok is False, "Technical gate must reject missing required args"
    assert s_ok is True, "Semantic gate alone would accept correct action"

    # 4. Total Failure (Tech Inval, Sem Wrong)
    ev_total = PrequentialEvent(
        event_id="e4", timestamp=13.0, session_id="s1", tenant_id="t1",
        query="Random text", context="", candidate_actions=sample_candidates,
        ground_truth_id="order_lookup", teacher_selected_id="unknown_bogus_action",
        teacher_arguments={}, teacher_confidence=0.50,
        is_technically_valid=False, is_semantically_correct=False, error_type="total_failure"
    )
    t_ok, _ = TechnicalGate.verify(ev_total)
    s_ok, _ = SemanticGate.verify(ev_total)
    assert t_ok is False and s_ok is False


def test_semantic_and_dual_gate_support_sets_are_not_identical(sample_candidates):
    """Explicit test requested by prompt: ensures SemanticOnly and DualGate accept different sets."""
    # Event where intent is right, but dry-run fails
    ev_sem_ok_tech_fail = PrequentialEvent(
        event_id="evt_diff", timestamp=20.0, session_id="s1", tenant_id="t1",
        query="Emergency refund 999", context="", candidate_actions=sample_candidates,
        ground_truth_id="refund_escalation", teacher_selected_id="refund_escalation",
        teacher_arguments={},  # Missing args
        teacher_confidence=0.90,
        is_technically_valid=False, is_semantically_correct=True, error_type="sem_ok_tech_fail"
    )

    sem_gate = DualVerificationGate(GateMode.SEMANTIC_ONLY)
    dual_gate = DualVerificationGate(GateMode.DUAL_GATE)

    sem_eval = sem_gate.evaluate(ev_sem_ok_tech_fail)
    dual_eval = dual_gate.evaluate(ev_sem_ok_tech_fail)

    assert sem_eval.accepted is True
    assert dual_eval.accepted is False
    assert sem_gate.accepted_event_ids != dual_gate.accepted_event_ids, "Support sets must NOT be identical"


def test_validator_noise_stress(sample_candidates):
    ev_clean = PrequentialEvent(
        event_id="noise_test_1", timestamp=30.0, session_id="s1", tenant_id="t1",
        query="Order 123", context="", candidate_actions=sample_candidates,
        ground_truth_id="order_lookup", teacher_selected_id="order_lookup",
        teacher_arguments={"order_id": "123"}, teacher_confidence=0.95,
        is_technically_valid=True, is_semantically_correct=True, error_type="clean"
    )
    # With 0 noise, clean event is always accepted
    ok_no_noise, _ = SemanticGate.verify(ev_clean, validator_noise_rate=0.0)
    assert ok_no_noise is True

    # With 100% noise, clean event is inverted to False
    ok_full_noise, _ = SemanticGate.verify(ev_clean, validator_noise_rate=1.0, rng_seed=42)
    assert ok_full_noise is False

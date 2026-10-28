"""Tests for H1 v2 CNS Compiler including evaluator validation."""
from __future__ import annotations

import numpy as np
import pytest
import torch

from research.track1_v2.h01_cns_v2.contracts import (
    CapabilityCandidate,
    ContextEntity,
    DecisionOutput,
    EvaluationExample,
    SlotDefinition,
)
from research.track1_v2.h01_cns_v2.dataset import audit_leakage, generate_v2_dataset, split_by_group
from research.track1_v2.h01_cns_v2.evaluator import compute_paired_bootstrap_ci, evaluate_pipeline
from research.track1_v2.h01_cns_v2.models import (
    BilinearCandidateSelector,
    RuleLexicalSelector,
    TypeConstrainedSlotBinder,
)
from research.track1_v2.h01_cns_v2.registry import load_grounded_candidates


def test_leakage_audit_strictly_zero():
    std, unseen = generate_v2_dataset(seed=42)
    splits = split_by_group(std, seed=42)
    audit = audit_leakage(splits["train"], splits["test"])
    assert audit["exact_query_overlap_count"] == 0
    assert audit["normalized_query_overlap_count"] == 0
    assert audit["group_id_overlap_count"] == 0
    assert audit["leakage_detected"] is False


def test_evaluator_validation_against_intentionally_wrong_predictions():
    candidates = load_grounded_candidates()
    binder = TypeConstrainedSlotBinder(confidence_threshold=0.35, enable_type_constraints=True)

    # Intentionally dummy selector that always picks the WRONG capability
    class WrongSelector:
        def select(self, query):
            return "orders.mark_shipped", 0.99, {}, 0.1

    ex = EvaluationExample(
        example_id="test_wrong",
        group_id="grp_test",
        tool_family="orders",
        query="Bekijk order 1234",
        context_entities=[ContextEntity("e1", "integer", 1234, "order_id")],
        gold_capability_id="orders.get",  # Gold is orders.get, selector predicts orders.mark_shipped
        gold_slots={"order_id": 1234},
        expected_decision=DecisionOutput.EXECUTE,
    )

    res = evaluate_pipeline(WrongSelector(), binder, [ex], candidates)
    # Capability and complete match MUST fail
    assert res["capability_accuracy"] == 0.0
    assert res["complete_task_accuracy"] == 0.0


def test_evaluator_catches_missing_slot():
    candidates = load_grounded_candidates()
    binder = TypeConstrainedSlotBinder(confidence_threshold=0.35, enable_type_constraints=True)

    # Context has NO order_id entity
    ex = EvaluationExample(
        example_id="test_missing",
        group_id="grp_test",
        tool_family="orders",
        query="Bekijk order 1234",
        context_entities=[ContextEntity("e_distr", "string", "onzin", "memo")],
        gold_capability_id="orders.get",
        gold_slots={"order_id": 1234},
        expected_decision=DecisionOutput.EXECUTE,
    )

    class FixedSelector:
        def select(self, query):
            return "orders.get", 0.9, {}, 0.1

    res = evaluate_pipeline(FixedSelector(), binder, [ex], candidates)
    # The binder should notice missing slot, so complete task match fails
    assert res["complete_task_accuracy"] == 0.0


def test_evaluator_catches_enum_violation():
    binder = TypeConstrainedSlotBinder(confidence_threshold=0.35, enable_type_constraints=True)
    cap = CapabilityCandidate(
        id="ui.BarChart",
        name="BarChart",
        domain="ui_components",
        description="Bar chart visualization",
        operation_class="RENDER",
        slots=(SlotDefinition(name="measure", type="string", required=True, allowed_values=("verhuur", "omzet")),),
    )

    # Entity has value not in allowed_values
    entities = [ContextEntity("e1", "string", "ongeldige_waarde", "measure")]
    res, _ = binder.bind_and_decide(cap, 0.9, "Toon grafiek van ongeldige_waarde", entities)
    assert res.decision_output == DecisionOutput.CLARIFY  # Invalid enum cannot bind


def test_genuine_bilinear_selector_interaction():
    dim = 64
    bilinear = BilinearCandidateSelector(dim=dim, random_state=42)
    assert bilinear.W.shape == (dim, dim), f"Expected W shape ({dim}, {dim}), got {bilinear.W.shape}"

    # Verify query-candidate interaction scoring
    q = np.random.randn(dim).astype(np.float32)
    c_vecs = {
        "cap_a": np.random.randn(dim).astype(np.float32),
        "cap_b": np.random.randn(dim).astype(np.float32),
        "unseen_cap": np.random.randn(dim).astype(np.float32),  # New unseen candidate
    }

    bilinear.is_fitted = True
    bilinear._candidate_vectors = c_vecs

    # Dynamic candidate scoring including unseen candidate!
    best_id, conf, scores, dur = bilinear.select(q, active_candidate_ids=["cap_a", "unseen_cap"])
    assert best_id in {"cap_a", "unseen_cap"}
    assert "cap_b" not in scores  # Excluded from active candidates
    assert abs(sum(scores.values()) - 1.0) < 1e-4  # Softmax normalized


def test_bootstrap_paired_ci():
    flags_a = [True] * 80 + [False] * 20
    flags_b = [True] * 40 + [False] * 60
    diff, ci_l, ci_u = compute_paired_bootstrap_ci(flags_a, flags_b, n_bootstraps=500, seed=42)
    assert diff == pytest.approx(0.40, abs=0.01)
    assert ci_l > 0.20
    assert ci_u < 0.60

"""Unit and smoke tests for H1 CNS Compiler."""
from __future__ import annotations

import pytest

from research.track1.h01_cns.contracts import (
    CapabilityCandidate,
    ContextEntity,
    DecisionOutput,
    ExecutionPolicy,
    SlotDefinition,
)
from research.track1.h01_cns.dataset import create_splits, generate_benchmark_dataset
from research.track1.h01_cns.models import (
    RuleLexicalSelector,
    TypeConstrainedSlotBinder,
)
from research.track1.h01_cns.registry import load_grounded_candidates


def test_load_grounded_candidates():
    candidates = load_grounded_candidates()
    assert len(candidates) >= 10, f"Expected at least 10 candidates, got {len(candidates)}"
    assert "orders.get" in candidates
    assert "orders.mark_shipped" in candidates
    assert "ui.BarChart" in candidates

    # Check slot definitions
    order_get = candidates["orders.get"]
    slot_names = [s.name for s in order_get.slots]
    assert "order_id" in slot_names


def test_dataset_generation_and_splits():
    std_examples, unseen_examples = generate_benchmark_dataset(seed=123)
    assert len(std_examples) > 100
    assert len(unseen_examples) > 10

    splits = create_splits(std_examples)
    train_ex = splits["train"]
    dev_ex = splits["dev"]
    cal_ex = splits["calibration"]
    test_ex = splits["test"]

    assert len(train_ex) > len(dev_ex)
    assert len(train_ex) + len(dev_ex) + len(cal_ex) + len(test_ex) == len(std_examples)

    # Check that unseen capability IDs do NOT leak into train set
    train_cap_ids = {e.gold_capability_id for e in train_ex}
    unseen_cap_ids = {e.gold_capability_id for e in unseen_examples}
    assert train_cap_ids.isdisjoint(unseen_cap_ids), "Unseen capabilities must not appear in train set"


def test_type_constrained_pointer_valid_binding():
    binder = TypeConstrainedSlotBinder(confidence_threshold=0.3, enable_type_constraints=True)
    cap = CapabilityCandidate(
        id="orders.get",
        name="Orders Get",
        domain="orders",
        description="Read authoritative order state",
        operation_class="READ",
        slots=(SlotDefinition(name="order_id", type="integer", required=True),),
        risk_level="LOW",
    )

    entities = [
        ContextEntity(entity_id="e1", type="integer", value=1842, label="order_id"),
        ContextEntity(entity_id="e2", type="string", value="Deventer", label="city"),
    ]

    res = binder.bind_and_decide(
        capability=cap,
        capability_confidence=0.9,
        query="Haal order 1842 op",
        context_entities=entities,
    )

    assert res.decision_output == DecisionOutput.EXECUTE
    assert res.slot_bindings["order_id"].bound_value == 1842
    assert res.slot_bindings["order_id"].is_type_valid is True


def test_type_constrained_pointer_missing_argument():
    binder = TypeConstrainedSlotBinder(confidence_threshold=0.3, enable_type_constraints=True)
    cap = CapabilityCandidate(
        id="orders.mark_shipped",
        name="Orders Mark Shipped",
        domain="orders",
        description="Mark order as shipped",
        operation_class="UPDATE",
        slots=(SlotDefinition(name="order_id", type="integer", required=True),),
        risk_level="LOW",
    )

    # Context has only a string, NO integer order_id
    entities = [
        ContextEntity(entity_id="e_str", type="string", value="onzin", label="tag"),
    ]

    res = binder.bind_and_decide(
        capability=cap,
        capability_confidence=0.85,
        query="Markeer de bestelling als verzonden",
        context_entities=entities,
    )

    # Must abstain with CLARIFY
    assert res.decision_output == DecisionOutput.CLARIFY
    assert "Missing required argument" in str(res.clarification_reason)


def test_high_risk_escalation():
    binder = TypeConstrainedSlotBinder(confidence_threshold=0.3, enable_type_constraints=True)
    cap = CapabilityCandidate(
        id="admin.delete_account",
        name="Delete Account",
        domain="admin",
        description="Permanently delete account",
        operation_class="DELETE",
        slots=(SlotDefinition(name="account_id", type="string", required=True),),
        risk_level="HIGH",
    )

    entities = [
        ContextEntity(entity_id="acc", type="string", value="ACC-123", label="account_id"),
    ]

    res = binder.bind_and_decide(
        capability=cap,
        capability_confidence=0.95,
        query="Verwijder account ACC-123",
        context_entities=entities,
    )

    assert res.decision_output == DecisionOutput.ESCALATE


def test_rule_lexical_selector():
    candidates = load_grounded_candidates()
    selector = RuleLexicalSelector(candidates)

    best_id, conf, scores = selector.select("Toon details van order 1842")
    assert best_id in {"orders.get", "orders.mark_shipped"}
    assert conf > 0.0

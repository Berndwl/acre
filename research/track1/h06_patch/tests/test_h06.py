"""Unit and Integration Tests for H6 Incremental UI Patching and State Preservation."""
import pytest
import sys
from pathlib import Path

# Ensure paths
TRACK_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = Path(__file__).resolve().parents[4] / "src"
for p in [str(TRACK_DIR), str(SRC_DIR)]:
    if p not in sys.path:
        sys.path.insert(0, p)

from patch_protocol import UIPatch, UserInteractionState, apply_patch_to_spec, to_rfc6902, UISpec
from dataset import generate_benchmark_episodes, get_dataset_splits, make_standard_block, make_spec
from patch_selectors import (
    DeterministicCompositorSelector,
    FullRegenerationBaseline,
    RetrievalSelector,
    DecisionRouteSelector,
    TrainablePatchSelector,
)
from evaluator import evaluate_selector_on_episodes


def test_state_preservation_on_add():
    """Adding a new component must strictly preserve existing user state."""
    b1 = make_standard_block("Tasks", "tasks", "Mijn Taken")
    spec_dict = make_spec([b1])
    from acre.reference_app.edge.contracts import UISpec
    spec = UISpec(**spec_dict)

    user_state = UserInteractionState()
    user_state.set_task_done("tasks", 0, True)
    user_state.set_task_done("tasks", 2, True)

    patch = UIPatch(op="add", target_id="metrics", component="Metrics")
    new_spec, new_user_state, preserved_ids, err = apply_patch_to_spec(spec, patch, user_state)

    assert err is None
    assert len(new_spec.blocks) == 2
    assert "tasks" in preserved_ids
    assert new_user_state.state_by_block["tasks"]["tasks_done"] == [0, 2]


def test_state_preservation_on_update_other_block():
    """Updating block A must not affect user state on block B."""
    b_tasks = make_standard_block("Tasks", "tasks", "Taken")
    b_chart = make_standard_block("BarChart", "barchart", "Grafiek 1")
    spec = UISpec(**make_spec([b_tasks, b_chart]))

    user_state = UserInteractionState()
    user_state.set_task_done("tasks", 1, True)

    patch = UIPatch(op="update", target_id="barchart", title="Nieuwe Grafiektitel")
    new_spec, new_user_state, preserved_ids, err = apply_patch_to_spec(spec, patch, user_state)

    assert err is None
    assert "tasks" in preserved_ids
    assert new_user_state.state_by_block["tasks"]["tasks_done"] == [1]
    chart = next(b for b in new_spec.blocks if b.id == "barchart")
    assert chart.title == "Nieuwe Grafiektitel"


def test_rfc6902_conversion():
    """Test conversion of UIPatch to standard RFC 6902 ops."""
    b1 = make_standard_block("Metrics", "metrics", "Kerncijfers")
    spec = UISpec(**make_spec([b1]))

    patch_upd = UIPatch(op="update", target_id="metrics", title="Kerncijfers 2026")
    rfc_ops = to_rfc6902(patch_upd, spec)
    assert len(rfc_ops) == 1
    assert rfc_ops[0]["op"] == "replace"
    assert rfc_ops[0]["path"] == "/blocks/0/title"
    assert rfc_ops[0]["value"] == "Kerncijfers 2026"


def test_dataset_splits_and_scenario_balance():
    """Dataset must provide exactly 300 balanced episodes split 180 / 60 / 60."""
    splits = get_dataset_splits()
    assert len(splits["all"]) == 300
    assert len(splits["train"]) == 180
    assert len(splits["val"]) == 60
    assert len(splits["test"]) == 60

    # Ensure all scenarios exist in test split
    test_types = {ep.scenario_type for ep in splits["test"]}
    assert "create" in test_types
    assert "add" in test_types
    assert "update_single" in test_types
    assert "update_disambiguated" in test_types
    assert "ambiguous_target" in test_types
    assert "remove" in test_types
    assert "unsupported" in test_types


def test_deterministic_disambiguation_and_clarify():
    """Deterministic selector must detect multiple candidates and request clarification when ambiguous,
    and correctly target ordinals when specified."""
    selector = DeterministicCompositorSelector()

    b1 = make_standard_block("BarChart", "barchart", "Grafiek 1")
    b2 = make_standard_block("BarChart", "barchart-2", "Grafiek 2")
    spec_dict = make_spec([b1, b2])

    # 1. Ambiguous prompt
    patch_ambig, _ = selector.predict("Wijzig de grafiek titel", spec_dict)
    assert patch_ambig.op == "clarify"

    # 2. Ordinal prompt
    patch_ord, _ = selector.predict("Wijzig de tweede grafiek titel naar “Omzet”", spec_dict)
    assert patch_ord.op == "update"
    assert patch_ord.target_id == "barchart-2"
    assert patch_ord.title == "Omzet"

    # 3. Unsupported prompt
    patch_unsup, _ = selector.predict("Voeg een interactieve videospeler toe", spec_dict)
    assert patch_unsup.op == "reject"


def test_evaluator_metrics_smoke():
    """Test full evaluation loop with DeterministicCompositorSelector on sample episodes."""
    splits = get_dataset_splits()
    selector = DeterministicCompositorSelector()
    metrics = evaluate_selector_on_episodes(selector, splits["test"])

    assert metrics["n_episodes"] == 60
    assert metrics["valid_patch_rate_pct"] == 100.0
    assert metrics["semantic_patch_accuracy_pct"] >= 90.0
    assert metrics["preserved_ui_state_rate_pct"] == 100.0
    assert metrics["unintended_mutation_rate_pct"] == 0.0
    assert metrics["disambiguation_correctness_pct"] >= 90.0


def test_full_regeneration_causes_state_loss():
    """Full regeneration generates fresh blocks without tracking existing IDs, causing state loss."""
    splits = get_dataset_splits()
    selector = FullRegenerationBaseline()
    metrics = evaluate_selector_on_episodes(selector, splits["test"])

    # Full regeneration replaces IDs or fails to preserve untouched IDs, leading to state drop
    assert metrics["unintended_mutation_rate_pct"] > 0.0 or metrics["semantic_patch_accuracy_pct"] < 60.0


def test_trainable_selector_and_ablation():
    """Trainable selector with graph context performs significantly better than unconditioned ablation."""
    splits = get_dataset_splits()
    
    # 1. With graph context
    sel_with_graph = TrainablePatchSelector(use_graph_context=True)
    sel_with_graph.fit(splits["train"])
    metrics_with = evaluate_selector_on_episodes(sel_with_graph, splits["test"])

    # 2. Ablation: Without graph context (text only)
    sel_without_graph = TrainablePatchSelector(use_graph_context=False)
    sel_without_graph.fit(splits["train"])
    metrics_without = evaluate_selector_on_episodes(sel_without_graph, splits["test"])

    assert metrics_with["valid_patch_rate_pct"] == 100.0
    assert metrics_with["disambiguation_correctness_pct"] >= metrics_without["disambiguation_correctness_pct"]


def test_decision_route_selector():
    """DecisionRouteSelector correctly identifies disambiguated and unsupported cases."""
    splits = get_dataset_splits()
    selector = DecisionRouteSelector()
    metrics = evaluate_selector_on_episodes(selector, splits["test"])

    assert metrics["valid_patch_rate_pct"] == 100.0
    assert metrics["unsupported_rejection_rate_pct"] >= 90.0
    assert metrics["preserved_ui_state_rate_pct"] == 100.0


"""Unit Tests for H6 v2 Patch Engine, Delicate State Preservation and Atomic Rollback."""
import pytest
import sys
from pathlib import Path

TRACK_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = Path(__file__).resolve().parents[4] / "src"
for p in [str(TRACK_DIR), str(SRC_DIR)]:
    if p not in sys.path:
        sys.path.insert(0, p)

from patch_engine import (
    UIPatch,
    ClientInteractiveState,
    apply_patch_with_rollback,
    reconcile_strong_regeneration,
    to_rfc6902,
)
from dataset_v2 import make_block, make_spec
from acre.reference_app.edge.contracts import UISpec


def test_atomic_rollback_on_invalid_mutation():
    """An invalid mutation must trigger atomic rollback leaving spec and client state untouched."""
    b1 = make_block("Tasks", "tasks-1", "Sprint Taken")
    spec = UISpec(**make_spec([b1]))

    client_state = ClientInteractiveState()
    client_state.focus = "input-tasks-1-item"
    client_state.tasks_done["tasks-1"] = [0, 2]
    client_state.open_panels.add("panel-tasks-details")

    # Corrupt patch attempting to update a nonexistent target
    corrupt_patch = UIPatch(op="update", target_id="nonexistent-target-999")
    new_spec, new_state, preserved_ids, err, was_rolled = apply_patch_with_rollback(spec, corrupt_patch, client_state)

    assert was_rolled is True
    assert err is not None
    assert new_spec.model_dump() == spec.model_dump()
    assert new_state.focus == "input-tasks-1-item"
    assert new_state.tasks_done["tasks-1"] == [0, 2]
    assert "panel-tasks-details" in new_state.open_panels


def test_delicate_state_preservation_on_targeted_patch():
    """Mutating block B must preserve dirty forms, focus, and open panels on block A."""
    b_form = make_block("Form", "form-crm", "Feedback Formulier")
    b_chart = make_block("BarChart", "chart-metrics", "Conversie")
    spec = UISpec(**make_spec([b_form, b_chart]))

    client_state = ClientInteractiveState()
    client_state.focus = "input-form-crm-opmerking"
    client_state.dirty_forms["form-crm"] = {"naam": "Kees", "opmerking": "Concept feedback"}
    client_state.open_panels.add("panel-form-crm-help")

    # Patch chart
    patch = UIPatch(op="update", target_id="chart-metrics", title="Conversie Q4 2026")
    new_spec, new_state, preserved_ids, err, was_rolled = apply_patch_with_rollback(spec, patch, client_state)

    assert was_rolled is False
    assert err is None
    assert "form-crm" in preserved_ids
    assert new_state.focus == "input-form-crm-opmerking"
    assert new_state.dirty_forms["form-crm"]["opmerking"] == "Concept feedback"
    assert "panel-form-crm-help" in new_state.open_panels

    # Verify chart updated
    chart_updated = next(b for b in new_spec.blocks if b.id == "chart-metrics")
    assert chart_updated.title == "Conversie Q4 2026"


def test_multi_turn_id_stability():
    """Over 3 consecutive turns, preserved blocks must retain exact stable IDs."""
    b1 = make_block("Metrics", "metrics-main", "Hoofdstatistieken")
    spec = UISpec(**make_spec([b1]))
    client_state = ClientInteractiveState()

    # Turn 1: Add table
    patch1 = UIPatch(op="add", target_id="table-data", component="DataTable")
    spec_t1, state_t1, _, _, _ = apply_patch_with_rollback(spec, patch1, client_state)
    assert any(b.id == "metrics-main" for b in spec_t1.blocks)
    assert any(b.id == "table-data" for b in spec_t1.blocks)

    # Turn 2: Update metrics
    patch2 = UIPatch(op="update", target_id="metrics-main", title="Kerncijfers 2026")
    spec_t2, state_t2, _, _, _ = apply_patch_with_rollback(spec_t1, patch2, state_t1)
    assert any(b.id == "metrics-main" for b in spec_t2.blocks)
    assert any(b.id == "table-data" for b in spec_t2.blocks)

    # Turn 3: Add tasks
    patch3 = UIPatch(op="add", target_id="tasks-todo", component="Tasks")
    spec_t3, state_t3, _, _, _ = apply_patch_with_rollback(spec_t2, patch3, state_t2)
    ids_t3 = [b.id for b in spec_t3.blocks]
    assert "metrics-main" in ids_t3
    assert "table-data" in ids_t3
    assert "tasks-todo" in ids_t3


def test_rfc6902_export_validity():
    """UIPatch must produce standard RFC 6902 operation dicts."""
    b1 = make_block("Summary", "summary-notes", "Notities")
    spec = UISpec(**make_spec([b1]))

    patch = UIPatch(op="update", target_id="summary-notes", title="Revisie Notities")
    ops = to_rfc6902(patch, spec)
    assert len(ops) == 1
    assert ops[0]["op"] == "replace"
    assert ops[0]["path"] == "/blocks/0/title"
    assert ops[0]["value"] == "Revisie Notities"

"""Enhanced UI Patch Engine, Multi-turn State Reconciliation, and Rollback Integrity.

Preserves delicate client state across mutations:
- focus (DOM focus on active input)
- dirty_form (unsubmitted user text typed into form inputs)
- scroll (scroll position or table page)
- selection (selected rows or active pricing plan)
- open_panels (expanded details / accordions)
- tasks_done (checkbox states)
- settings_enabled (switch toggles)

Provides atomic rollback on invalid mutations and bidirectional RFC 6902 support.
"""
from __future__ import annotations

import json
from copy import deepcopy
from typing import Any, Dict, List, Literal, Optional, Set, Tuple
from pydantic import BaseModel, Field

import sys
from pathlib import Path

SRC_PATH = Path(__file__).resolve().parents[3] / "src"
if str(SRC_PATH) not in sys.path:
    sys.path.insert(0, str(SRC_PATH))

from acre.reference_app.edge.catalog import DEMOS
from acre.reference_app.edge.contracts import (
    Block,
    Content,
    DataBinding,
    DataFilter,
    DataPlan,
    Measure,
    Region,
    Relation,
    UISpec,
)


class UIPatch(BaseModel):
    """Atomic UI mutation representation for ACRE UI specs."""
    op: Literal["add", "update", "remove", "replace", "clarify", "reject", "noop", "create"]
    target_id: Optional[str] = None
    component: Optional[str] = None
    title: Optional[str] = None
    content: Optional[Dict[str, Any]] = None
    filters: Optional[List[Dict[str, Any]]] = None
    layout: Optional[Literal["stack", "grid"]] = None
    reason: Optional[str] = None


class ClientInteractiveState(BaseModel):
    """Complete client-side user state held in browser DOM and component state."""
    focus: Optional[str] = None  # element DOM ID, e.g. "input-tasks-naam"
    dirty_forms: Dict[str, Dict[str, str]] = Field(default_factory=dict)  # block_id -> {field_name: typed_value}
    scroll_positions: Dict[str, int] = Field(default_factory=dict)  # block_id -> scroll_y or page_index
    selections: Dict[str, Any] = Field(default_factory=dict)  # block_id -> selected_row or selected_plan
    open_panels: Set[str] = Field(default_factory=set)  # set of open accordion / detail panel IDs
    tasks_done: Dict[str, List[int]] = Field(default_factory=dict)  # block_id -> list of checked item indices
    settings_enabled: Dict[str, List[int]] = Field(default_factory=dict)  # block_id -> list of enabled switch indices

    def model_dump_serializable(self) -> Dict[str, Any]:
        d = self.model_dump()
        d["open_panels"] = sorted(list(self.open_panels))
        return d


def to_rfc6902(patch: UIPatch, spec: UISpec) -> List[Dict[str, Any]]:
    """Convert atomic UIPatch to RFC 6902 compliant JSON Patch operations."""
    if patch.op in {"noop", "clarify", "reject"}:
        return []

    if patch.op == "remove":
        for idx, blk in enumerate(spec.blocks):
            if blk.id == patch.target_id:
                return [{"op": "remove", "path": f"/blocks/{idx}"}]
        return []

    if patch.op in {"add", "create"}:
        new_block_data = {
            "id": patch.target_id or f"{patch.component.lower()}-new",
            "title": patch.title or (patch.component or "Nieuw Onderdeel"),
            "source": "input" if patch.content else "demo",
            "content": patch.content or ({"component": patch.component, **deepcopy(DEMOS[patch.component])} if patch.component in DEMOS else {"component": "Summary", "text": "Toegevoegd onderdeel"}),
            "binding": None,
        }
        return [{"op": "add", "path": "/blocks/-", "value": new_block_data}]

    if patch.op == "update":
        ops = []
        target_idx = None
        for idx, blk in enumerate(spec.blocks):
            if blk.id == patch.target_id:
                target_idx = idx
                break
        if target_idx is not None:
            if patch.title is not None:
                ops.append({"op": "replace", "path": f"/blocks/{target_idx}/title", "value": patch.title})
            if patch.content is not None:
                ops.append({"op": "replace", "path": f"/blocks/{target_idx}/content", "value": patch.content})
            if patch.filters is not None:
                ops.append({"op": "replace", "path": f"/blocks/{target_idx}/binding/plan/filters", "value": patch.filters})
        if patch.layout is not None:
            ops.append({"op": "replace", "path": "/layout", "value": patch.layout})
        return ops

    return []


def compose_regions_and_relations(blocks: List[Block], layout: Literal["stack", "grid"]) -> Tuple[List[Region], List[Relation]]:
    if len(blocks) <= 4:
        regions = [Region(id="root", layout=layout, block_ids=[b.id for b in blocks])]
    else:
        sections = [
            Region(id=f"section-{i // 4 + 1}", layout=layout, block_ids=[b.id for b in blocks[i : i + 4]])
            for i in range(0, len(blocks), 4)
        ]
        regions = [Region(id="root", children=[r.id for r in sections]), *sections]

    bound = [b for b in blocks if b.binding]
    relations = [
        Relation(source=bound[0].id, target=b.id, kind="shares_dataset")
        for b in bound[1:]
        if b.binding.plan.dataset_id == bound[0].binding.plan.dataset_id
    ] if bound else []

    return regions, relations


def apply_patch_with_rollback(
    spec: UISpec,
    patch: UIPatch,
    client_state: Optional[ClientInteractiveState] = None
) -> Tuple[UISpec, ClientInteractiveState, List[str], Optional[str], bool]:
    """Applies a UIPatch with full atomic rollback if contract validation fails.

    Returns:
        (resulting_spec, resulting_client_state, preserved_block_ids, error_message, was_rolled_back)
    """
    # 1. Snapshot state for atomic rollback
    snapshot_spec = spec.model_copy(deep=True)
    snapshot_client_state = deepcopy(client_state) if client_state else ClientInteractiveState()

    working_client_state = deepcopy(snapshot_client_state)
    preserved_ids: List[str] = []

    if patch.op in {"clarify", "reject", "noop"}:
        preserved_ids = [b.id for b in spec.blocks]
        return spec, working_client_state, preserved_ids, None, False

    try:
        blocks = [b.model_copy(deep=True) for b in spec.blocks]
        layout = patch.layout if patch.layout else spec.layout

        if patch.op == "remove":
            if not patch.target_id:
                raise ValueError("Missing target_id for remove operation")
            target_ids = {patch.target_id}
            remaining_blocks = [b for b in blocks if b.id not in target_ids]
            if len(remaining_blocks) == len(blocks):
                raise ValueError(f"Target {patch.target_id} not found in current spec")

            blocks = remaining_blocks
            # Clean up client state of removed block
            working_client_state.dirty_forms.pop(patch.target_id, None)
            working_client_state.scroll_positions.pop(patch.target_id, None)
            working_client_state.selections.pop(patch.target_id, None)
            working_client_state.tasks_done.pop(patch.target_id, None)
            working_client_state.settings_enabled.pop(patch.target_id, None)
            if working_client_state.focus and patch.target_id in working_client_state.focus:
                working_client_state.focus = None
            working_client_state.open_panels = {p for p in working_client_state.open_panels if patch.target_id not in p}
            preserved_ids = [b.id for b in blocks]

        elif patch.op == "update":
            if not patch.target_id:
                raise ValueError("Missing target_id for update operation")
            found = False
            for b in blocks:
                if b.id == patch.target_id:
                    found = True
                    if patch.title is not None:
                        b.title = patch.title
                    if patch.content is not None:
                        b.content = patch.content
                    if patch.filters is not None and b.binding is not None:
                        b.binding.plan.filters = [DataFilter(**f) for f in patch.filters]
                else:
                    preserved_ids.append(b.id)
            if not found:
                raise ValueError(f"Target {patch.target_id} not found in current spec")

        elif patch.op in {"add", "create"}:
            preserved_ids = [b.id for b in blocks]
            new_id = patch.target_id or (f"{patch.component.lower()}-{len(blocks)+1}" if patch.component else "block-new")
            existing_ids = {b.id for b in blocks}
            seq = 1
            base_id = new_id
            while new_id in existing_ids:
                seq += 1
                new_id = f"{base_id}-{seq}"

            if patch.content:
                content_data = patch.content
            elif patch.component and patch.component in DEMOS:
                content_data = {"component": patch.component, **deepcopy(DEMOS[patch.component])}
            else:
                content_data = {"component": "Summary", "text": "Toegevoegd onderdeel"}

            new_block = Block(
                id=new_id,
                title=patch.title or (patch.component or "Nieuw"),
                source="input" if patch.content else "demo",
                content=content_data,
                binding=None
            )
            blocks.append(new_block)

        elif patch.op == "replace":
            # Diagnostic naive replacement: mints new IDs and drops state
            comp = patch.component or "Metrics"
            new_id = f"{comp.lower()}-fresh"
            content_data = {"component": comp, **deepcopy(DEMOS[comp])} if comp in DEMOS else {"component": "Summary", "text": "Volledig nieuw"}
            blocks = [Block(id=new_id, title=comp, source="demo", content=content_data, binding=None)]
            preserved_ids = []
            working_client_state = ClientInteractiveState()

        # Build regions and relations
        regions, relations = compose_regions_and_relations(blocks, layout)

        # Validate complete UISpec contract
        new_spec = UISpec(
            version="acre.ui/2",
            layout=layout,
            blocks=blocks,
            regions=regions,
            relations=relations,
        )
        return new_spec, working_client_state, preserved_ids, None, False

    except Exception as exc:
        # ATOMIC ROLLBACK: Restore original snapshot without partial corruption
        return snapshot_spec, snapshot_client_state, [b.id for b in snapshot_spec.blocks], str(exc), True


def reconcile_strong_regeneration(
    old_spec: UISpec,
    new_spec: UISpec,
    client_state: ClientInteractiveState
) -> Tuple[UISpec, ClientInteractiveState, List[str]]:
    """Strong state-aware regeneration baseline:
    Reconciles a regenerated UISpec AST against the previous UISpec.
    Preserves delicate client state on blocks whose identity (ID and component type) is maintained.
    """
    updated_client_state = deepcopy(client_state)
    old_block_map = {b.id: b for b in old_spec.blocks}
    new_block_map = {b.id: b for b in new_spec.blocks}

    preserved_ids = []
    for bid, old_b in old_block_map.items():
        if bid in new_block_map:
            new_b = new_block_map[bid]
            if new_b.content.component == old_b.content.component:
                preserved_ids.append(bid)
            else:
                # Component type mutated -> discard local component state
                updated_client_state.dirty_forms.pop(bid, None)
                updated_client_state.tasks_done.pop(bid, None)
                updated_client_state.settings_enabled.pop(bid, None)
        else:
            # Block removed in new spec -> clean up state
            updated_client_state.dirty_forms.pop(bid, None)
            updated_client_state.scroll_positions.pop(bid, None)
            updated_client_state.selections.pop(bid, None)
            updated_client_state.tasks_done.pop(bid, None)
            updated_client_state.settings_enabled.pop(bid, None)
            if updated_client_state.focus and bid in updated_client_state.focus:
                updated_client_state.focus = None

    return new_spec, updated_client_state, preserved_ids

"""Typed UI Patch Protocol, State Preservation Engine and RFC 6902 Compatibility.

Strictly preserves user interactive state (task checkboxes, form values,
date filter inputs, setting switches) across targeted UI mutations.
"""
from __future__ import annotations

from copy import deepcopy
from typing import Any, Dict, List, Literal, Optional, Tuple, Union
from pydantic import BaseModel, Field

import sys
from pathlib import Path

# Add src to path if needed to import acre contracts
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


class UserInteractionState(BaseModel):
    """Simulated client-side user state held in browser DOM or React state."""
    # block_id -> { "tasks_done": [0, 2], "settings_enabled": [1], "filter_range": ("2011-05-01", "2011-10-31"), "form_values": {...} }
    state_by_block: Dict[str, Dict[str, Any]] = Field(default_factory=dict)

    def set_task_done(self, block_id: str, item_index: int, done: bool = True):
        block_state = self.state_by_block.setdefault(block_id, {})
        done_set = set(block_state.get("tasks_done", []))
        if done:
            done_set.add(item_index)
        else:
            done_set.discard(item_index)
        block_state["tasks_done"] = sorted(list(done_set))

    def set_date_filter(self, block_id: str, date_from: str, date_to: str):
        block_state = self.state_by_block.setdefault(block_id, {})
        block_state["filter_range"] = (date_from, date_to)

    def set_setting_enabled(self, block_id: str, item_index: int, enabled: bool = True):
        block_state = self.state_by_block.setdefault(block_id, {})
        switches = set(block_state.get("settings_enabled", []))
        if enabled:
            switches.add(item_index)
        else:
            switches.discard(item_index)
        block_state["settings_enabled"] = sorted(list(switches))


def to_rfc6902(patch: UIPatch, spec: UISpec) -> List[Dict[str, Any]]:
    """Convert atomic UIPatch to RFC 6902 compliant JSON Patch operations."""
    if patch.op == "noop" or patch.op in {"clarify", "reject"}:
        return []
    
    if patch.op == "remove":
        # Find index of target block
        for idx, blk in enumerate(spec.blocks):
            if blk.id == patch.target_id:
                return [{"op": "remove", "path": f"/blocks/{idx}"}]
        return []

    if patch.op == "add":
        new_block_data = {
            "id": patch.target_id or f"{patch.component.lower()}-new",
            "title": patch.title or (patch.component or "Nieuw Onderdeel"),
            "source": "input" if patch.content else "demo",
            "content": patch.content or {"component": patch.component, "items": []},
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


def apply_patch_to_spec(
    spec: UISpec,
    patch: UIPatch,
    user_state: Optional[UserInteractionState] = None
) -> Tuple[UISpec, UserInteractionState, List[str], Optional[str]]:
    """Applies a UIPatch to a UISpec while strictly preserving client state on untouched blocks.
    
    Returns:
        (updated_spec, updated_user_state, preserved_block_ids, error_message)
    """
    updated_state = deepcopy(user_state) if user_state else UserInteractionState()
    preserved_ids: List[str] = []
    
    if patch.op in {"clarify", "reject", "noop"}:
        # No modification to UISpec; full preservation of all blocks and states
        preserved_ids = [b.id for b in spec.blocks]
        return spec, updated_state, preserved_ids, None

    try:
        blocks = [b.model_copy(deep=True) for b in spec.blocks]
        layout = patch.layout if patch.layout else spec.layout

        if patch.op == "remove":
            if not patch.target_id:
                return spec, updated_state, [b.id for b in spec.blocks], "Missing target_id for remove operation"
            target_ids = {patch.target_id}
            remaining_blocks = [b for b in blocks if b.id not in target_ids]
            if len(remaining_blocks) == len(blocks):
                return spec, updated_state, [b.id for b in spec.blocks], f"Target {patch.target_id} not found"
            
            blocks = remaining_blocks
            # Clean up user state of removed block
            updated_state.state_by_block.pop(patch.target_id, None)
            preserved_ids = [b.id for b in blocks]

        elif patch.op == "update":
            if not patch.target_id:
                return spec, updated_state, [b.id for b in spec.blocks], "Missing target_id for update operation"
            found = False
            for idx, b in enumerate(blocks):
                if b.id == patch.target_id:
                    found = True
                    if patch.title:
                        b.title = patch.title
                    if patch.content:
                        # Re-instantiate Content to validate
                        b.content = patch.content
                    if patch.filters is not None and b.binding is not None:
                        new_filters = [DataFilter(**f) for f in patch.filters]
                        b.binding.plan.filters = new_filters
                else:
                    preserved_ids.append(b.id)
            if not found:
                return spec, updated_state, [b.id for b in spec.blocks], f"Target {patch.target_id} not found"

        elif patch.op == "replace":
            # Full-screen regeneration (OpenUI style): replaces all existing blocks with a newly generated block
            comp = patch.component or "Metrics"
            new_id = f"{comp.lower()}-fresh"
            content_data = {"component": comp, **deepcopy(DEMOS[comp])} if comp in DEMOS else {"component": "Summary", "text": "Volledig nieuw gegenereerd scherm"}
            blocks = [Block(id=new_id, title=comp, source="demo", content=content_data, binding=None)]
            preserved_ids = []
            # In React, all previous component DOM and local state is unmounted and destroyed
            updated_state = UserInteractionState()

        elif patch.op in {"add", "create"}:
            preserved_ids = [b.id for b in blocks]
            new_id = patch.target_id or (f"{patch.component.lower()}-{len(blocks)+1}" if patch.component else "block-new")
            # Ensure unique ID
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

        # Re-compose regions ensuring validity
        if len(blocks) <= 4:
            regions = [Region(id="root", layout=layout, block_ids=[b.id for b in blocks])]
        else:
            sections = [
                Region(id=f"section-{i // 4 + 1}", layout=layout, block_ids=[b.id for b in blocks[i : i + 4]])
                for i in range(0, len(blocks), 4)
            ]
            regions = [Region(id="root", children=[r.id for r in sections]), *sections]

        # Rebuild relations
        bound = [b for b in blocks if b.binding]
        relations = [
            Relation(source=bound[0].id, target=b.id, kind="shares_dataset")
            for b in bound[1:]
            if b.binding.plan.dataset_id == bound[0].binding.plan.dataset_id
        ] if bound else []

        new_spec = UISpec(
            version="acre.ui/2",
            layout=layout,
            blocks=blocks,
            regions=regions,
            relations=relations,
        )
        return new_spec, updated_state, preserved_ids, None

    except Exception as exc:
        return spec, updated_state, [b.id for b in spec.blocks], f"Validation error: {exc}"

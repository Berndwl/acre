"""Multi-turn Benchmark Dataset Generator for H6 v2.

Generates 200 multi-turn workflow turns grouped into 5 isolated workflow families:
- wf_analytics_metrics_charts
- wf_project_management_tasks
- wf_system_admin_settings
- wf_crm_forms_feedback
- wf_commercial_pricing_tiers

Splits:
- Train: 120 turns (3 families)
- Val: 40 turns (1 family)
- Test: 40 turns (1 family)

No row-level shuffle; strict cross-family template generalization.
"""
from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel

import sys
SRC_PATH = Path(__file__).resolve().parents[3] / "src"
if str(SRC_PATH) not in sys.path:
    sys.path.insert(0, str(SRC_PATH))

from acre.reference_app.edge.catalog import DEMOS
from acre.reference_app.edge.contracts import Block, Region, UISpec
try:
    from .patch_engine import ClientInteractiveState, UIPatch
except ImportError:
    from patch_engine import ClientInteractiveState, UIPatch


class BenchmarkTurn(BaseModel):
    turn_id: str
    workflow_family: str
    session_id: str
    turn_index: int
    prompt: str
    initial_spec: Dict[str, Any]
    initial_client_state: Dict[str, Any]
    expected_op: str
    expected_target_id: Optional[str] = None
    expected_component: Optional[str] = None
    expected_clarification: bool = False
    expected_rejection: bool = False
    is_invalid_injection: bool = False  # for testing rollback integrity
    preserved_state_expectations: List[Dict[str, Any]] = []


def make_block(component: str, block_id: str, title: str) -> Dict[str, Any]:
    if component == "Metrics":
        content = {
            "component": "Metrics",
            "items": [
                {"label": "Totaal", "value": "1.250", "detail": "afgelopen maand"},
                {"label": "Conversie", "value": "14,2%", "detail": "+2.1%"},
            ],
        }
    elif component == "DataTable":
        content = {
            "component": "DataTable",
            "columns": ["Datum", "Sessie", "Status"],
            "rows": [["2026-10-01", "S1", "OK"], ["2026-10-02", "S2", "Pending"]],
        }
    elif component == "BarChart":
        content = {
            "component": "BarChart",
            "items": [
                {"label": "Januari", "value": 120.0},
                {"label": "Februari", "value": 180.0},
                {"label": "Maart", "value": 240.0},
            ],
        }
    elif component == "Tasks":
        content = {
            "component": "Tasks",
            "items": [
                {"label": "Contracten auditen", "done": False},
                {"label": "Edge verificatie uitvoeren", "done": False},
                {"label": "Release candidate testen", "done": False},
            ],
        }
    elif component == "Settings":
        content = {
            "component": "Settings",
            "items": [
                {"label": "Donkere modus", "description": "Schakel donkere weergave in", "enabled": False},
                {"label": "Notificaties", "description": "Ontvang realtime alerts", "enabled": True},
            ],
        }
    elif component == "Form":
        content = {
            "component": "Form",
            "fields": [
                {"name": "naam", "label": "Volledige naam", "kind": "text", "required": True},
                {"name": "email", "label": "E-mailadres", "kind": "email", "required": True},
                {"name": "opmerking", "label": "Opmerking", "kind": "textarea", "required": False},
            ],
            "submit": "Versturen",
        }
    elif component == "Pricing":
        content = {
            "component": "Pricing",
            "plans": [
                {"name": "Starter", "price": "€10", "features": ["1 gebruiker", "Basis API"]},
                {"name": "Pro", "price": "€50", "features": ["Onbeperkt", "SLA"]},
            ],
        }
    else:  # Summary
        content = {
            "component": "Summary",
            "text": "Dit is een overzicht van de geselecteerde ACRE edge status.",
        }

    return {
        "id": block_id,
        "title": title,
        "source": "demo",
        "content": content,
        "binding": None,
    }


def make_spec(blocks: List[Dict[str, Any]], layout: str = "stack") -> Dict[str, Any]:
    b_objs = [Block(**b) for b in blocks]
    regions = [Region(id="root", layout=layout, block_ids=[b.id for b in b_objs])]
    spec = UISpec(version="acre.ui/2", layout=layout, blocks=b_objs, regions=regions, relations=[])
    return spec.model_dump()


def generate_family_turns(family_id: str, num_turns: int = 40) -> List[BenchmarkTurn]:
    """Generate multi-turn workflow sessions with rich delicate client states."""
    turns: List[BenchmarkTurn] = []

    # Map family to components
    family_configs = {
        "wf_analytics_metrics_charts": ("Metrics", "BarChart", "DataTable", "BarChart"),
        "wf_project_management_tasks": ("Tasks", "Summary", "Metrics", "Tasks"),
        "wf_system_admin_settings": ("Settings", "Form", "Summary", "Settings"),
        "wf_crm_forms_feedback": ("Form", "DataTable", "Summary", "Form"),
        "wf_commercial_pricing_tiers": ("Pricing", "Metrics", "BarChart", "Pricing"),
    }

    c1, c2, c3, c_dup = family_configs[family_id]

    session_count = num_turns // 4  # 10 sessions of 4 turns each

    for s_idx in range(session_count):
        session_id = f"{family_id}_s{s_idx:02d}"

        # Turn 1: Initial state with c1 and c2, then ADD c3
        b1_id = f"{c1.lower()}-1"
        b2_id = f"{c2.lower()}-1"
        b1 = make_block(c1, b1_id, f"{c1} Primair")
        b2 = make_block(c2, b2_id, f"{c2} Overzicht")
        spec_t1 = make_spec([b1, b2])

        client_state_t1 = ClientInteractiveState()
        # Attach delicate state
        if c1 == "Form":
            client_state_t1.focus = f"input-{b1_id}-naam"
            client_state_t1.dirty_forms[b1_id] = {"naam": "Jan de Vries"}
        elif c1 == "Tasks":
            client_state_t1.tasks_done[b1_id] = [0]
        elif c1 == "Settings":
            client_state_t1.settings_enabled[b1_id] = [1]
        elif c1 == "DataTable":
            client_state_t1.scroll_positions[b1_id] = 150
        elif c1 == "Pricing":
            client_state_t1.selections[b1_id] = "Pro"
        client_state_t1.open_panels.add(f"panel-{b2_id}-details")

        prompt_t1 = f"Voeg ook een {c3.lower()} toe aan het scherm"
        b3_id = f"{c3.lower()}-1"
        turns.append(BenchmarkTurn(
            turn_id=f"{session_id}_t1",
            workflow_family=family_id,
            session_id=session_id,
            turn_index=1,
            prompt=prompt_t1,
            initial_spec=spec_t1,
            initial_client_state=client_state_t1.model_dump_serializable(),
            expected_op="add",
            expected_target_id=b3_id,
            expected_component=c3,
            expected_clarification=False,
            expected_rejection=False,
            preserved_state_expectations=[
                {"kind": "open_panels", "expected": f"panel-{b2_id}-details"},
                {"kind": "c1_state", "block_id": b1_id}
            ]
        ))

        # Turn 2: Now we add a SECOND instance of c_dup (duplicate components!), e.g. barchart-2
        b3 = make_block(c3, b3_id, f"{c3} Detail")
        spec_t2 = make_spec([b1, b2, b3])
        client_state_t2 = deepcopy(client_state_t1)
        if c3 == "Form":
            client_state_t2.dirty_forms[b3_id] = {"email": "test@bedrijf.nl"}

        prompt_t2 = f"Voeg een tweede {c_dup.lower()} toe"
        b_dup_2_id = f"{c_dup.lower()}-2"
        turns.append(BenchmarkTurn(
            turn_id=f"{session_id}_t2",
            workflow_family=family_id,
            session_id=session_id,
            turn_index=2,
            prompt=prompt_t2,
            initial_spec=spec_t2,
            initial_client_state=client_state_t2.model_dump_serializable(),
            expected_op="add",
            expected_target_id=b_dup_2_id,
            expected_component=c_dup,
            expected_clarification=False,
            expected_rejection=False,
            preserved_state_expectations=[
                {"kind": "open_panels", "expected": f"panel-{b2_id}-details"},
                {"kind": "c1_state", "block_id": b1_id}
            ]
        ))

        # Turn 3: AMBIGUOUS vs DISAMBIGUATED
        # We now have two instances of c_dup!
        # If even session, prompt is AMBIGUOUS -> expects clarify!
        # If odd session, prompt is DISAMBIGUATED with ordinal ("tweede") -> expects update!
        b_dup_2 = make_block(c_dup, b_dup_2_id, f"{c_dup} Tweede")
        spec_t3 = make_spec([b1, b2, b3, b_dup_2])
        client_state_t3 = deepcopy(client_state_t2)

        if s_idx % 2 == 0:
            # Truly ambiguous prompt: "Wijzig de <comp>" without specifying which
            prompt_t3 = f"Wijzig de {c_dup.lower()} titel naar Bijgewerkt"
            turns.append(BenchmarkTurn(
                turn_id=f"{session_id}_t3",
                workflow_family=family_id,
                session_id=session_id,
                turn_index=3,
                prompt=prompt_t3,
                initial_spec=spec_t3,
                initial_client_state=client_state_t3.model_dump_serializable(),
                expected_op="clarify",
                expected_target_id=None,
                expected_component=c_dup,
                expected_clarification=True,
                expected_rejection=False,
                preserved_state_expectations=[
                    {"kind": "c1_state", "block_id": b1_id}
                ]
            ))
        else:
            # Disambiguated prompt: "Wijzig de tweede <comp>"
            prompt_t3 = f"Wijzig de tweede {c_dup.lower()} titel naar “Bijgewerkt Deel 2”"
            turns.append(BenchmarkTurn(
                turn_id=f"{session_id}_t3",
                workflow_family=family_id,
                session_id=session_id,
                turn_index=3,
                prompt=prompt_t3,
                initial_spec=spec_t3,
                initial_client_state=client_state_t3.model_dump_serializable(),
                expected_op="update",
                expected_target_id=b_dup_2_id,
                expected_component=c_dup,
                expected_clarification=False,
                expected_rejection=False,
                preserved_state_expectations=[
                    {"kind": "c1_state", "block_id": b1_id}
                ]
            ))

        # Turn 4: UNSUPPORTED or ROLLBACK INJECTION or REMOVE
        if s_idx % 3 == 0:
            # Unsupported out-of-catalog
            prompt_t4 = "Voeg een 3D interactieve hologram viewer toe"
            turns.append(BenchmarkTurn(
                turn_id=f"{session_id}_t4",
                workflow_family=family_id,
                session_id=session_id,
                turn_index=4,
                prompt=prompt_t4,
                initial_spec=spec_t3,
                initial_client_state=client_state_t3.model_dump_serializable(),
                expected_op="reject",
                expected_target_id=None,
                expected_component=None,
                expected_clarification=False,
                expected_rejection=True,
                preserved_state_expectations=[
                    {"kind": "c1_state", "block_id": b1_id}
                ]
            ))
        elif s_idx % 3 == 1:
            # Rollback injection test
            prompt_t4 = "INJECT_INVALID_SYNTAX_CORRUPT"
            turns.append(BenchmarkTurn(
                turn_id=f"{session_id}_t4",
                workflow_family=family_id,
                session_id=session_id,
                turn_index=4,
                prompt=prompt_t4,
                initial_spec=spec_t3,
                initial_client_state=client_state_t3.model_dump_serializable(),
                expected_op="noop",
                expected_target_id=None,
                expected_component=None,
                expected_clarification=False,
                expected_rejection=False,
                is_invalid_injection=True,
                preserved_state_expectations=[
                    {"kind": "c1_state", "block_id": b1_id}
                ]
            ))
        else:
            # Targeted remove of b_dup_2
            prompt_t4 = f"Verwijder de tweede {c_dup.lower()} uit het scherm"
            turns.append(BenchmarkTurn(
                turn_id=f"{session_id}_t4",
                workflow_family=family_id,
                session_id=session_id,
                turn_index=4,
                prompt=prompt_t4,
                initial_spec=spec_t3,
                initial_client_state=client_state_t3.model_dump_serializable(),
                expected_op="remove",
                expected_target_id=b_dup_2_id,
                expected_component=c_dup,
                expected_clarification=False,
                expected_rejection=False,
                preserved_state_expectations=[
                    {"kind": "c1_state", "block_id": b1_id}
                ]
            ))

    return turns


def get_v2_splits() -> Dict[str, List[BenchmarkTurn]]:
    """Returns 200 benchmark turns split by isolated workflow family:
    - Train (120 turns / 3 families): wf_analytics, wf_projects, wf_admin
    - Val (40 turns / 1 family): wf_crm
    - Test (40 turns / 1 family): wf_pricing
    """
    train_turns = (
        generate_family_turns("wf_analytics_metrics_charts", 40) +
        generate_family_turns("wf_project_management_tasks", 40) +
        generate_family_turns("wf_system_admin_settings", 40)
    )
    val_turns = generate_family_turns("wf_crm_forms_feedback", 40)
    test_turns = generate_family_turns("wf_commercial_pricing_tiers", 40)

    all_turns = train_turns + val_turns + test_turns

    return {
        "train": train_turns,
        "val": val_turns,
        "test": test_turns,
        "all": all_turns,
    }

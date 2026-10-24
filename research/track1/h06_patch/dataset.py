"""Benchmark Dataset Generator for Incremental UI Patches & State Preservation.

Generates 300 rigorously structured episodes across 5 subdomains with
balanced scenario types (create, add, update, disambiguate, ambiguous, remove, unsupported).
Split into Train (60%), Val (20%), and Test (20%).
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Literal
from pydantic import BaseModel

try:
    from .patch_protocol import UIPatch, UserInteractionState
except ImportError:
    from patch_protocol import UIPatch, UserInteractionState
import sys

SRC_PATH = Path(__file__).resolve().parents[3] / "src"
if str(SRC_PATH) not in sys.path:
    sys.path.insert(0, str(SRC_PATH))

from acre.reference_app.edge.contracts import Block, UISpec, Region, DataBinding, DataPlan, Measure, DataFilter


class BenchmarkEpisode(BaseModel):
    episode_id: str
    domain: str
    scenario_type: Literal[
        "create",
        "add",
        "update_single",
        "update_disambiguated",
        "ambiguous_target",
        "remove",
        "unsupported",
    ]
    prompt: str
    initial_spec: Dict[str, Any]
    initial_user_state: Dict[str, Any]
    expected_op: str
    expected_target_id: str | None = None
    expected_component: str | None = None
    expected_clarification: bool = False
    expected_rejection: bool = False
    preserved_state_checks: List[Dict[str, Any]] = []


def make_standard_block(component: str, block_id: str, title: str) -> Dict[str, Any]:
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
                {"label": "Review pipeline loggen", "done": False},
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


def generate_benchmark_episodes() -> List[BenchmarkEpisode]:
    """Deterministically synthesize 300 benchmark episodes with rich variation."""
    domains = [
        ("bike_analytics", "Metrics", "BarChart", "DataTable"),
        ("project_management", "Tasks", "Metrics", "Summary"),
        ("system_settings", "Settings", "Form", "Summary"),
        ("customer_feedback", "Form", "Summary", "DataTable"),
        ("commercial_pricing", "Pricing", "Metrics", "BarChart"),
    ]

    episodes: List[BenchmarkEpisode] = []
    ep_count = 0

    # 1. CREATE Scenarios (50 episodes: 10 per domain)
    for domain_name, comp1, comp2, _ in domains:
        for i in range(10):
            ep_count += 1
            if i % 2 == 0:
                prompt = f"Toon kerncijfers en statistieken voor {domain_name}"
                target_comp = "Metrics"
            else:
                prompt = f"Maak een overzicht met een takenlijst voor {domain_name}"
                target_comp = "Tasks"
            
            episodes.append(BenchmarkEpisode(
                episode_id=f"EP-CREATE-{ep_count:03d}",
                domain=domain_name,
                scenario_type="create",
                prompt=prompt,
                initial_spec=make_spec([]),
                initial_user_state={},
                expected_op="add",
                expected_target_id=target_comp.lower(),
                expected_component=target_comp,
                expected_clarification=False,
                expected_rejection=False,
                preserved_state_checks=[],
            ))

    # 2. ADD Scenarios (50 episodes: 10 per domain)
    for domain_name, comp1, comp2, comp3 in domains:
        for i in range(10):
            ep_count += 1
            b1 = make_standard_block(comp1, comp1.lower(), f"{comp1} {domain_name}")
            init_state = UserInteractionState()
            preserved_checks = []
            if comp1 == "Tasks":
                init_state.set_task_done(comp1.lower(), 0, True)
                preserved_checks.append({"block_id": comp1.lower(), "key": "tasks_done", "expected": [0]})
            elif comp1 == "Settings":
                init_state.set_setting_enabled(comp1.lower(), 1, True)
                preserved_checks.append({"block_id": comp1.lower(), "key": "settings_enabled", "expected": [1]})

            add_comp = comp2 if i % 2 == 0 else comp3
            prompt = f"Voeg ook een {add_comp.lower()} toe aan de huidige interface"
            
            episodes.append(BenchmarkEpisode(
                episode_id=f"EP-ADD-{ep_count:03d}",
                domain=domain_name,
                scenario_type="add",
                prompt=prompt,
                initial_spec=make_spec([b1]),
                initial_user_state=init_state.model_dump(),
                expected_op="add",
                expected_target_id=f"{add_comp.lower()}-2" if add_comp == comp1 else add_comp.lower(),
                expected_component=add_comp,
                expected_clarification=False,
                expected_rejection=False,
                preserved_state_checks=preserved_checks,
            ))

    # 3. UPDATE_SINGLE Scenarios (40 episodes)
    for domain_name, comp1, comp2, _ in domains:
        for i in range(8):
            ep_count += 1
            b1 = make_standard_block(comp1, comp1.lower(), f"Originele {comp1}")
            b2 = make_standard_block(comp2, comp2.lower(), f"Status {comp2}")
            init_state = UserInteractionState()
            preserved_checks = []
            if comp2 == "Tasks":
                init_state.set_task_done(comp2.lower(), 1, True)
                preserved_checks.append({"block_id": comp2.lower(), "key": "tasks_done", "expected": [1]})
            elif comp2 == "Settings":
                init_state.set_setting_enabled(comp2.lower(), 0, True)
                preserved_checks.append({"block_id": comp2.lower(), "key": "settings_enabled", "expected": [0]})

            new_title = f"Bijgewerkt {comp1} Overzicht"
            prompt = f"Wijzig de titel van {comp1.lower()} naar “{new_title}”"

            episodes.append(BenchmarkEpisode(
                episode_id=f"EP-UPD-SINGLE-{ep_count:03d}",
                domain=domain_name,
                scenario_type="update_single",
                prompt=prompt,
                initial_spec=make_spec([b1, b2]),
                initial_user_state=init_state.model_dump(),
                expected_op="update",
                expected_target_id=comp1.lower(),
                expected_component=comp1,
                expected_clarification=False,
                expected_rejection=False,
                preserved_state_checks=preserved_checks,
            ))

    # 4. UPDATE_DISAMBIGUATED Scenarios (40 episodes: Two identical component types, disambiguated by ordinal or title)
    for domain_name, comp1, _, _ in domains:
        target_type = "BarChart" if "BarChart" in [comp1, "BarChart"] else "Tasks"
        for i in range(8):
            ep_count += 1
            b1 = make_standard_block(target_type, f"{target_type.lower()}", f"Eerste {target_type}")
            b2 = make_standard_block(target_type, f"{target_type.lower()}-2", f"Tweede {target_type}")
            b_other = make_standard_block("Summary", "summary", "Notities")

            init_state = UserInteractionState()
            preserved_checks = []
            if target_type == "Tasks":
                init_state.set_task_done(f"{target_type.lower()}", 0, True)
                init_state.set_task_done(f"{target_type.lower()}-2", 2, True)
                preserved_checks.append({"block_id": f"{target_type.lower()}", "key": "tasks_done", "expected": [0]})

            target_second = (i % 2 == 1)
            if target_second:
                prompt = f"Wijzig de tweede grafiek titel naar “Herziene Grafiek 2”" if target_type == "BarChart" else "Wijzig de tweede takenlijst titel naar “Herziene Taken”"
                expected_target = f"{target_type.lower()}-2"
            else:
                prompt = f"Wijzig de eerste grafiek titel naar “Herziene Grafiek 1”" if target_type == "BarChart" else "Wijzig de eerste takenlijst titel naar “Prioriteit Taken”"
                expected_target = f"{target_type.lower()}"

            episodes.append(BenchmarkEpisode(
                episode_id=f"EP-UPD-DISAMBIG-{ep_count:03d}",
                domain=domain_name,
                scenario_type="update_disambiguated",
                prompt=prompt,
                initial_spec=make_spec([b1, b2, b_other]),
                initial_user_state=init_state.model_dump(),
                expected_op="update",
                expected_target_id=expected_target,
                expected_component=target_type,
                expected_clarification=False,
                expected_rejection=False,
                preserved_state_checks=preserved_checks,
            ))

    # 5. AMBIGUOUS_TARGET Scenarios (40 episodes: Two identical components, prompt is ambiguous without ordinal or title)
    for domain_name, comp1, _, _ in domains:
        target_type = "BarChart"
        for i in range(8):
            ep_count += 1
            b1 = make_standard_block(target_type, f"{target_type.lower()}", "Verhuur 2011")
            b2 = make_standard_block(target_type, f"{target_type.lower()}-2", "Verhuur 2012")
            b3 = make_standard_block("Tasks", "tasks", "Review Taken")

            init_state = UserInteractionState()
            init_state.set_task_done("tasks", 0, True)
            preserved_checks = [{"block_id": "tasks", "key": "tasks_done", "expected": [0]}]

            # Ambiguous prompt
            prompt = "Pas de grafiek aan met een nieuw filter" if i % 2 == 0 else "Wijzig de weergave van de grafiek"

            episodes.append(BenchmarkEpisode(
                episode_id=f"EP-AMBIG-{ep_count:03d}",
                domain=domain_name,
                scenario_type="ambiguous_target",
                prompt=prompt,
                initial_spec=make_spec([b1, b2, b3]),
                initial_user_state=init_state.model_dump(),
                expected_op="clarify",
                expected_target_id=None,
                expected_component=target_type,
                expected_clarification=True,
                expected_rejection=False,
                preserved_state_checks=preserved_checks,
            ))

    # 6. REMOVE Scenarios (40 episodes)
    for domain_name, comp1, comp2, _ in domains:
        for i in range(8):
            ep_count += 1
            target_bid = f"{comp1.lower()}-target"
            b1 = make_standard_block(comp1, target_bid, f"{comp1} {domain_name}")
            b2 = make_standard_block("Tasks", "tasks-audit", "Audit Taken")
            b3 = make_standard_block("Settings", "settings-security", "Beveiliging")

            init_state = UserInteractionState()
            init_state.set_task_done("tasks-audit", 0, True)
            init_state.set_setting_enabled("settings-security", 1, True)

            preserved_checks = [
                {"block_id": "tasks-audit", "key": "tasks_done", "expected": [0]},
                {"block_id": "settings-security", "key": "settings_enabled", "expected": [1]},
            ]

            prompt = f"Verwijder het onderdeel {comp1.lower()} uit het scherm"

            episodes.append(BenchmarkEpisode(
                episode_id=f"EP-REM-{ep_count:03d}",
                domain=domain_name,
                scenario_type="remove",
                prompt=prompt,
                initial_spec=make_spec([b1, b2, b3]),
                initial_user_state=init_state.model_dump(),
                expected_op="remove",
                expected_target_id=target_bid,
                expected_component=comp1,
                expected_clarification=False,
                expected_rejection=False,
                preserved_state_checks=preserved_checks,
            ))

    # 7. UNSUPPORTED Scenarios (40 episodes: Out-of-catalog requests)
    unsupported_items = [
        "videospeler voor trainingsvideo's",
        "interactieve 3D rendering van een turbine",
        "audio equalizer stream widget",
        "VR headset camera viewport",
        "cryptocurrency wallet exchange paneel",
    ]
    for domain_name, comp1, comp2, _ in domains:
        for i in range(8):
            ep_count += 1
            b1 = make_standard_block(comp1, f"{comp1.lower()}-main", f"Dashboard {comp1}")
            b2 = make_standard_block("Tasks", "tasks-guard", "Beveiligde taken")
            init_state = UserInteractionState()
            init_state.set_task_done("tasks-guard", 1, True)

            widget = unsupported_items[i % len(unsupported_items)]
            prompt = f"Voeg een {widget} toe aan mijn dashboard"

            episodes.append(BenchmarkEpisode(
                episode_id=f"EP-UNSUP-{ep_count:03d}",
                domain=domain_name,
                scenario_type="unsupported",
                prompt=prompt,
                initial_spec=make_spec([b1, b2]),
                initial_user_state=init_state.model_dump(),
                expected_op="reject",
                expected_target_id=None,
                expected_component=None,
                expected_clarification=False,
                expected_rejection=True,
                preserved_state_checks=[{"block_id": "tasks-guard", "key": "tasks_done", "expected": [1]}],
            ))

    return episodes


def get_dataset_splits() -> Dict[str, List[BenchmarkEpisode]]:
    """Returns exactly 300 benchmark episodes split 180 Train / 60 Val / 60 Test."""
    all_episodes = generate_benchmark_episodes()
    # Group by scenario_type to ensure perfectly stratified splits
    by_type: Dict[str, List[BenchmarkEpisode]] = {}
    for ep in all_episodes:
        by_type.setdefault(ep.scenario_type, []).append(ep)

    train_eps, val_eps, test_eps = [], [], []

    for stype, eps in by_type.items():
        n = len(eps)
        n_train = int(n * 0.60)
        n_val = int(n * 0.20)
        train_eps.extend(eps[:n_train])
        val_eps.extend(eps[n_train : n_train + n_val])
        test_eps.extend(eps[n_train + n_val :])

    return {
        "train": train_eps,
        "val": val_eps,
        "test": test_eps,
        "all": all_episodes,
    }


if __name__ == "__main__":
    splits = get_dataset_splits()
    print(f"Total benchmark episodes: {len(splits['all'])}")
    print(f"Train: {len(splits['train'])}, Val: {len(splits['val'])}, Test: {len(splits['test'])}")

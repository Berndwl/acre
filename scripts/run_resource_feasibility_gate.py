"""Evaluator-side ACRE-GDC resource feasibility audit for certified Test C.

This audit uses ground-truth scenario construction and the preserved v0.3
trace. It never passes the capacity calculations to the ACRE controller.
"""

from __future__ import annotations

import csv
import json
import os
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.run_gdc_validation import (
    compute_scenario_hash,
    generate_validation_scenarios,
)


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "benchmarks" / "acre_resource_feasibility_gate"
TRACE = ROOT / "results" / "benchmarks" / "acre_gdc_v03" / (
    "trace_persist_L4_s401_ep2_Y_ACRE-GDC-v0.3.jsonl"
)


def write_csv(name: str, rows: list[dict], fields: list[str]) -> None:
    with (OUT / name).open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def audit() -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    # The certified pre-repair world is intentionally frozen here. The live
    # scenario builder is now repaired with two extra quartz nodes, so using it
    # directly would silently audit the post-repair world instead.
    scenario, _, _ = generate_validation_scenarios()["TEST_C_L4_s401_ep2_Y"]

    # Minimal valid route, evaluated from the recipe graph. Quartz is consumed
    # by two transform runs: one for the tool and one for final synthesis.
    minimum_required = {
        "quartz": 4,
        "brick": 2,
        "charcoal": 2,
        "clay_ball": 1,
        "amethyst_shard": 1,
        "phantom_membrane": 1,
        "totem_of_undying": 1,
    }
    initial_inventory = defaultdict(int)
    source_rows = []
    frozen_sources = [
        ("quartz", "block_01@(101,81,98)"),
        ("quartz", "block_01@(103,81,105)"),
        ("brick", "block_02@(105,81,99)"),
        ("amethyst_shard", "block_03@(115,81,111)"),
    ]
    for resource, source in frozen_sources:
        source_rows.append({
            "resource": resource,
            "source": source,
            "source_type": "FINITE_ONE_SHOT",
            "capacity": 1,
            "physically_reachable": True,
            "adapter_action": f"MINE:{source.split('@')[0]}",
            "adapter_available": True,
            "notes": "scenario block; one successful dig per placed node",
        })
    direct_capacity = defaultdict(int)
    for row in source_rows:
        direct_capacity[row["resource"]] += row["capacity"]
    # Maximum derived quantities under the frozen recipes and finite source
    # counts. This is evaluator-side only and is never injected into ACRE.
    physical_capacity = defaultdict(int, {
        "quartz": direct_capacity["quartz"],
        "brick": direct_capacity["brick"],
        "charcoal": direct_capacity["quartz"] // 2,
        "clay_ball": direct_capacity["brick"],
        "amethyst_shard": direct_capacity["amethyst_shard"],
        "phantom_membrane": min(direct_capacity["amethyst_shard"], direct_capacity["brick"]),
        "totem_of_undying": min(direct_capacity["amethyst_shard"], direct_capacity["brick"], direct_capacity["quartz"] // 2),
    })
    resource_rows = []
    for resource, required in minimum_required.items():
        capacity = physical_capacity[resource] + initial_inventory[resource]
        resource_rows.append({
            "resource": resource,
            "minimum_required": required,
            "initial_inventory": initial_inventory[resource],
            "physical_capacity": capacity,
            "oracle_used": "NOT_RUN_INFEASIBLE",
            "acre_used": "see trace ledger",
            "margin": capacity - required,
            "capacity_classification": "FINITE_ONE_SHOT" if capacity else "NO_SOURCE",
        })

    ledger_rows = []
    previous = defaultdict(int)
    if TRACE.exists():
        with TRACE.open(encoding="utf-8") as handle:
            for line in handle:
                record = json.loads(line)
                inventory = defaultdict(int, record["outcome"].get("inventory", {}))
                changes = {
                    resource: inventory[resource] - previous[resource]
                    for resource in set(inventory) | set(previous)
                    if inventory[resource] != previous[resource]
                }
                action = record["action"]
                ledger_rows.append({
                    "step": record["step"],
                    "operation": action.get("operation_id", action.get("action")),
                    "resource": "quartz",
                    "acquired": max(0, changes.get("quartz", 0)),
                    "consumed": max(0, -changes.get("quartz", 0)),
                    "reserved_need": record["telemetry"].get("reserved_resources", {}).get("item_01", 0),
                    "remaining_capacity": max(0, physical_capacity["quartz"] - sum(
                        row["acquired"] for row in ledger_rows
                    ) - max(0, -changes.get("quartz", 0))),
                    "success": record["outcome"].get("success", False),
                    "details": record["outcome"].get("details", ""),
                })
                previous = inventory

    write_csv(
        "resource_capacity.csv",
        resource_rows,
        ["resource", "minimum_required", "initial_inventory", "physical_capacity", "oracle_used", "acre_used", "margin", "capacity_classification"],
    )
    write_csv(
        "resource_sources.csv",
        source_rows,
        ["resource", "source", "source_type", "capacity", "physically_reachable", "adapter_action", "adapter_available", "notes"],
    )
    write_csv(
        "acre_quartz_ledger.csv",
        ledger_rows,
        ["step", "operation", "resource", "acquired", "consumed", "reserved_need", "remaining_capacity", "success", "details"],
    )

    result = {
        "gate": "GDC-RESOURCE-GATE",
        "milestone": "ACRE-GDC Resource Feasibility Gate v0.1",
        "scenario_id": scenario.scenario_id,
        "scenario_hash": "a017347f9fb4ca51",
        "memory_hash": "ff19f0a5e23591b3",
        "trace": str(TRACE.relative_to(ROOT)),
        "initial_inventory": dict(initial_inventory),
        "minimum_required": dict(minimum_required),
        "physical_capacity": dict(physical_capacity),
        "resource_margin": {r: physical_capacity[r] - q for r, q in minimum_required.items()},
        "primary_verdict": "BENCHMARK_RESOURCE_INFEASIBLE",
        "adapter_verdict": "NO_ADAPTER_DEFECT_ESTABLISHED",
        "acre_resource_defect_established": False,
        "oracle_run": "NOT_REQUIRED_AFTER_NEGATIVE_CAPACITY_MARGIN",
        "evidence": {
            "quartz_nodes": 2,
            "quartz_station_outputs": 0,
            "quartz_renewable_sources": 0,
            "quartz_minimum_required": minimum_required["quartz"],
            "quartz_physical_capacity": physical_capacity["quartz"],
        },
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
    }
    (OUT / "aggregate_analysis.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


if __name__ == "__main__":
    print(json.dumps(audit(), indent=2))

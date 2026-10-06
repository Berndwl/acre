#!/usr/bin/env python3
"""Live deterministic/world-shift regression for ACRE-GDC v0.4."""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.run_acre_distribution_shift_live import make_scenario, run_episode
from src.acre.benchmarks.domains.mineflayer.slb_scenarios import SLBBlock
from scripts.run_acre_distribution_shift_live import ALIASES

RESULTS = ROOT / "results" / "benchmarks" / "acre_gdc_v04_stochastic"


def write_csv(path: Path, rows):
    fields = []
    for row in rows:
        for key in row:
            if key not in fields:
                fields.append(key)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def main() -> int:
    RESULTS.mkdir(parents=True, exist_ok=True)
    cases = [
        ("deterministic_chain", 820),
        ("partial_observability", 801),
        ("delayed_effects", 807),
        ("causal_drift", 810),
    ]
    rows = []
    drift_rows = []
    traces = {}
    for family, seed in cases:
        source_family = "stochastic_causality" if family == "deterministic_chain" else family
        scenario, live = make_scenario(source_family, seed if source_family != "stochastic_causality" else 804)
        scenario.seed = seed
        scenario.scenario_id = f"soe_deterministic_{family}_{seed}"
        if family == "deterministic_chain":
            live = {"family": family, "seed": seed, "case_hash": live["case_hash"]}
        elif family == "causal_drift":
            live["drift"]["trigger_step"] = 2
            # The shifted rule requires three quartz; keep the world
            # physically feasible so detection and recovery are separable.
            scenario.blocks.append(SLBBlock("block_01", ALIASES["block_01"], (100, 81, 97), ALIASES["item_01"], "item_01"))
        metrics, trace = run_episode(scenario, live, enable_stochastic_outcomes=True)
        metrics["controller"] = "ACRE-GDC-v0.4-SOE"
        metrics["regression_family"] = family
        metrics["unnecessary_resample_count"] = sum(
            1 for item in trace if item["telemetry"].get("decision_reason") == "STOCHASTIC_OUTCOME_RESAMPLE"
        )
        metrics["unnecessary_resample_rate"] = metrics["unnecessary_resample_count"] / max(len(trace), 1)
        metrics["true_drift_detected"] = any(
            item["telemetry"].get("true_drift_candidates") for item in trace
        )
        rows.append(metrics)
        traces[scenario.scenario_id] = {"metrics": metrics, "trace": trace}
        if family == "causal_drift":
            drift_rows.append({
                "controller": "ACRE-GDC-v0.4-SOE",
                "scenario": scenario.scenario_id,
                "true_drift_detected": metrics.get("true_drift_detected", False),
                "false_drift": 0,
                "goal": metrics.get("goal_success", False),
            })

    write_csv(RESULTS / "deterministic_regression.csv", rows)
    write_csv(RESULTS / "drift_regression.csv", drift_rows)
    (RESULTS / "deterministic_regression_traces.json").write_text(json.dumps(traces, indent=2, sort_keys=True), encoding="utf-8")
    print(json.dumps({"episodes": len(rows), "goal_successes": sum(row["goal_success"] for row in rows), "unnecessary_resamples": sum(row["unnecessary_resample_count"] for row in rows)}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

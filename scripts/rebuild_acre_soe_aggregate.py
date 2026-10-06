#!/usr/bin/env python3
"""Rebuild SOE aggregate statistics from the completed live artifacts."""

from __future__ import annotations

import csv
import json
import statistics
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results" / "benchmarks" / "acre_gdc_v04_stochastic"


def read_csv(name):
    with (RESULTS / name).open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def as_bool(value):
    return str(value).lower() == "true"


def main():
    rows = read_csv("episodes.csv")
    paired = [row for row in rows if row.get("gate") == "GATE_4_LIVE_PAIRED_VALIDATION"]
    groups = {}
    for row in paired:
        groups.setdefault((row["controller"], int(row["probability_good_percent"])), []).append(row)

    def summary(group):
        steps = [int(row["steps"]) for row in group]
        resamples = [int(row["bounded_resamples"]) for row in group]
        return {
            "N": len(group),
            "success_proportion": sum(as_bool(row["goal_success"]) for row in group) / max(len(group), 1),
            "successes": sum(as_bool(row["goal_success"]) for row in group),
            "mean_steps": statistics.mean(steps),
            "median_steps": statistics.median(steps),
            "steps": steps,
            "step_variance_population": statistics.pvariance(steps) if len(steps) > 1 else 0.0,
            "resample_count_distribution": dict(Counter(resamples)),
            "false_invalidations": sum(int(row["false_causal_invalidations"]) for row in group),
            "skill_invalidations": sum(int(row["skill_invalidations"]) for row in group),
        }

    deterministic = read_csv("deterministic_regression.csv")
    drift = read_csv("drift_regression.csv")
    aggregate = {
        "run_id": "acre-soe-v0.4-live-final",
        "acre_version": "v0.4",
        "controller_scope": ["ACRE-GDC-v0.3", "ACRE-GDC-v0.4-SOE"],
        "minecraft_versions": sorted({row["minecraft_version"] for row in rows}),
        "protocols": sorted({row["protocol"] for row in rows}),
        "gate0": json.loads((ROOT / "results" / "benchmarks" / "acre_stochastic_mechanic_certification" / "gate0_summary.json").read_text(encoding="utf-8")),
        "gate1": [row for row in rows if row.get("gate") == "GATE_1_FROZEN_FAILURE_REPRODUCTION"],
        "paired_groups": {f"{controller}|{probability}": summary(group) for (controller, probability), group in sorted(groups.items())},
        "deterministic_regression": {
            "N": len(deterministic),
            "successes": sum(as_bool(row["goal_success"]) for row in deterministic),
            "unnecessary_resample_count": sum(int(row["unnecessary_resample_count"]) for row in deterministic),
            "unnecessary_resample_rate": sum(float(row["unnecessary_resample_rate"]) for row in deterministic) / max(len(deterministic), 1),
        },
        "drift_regression": drift,
        "exact_rng_replay": False,
        "claim_scope": "ACRE-GDC v0.4 represents empirically observed alternative outcomes and performs bounded evidence-gathering resampling in the tested live Minecraft conditions; it is not a probabilistic planner.",
        "verdict": "PARTIAL_SUPPORT",
    }
    (RESULTS / "aggregate_analysis.json").write_text(json.dumps(aggregate, indent=2, sort_keys=True), encoding="utf-8")
    print(json.dumps({"groups": len(groups), "paired_rows": len(paired), "verdict": aggregate["verdict"]}, sort_keys=True))


if __name__ == "__main__":
    main()

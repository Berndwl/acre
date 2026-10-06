#!/usr/bin/env python3
"""Small live validation of the SDA-C targeted resampling-policy repair."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.run_acre_soe_live import RESULTS, run_episode, scenario_for

OUT = ROOT / "results" / "benchmarks" / "acre_stochastic_decision_audit_v01"


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    traces = {}
    # Exact RNG replay is not certified; these are independent live replicates.
    for probability in (80, 60):
        for replicate in range(1, 4):
            seed = 97000 + probability * 10 + replicate
            scenario, live = scenario_for(seed, probability, source_count=4)
            scenario.scenario_id = f"sda_targeted_{probability}_{replicate}"
            metrics, trace = run_episode(scenario, live, "ACRE-SDA-C-targeted", True)
            metrics["audit_condition"] = f"{probability}/{100 - probability}"
            metrics["repair"] = "expected-sample-keeps-resampling-until-goal-quantity-or-bound"
            rows.append(metrics)
            traces[scenario.scenario_id] = {"metrics": metrics, "trace": trace}
    (OUT / "targeted_policy_validation.json").write_text(json.dumps({"episodes": rows, "exact_rng_replay": False}, indent=2, sort_keys=True), encoding="utf-8")
    (OUT / "targeted_policy_validation_traces.json").write_text(json.dumps(traces, indent=2, sort_keys=True), encoding="utf-8")
    print(json.dumps({"N": len(rows), "successes": sum(bool(row["goal_success"]) for row in rows), "resamples": sum(row["bounded_resamples"] for row in rows)}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

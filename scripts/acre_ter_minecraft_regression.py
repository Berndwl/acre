"""Small live Mineflayer temporal applicability regression for ACRE-TER."""

from __future__ import annotations

import csv
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
RESULTS = ROOT / "results" / "benchmarks" / "acre_ter_v01"


def load_live():
    path = ROOT / "scripts" / "run_acre_distribution_shift_live.py"
    spec = importlib.util.spec_from_file_location("acre_ter_live_adapter", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def main():
    live = load_live()
    from src.acre.benchmarks.agents.qwen_plan_executor import AdaptiveACREAgent

    agent = AdaptiveACREAgent(
        llm_call_budget=16, token_budget=24000, enable_gdc=True,
        enable_dynamic_repair=True, enable_plan_skeleton=True,
        enable_stochastic_outcomes=True, max_stochastic_resamples=2,
        enable_temporal_relevance=True,
    )
    cases = [
        ("stale_resource_state_proxy", "partial_observability", 801),
        ("stable_capability_proxy", "stochastic_causality", 804),
        ("temporary_change_proxy", "causal_drift", 810),
    ]
    rows, traces = [], []
    for temporal_case, family, seed in cases:
        scenario, live_case = live.make_scenario(family, seed)
        try:
            metrics, trace = live.run_episode(scenario, live_case, enable_stochastic_outcomes=True, persistent_agent=agent)
            rows.append({
                "temporal_case": temporal_case, "family": family, "seed": seed,
                "goal_success": metrics.get("goal_success"), "steps": metrics.get("steps"),
                "prediction_mismatches": metrics.get("prediction_mismatches"),
                "skill_invalidations": metrics.get("skill_invalidations"),
                "temporal_relevance_enabled": True, "status": "COMPLETED",
            })
            traces.append({"temporal_case": temporal_case, "family": family, "seed": seed, "metrics": metrics, "trace": trace})
        except Exception as exc:
            rows.append({"temporal_case": temporal_case, "family": family, "seed": seed, "goal_success": False, "temporal_relevance_enabled": True, "status": "INFRASTRUCTURE_FAILURE", "error": str(exc)})
    RESULTS.mkdir(parents=True, exist_ok=True)
    path = RESULTS / "minecraft_temporal_regression.csv"
    fields = sorted({k for row in rows for k in row})
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    (RESULTS / "minecraft_temporal_regression.jsonl").write_text("\n".join(json.dumps(row, default=str) for row in traces) + "\n", encoding="utf-8")
    summary = {"status": "COMPLETED" if all(row.get("status") == "COMPLETED" for row in rows) else "INFRASTRUCTURE_PARTIAL", "N": len(rows), "successes": sum(bool(row.get("goal_success")) for row in rows), "same_persistent_agent": True, "minecraft_server_authority": True, "scope": "small cross-domain temporal applicability regression"}
    (RESULTS / "minecraft_temporal_regression_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()

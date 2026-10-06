"""Small Mineflayer persistence regression for ACRE-LC v0.1."""

from __future__ import annotations

import csv
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
RESULTS = ROOT / "results" / "benchmarks" / "acre_long_lived_v01"


def load_live():
    path = ROOT / "scripts" / "run_acre_distribution_shift_live.py"
    spec = importlib.util.spec_from_file_location("acre_lc_live_adapter", path)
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
    )
    cases = [("partial_observability", 801), ("stochastic_causality", 804), ("causal_drift", 810)]
    rows, traces = [], []
    for family, seed in cases:
        scenario, live_case = live.make_scenario(family, seed)
        try:
            metrics, trace = live.run_episode(scenario, live_case, enable_stochastic_outcomes=True, persistent_agent=agent)
            rows.append({
                "family": family, "seed": seed, "goal_success": metrics.get("goal_success"),
                "steps": metrics.get("steps"), "prediction_mismatches": metrics.get("prediction_mismatches"),
                "skill_invalidations": metrics.get("skill_invalidations"), "memory_hash_after": metrics.get("memory_hash"),
                "persistent_step_num": agent.step_num, "persisted_skills": len(agent.skill_store),
                "persisted_hypotheses": len(agent.hypotheses), "status": "COMPLETED",
            })
            traces.append({"family": family, "seed": seed, "metrics": metrics, "trace": trace})
        except Exception as exc:
            rows.append({"family": family, "seed": seed, "goal_success": False, "status": "INFRASTRUCTURE_FAILURE", "error": str(exc)})
    path = RESULTS / "minecraft_persistence_regression.csv"
    fields = sorted({k for row in rows for k in row})
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields); writer.writeheader(); writer.writerows(rows)
    (RESULTS / "minecraft_persistence_regression.jsonl").write_text("\n".join(json.dumps(t, default=str) for t in traces) + "\n", encoding="utf-8")
    aggregate_path = RESULTS / "aggregate_analysis.json"
    aggregate = json.loads(aggregate_path.read_text(encoding="utf-8"))
    aggregate["minecraft_persistence_regression"] = {"status": "COMPLETED" if all(r.get("status") == "COMPLETED" for r in rows) else "INFRASTRUCTURE_PARTIAL", "N": len(rows), "successes": sum(bool(r.get("goal_success")) for r in rows), "same_persistent_agent": True, "scope": "small secondary Mineflayer regression; not a long-lived Minecraft claim"}
    aggregate_path.write_text(json.dumps(aggregate, indent=2, default=str), encoding="utf-8")
    print(json.dumps(aggregate["minecraft_persistence_regression"], indent=2))


if __name__ == "__main__":
    main()

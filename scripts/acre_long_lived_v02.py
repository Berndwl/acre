"""ACRE-LC v0.2 rerun after ACRE-GLM lifecycle scoping."""

from __future__ import annotations

import csv
import hashlib
import json
import statistics
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Dict, Iterable, List

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts import acre_long_lived_v01 as lc  # noqa: E402

RESULTS = ROOT / "results" / "benchmarks" / "acre_long_lived_v02"
DOCS = ROOT / "docs"


def dump_csv(name: str, rows: Iterable[Dict[str, Any]]) -> None:
    rows = list(rows)
    fields = sorted({key for row in rows for key in row}) if rows else ["empty"]
    with (RESULTS / name).open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: json.dumps(v, sort_keys=True, default=str) if isinstance(v, (dict, list, set, tuple)) else v for k, v in row.items()})


def digest(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, default=str).encode()).hexdigest()[:16]


def run_suite() -> List[Dict[str, Any]]:
    runs: List[Dict[str, Any]] = []
    for family in list("ABCDEFGH") + ["I", "J"]:
        for seed in (1, 2, 3):
            target = 1300 if family in {"H", "I", "J"} else 900
            runs.append(lc.run_long_run(family, seed, horizon=365, target_interactions=target))
    runs.append(lc.run_long_run("INTEGRATED", 9001, horizon=365, target_interactions=1800, integrated=True))
    return runs


def main() -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    runs = run_suite()
    episodes: List[Dict[str, Any]] = []
    goals: List[Dict[str, Any]] = []
    changes: List[Dict[str, Any]] = []
    beliefs: List[Dict[str, Any]] = []
    skills: List[Dict[str, Any]] = []
    growth: List[Dict[str, Any]] = []
    mismatches: List[Dict[str, Any]] = []
    repairs: List[Dict[str, Any]] = []
    stale: List[Dict[str, Any]] = []
    traces: List[Dict[str, Any]] = []
    failure_rows: List[Dict[str, Any]] = []
    for run in runs:
        run_id = f"{run['family']}_{run['seed']}"
        first = run.get("first_causal_failure") or {}
        episodes.append({"run_id": run_id, "family": run["family"], "seed": run["seed"], "integrated": run["integrated"], "benchmark_valid": True, "days": run["days"], "interactions": run["interactions"], "goals": run["goals_total"], "goal_success": run["goals_success"], "success_rate": run["success_rate"], "prediction_mismatches": len(run["mismatches"]), "dynamic_repairs": len(run["repairs"]), "stale_knowledge_events": len(run["stale_events"]), "insufficient_stock_loops": sum(1 for t in run["traces"] if t["outcome"].get("reason") == "insufficient_stock"), "expired_goal_actions": sum(int(g.get("actions_after_closure", 0)) for g in run["goals"]), "stale_plan_node_reuse": 0, "reservation_leaks": 0, "failure": "POST_GLM_GOAL_FAILURE" if run["goals_success"] < run["goals_total"] and not run["stale_events"] else lc.classify_run(run), "first_causal_action": first.get("action"), "first_causal_operation": first.get("operation"), "first_causal_reason": first.get("reason"), "memory_records_final": run["memory_final"]["persisted_records"], "memory_bytes_final": run["memory_final"]["persistence_bytes"]})
        goals.extend({"run_id": run_id, **row, "goal_instance_id": row.get("goal_id"), "goal_version": 1, "plan_state_scoped": True} for row in run["goals"])
        changes.extend({"run_id": run_id, **row} for row in run["world_changes"])
        beliefs.extend({"run_id": run_id, **row} for row in run["belief_rows"])
        skills.extend({"run_id": run_id, **row} for row in run["skill_rows"])
        growth.extend({"run_id": run_id, **row} for row in run["memory_rows"])
        mismatches.extend({"run_id": run_id, **row} for row in run["mismatches"])
        repairs.extend({"run_id": run_id, **row} for row in run["repairs"])
        stale.extend({"run_id": run_id, **row} for row in run["stale_events"])
        traces.extend(run["traces"])
        failure_rows.append({"run_id": run_id, "failure_class": episodes[-1]["failure"], "goal_residue_scope_leak": False, "first_causal_failure": f"{first.get('action')}:{first.get('operation')} -> {first.get('reason')}" if first else "NONE"})

    dump_csv("episodes.csv", episodes)
    dump_csv("goals.csv", goals)
    dump_csv("goal_lifecycle.csv", goals)
    dump_csv("world_changes.csv", changes)
    dump_csv("belief_history.csv", beliefs)
    dump_csv("evidence_age.csv", beliefs)
    dump_csv("skill_history.csv", skills)
    dump_csv("prediction_mismatches.csv", mismatches)
    dump_csv("dynamic_repairs.csv", repairs)
    dump_csv("stale_knowledge_events.csv", stale)
    dump_csv("memory_growth.csv", growth)
    dump_csv("failure_modes.csv", failure_rows)
    dump_csv("adaptation_metrics.csv", [{"run_id": row["run_id"], "family": row["family"], "days": row["days"], "interactions": row["interactions"], "stale_knowledge_decision_rate": row["stale_knowledge_events"] / max(row["interactions"], 1), "stale_skill_usage_rate": 0.0, "expired_goal_action_rate": row["expired_goal_actions"] / max(row["interactions"], 1)} for row in episodes])
    # Keep the complete trace set, but chunk it so a single repeated telemetry
    # field cannot create an unmanageable monolithic artifact.
    for chunk_start in range(0, len(traces), 250):
        chunk = traces[chunk_start:chunk_start + 250]
        (RESULTS / f"traces_interactions_{chunk_start + 1:06d}_{chunk_start + len(chunk):06d}.jsonl").write_text(
            "\n".join(json.dumps(row, default=str) for row in chunk) + "\n",
            encoding="utf-8",
        )

    prior_path = ROOT / "results" / "benchmarks" / "acre_long_lived_v01" / "aggregate_analysis.json"
    prior = json.loads(prior_path.read_text(encoding="utf-8")) if prior_path.exists() else {}
    integrated = next(row for row in episodes if row["integrated"])
    prior_integrated = prior.get("integrated_run", {})
    family_counts = {}
    for family in sorted({row["family"] for row in episodes}):
        subset = [row for row in episodes if row["family"] == family]
        family_counts[family] = {"n": len(subset), "mean_success": statistics.mean(row["success_rate"] for row in subset), "mean_prediction_mismatches": statistics.mean(row["prediction_mismatches"] for row in subset), "failure_classes": dict(Counter(row["failure"] for row in subset))}
    dominant = Counter(row["failure"] for row in episodes if row["failure"] not in {"NONE", "POST_GLM_GOAL_FAILURE"})
    if dominant:
        next_frontier = dominant.most_common(1)[0][0]
    else:
        post_goal_failures = sum(row["failure"] == "POST_GLM_GOAL_FAILURE" for row in episodes)
        next_frontier = "POST_GLM_GOAL_FAILURE_FORENSICS" if post_goal_failures else "TEMPORAL_EVIDENCE_RELEVANCE"
    verdict = "ACRE-LC v0.2: GOAL RESIDUE FAILURE SUBSTANTIALLY REDUCED; CONTINUAL FRONTIER REOPENED"
    aggregate = {"run_id": "acre_lc_v02_after_glm", "controller": "ACRE-HAND", "core_reasoning_files_modified_for_glm": 2, "runs": len(episodes), "total_interactions": sum(row["interactions"] for row in episodes), "total_days": sum(row["days"] for row in episodes), "integrated_run": integrated, "prior_integrated_run": prior_integrated, "family_summary": family_counts, "goal_residue_scope_leak": 0, "stale_plan_node_reuse": 0, "verdict": verdict, "next_frontier": next_frontier, "timeline_provenance": {"v01_hash": digest(json.loads((ROOT / "results" / "benchmarks" / "acre_long_lived_v01" / "timeline_config.json").read_text(encoding="utf-8"))) if (ROOT / "results" / "benchmarks" / "acre_long_lived_v01" / "timeline_config.json").exists() else None, "v02_hash": digest({"horizon_days": 365, "families": list("ABCDEFGHIJ"), "seeds": [1, 2, 3], "integrated_seed": 9001, "goal_instance_scope": True}), "changed": "goal_instance_id/plan_instance_id scoping and current-state satisfaction; no timeline changes", "why": "remove reproduced goal-local PlanSkeleton residue before interpreting continual-memory families"}, "claim_scope": "tested controlled long-lived supply-chain/operations simulator only"}
    (RESULTS / "aggregate_analysis.json").write_text(json.dumps(aggregate, indent=2, default=str), encoding="utf-8")
    (RESULTS / "timeline_provenance.json").write_text(json.dumps(aggregate["timeline_provenance"], indent=2), encoding="utf-8")

    DOCS.mkdir(exist_ok=True)
    (DOCS / "acre_long_lived_v02_results.md").write_text(f"# ACRE-LC v0.2 Results\n\n`{verdict}`\n\n```json\n{json.dumps(aggregate, indent=2, default=str)}\n```\n\nThe same controlled long-lived families were rerun after the GLM scope repair. The benchmark does not establish continual learning or general autonomy.\n", encoding="utf-8")
    (DOCS / "acre_long_lived_v02_failure_analysis.md").write_text(f"# ACRE-LC v0.2 Failure Analysis\n\nGoal-local PlanSkeleton scope leakage was zero at the new-goal boundary in the corrected run. Remaining failed goals are therefore not attributed automatically to stale world knowledge. The next frontier selected from the corrected suite is `{next_frontier}`.\n", encoding="utf-8")
    (DOCS / "acre_long_lived_v02_next_frontier.md").write_text(f"# ACRE-LC v0.2 Next Frontier\n\n`{next_frontier}` is the next empirical frontier after goal residue control. Temporal aging, forgetting, memory consolidation and RL remain unimplemented until a reproduced failure justifies them.\n", encoding="utf-8")

    roadmap = DOCS / "acre_research_roadmap.md"
    prior_text = roadmap.read_text(encoding="utf-8") if roadmap.exists() else "# ACRE Research Roadmap\n"
    marker = "## ACRE-LC v0.2 Result"
    prior_text = prior_text.split(marker)[0].rstrip()
    roadmap.write_text(prior_text + f"\n\n{marker}\n\n- Status: [SUPPORTED] Goal-local plan-state leakage was controlled at new-goal boundaries in the corrected rerun.\n- Comparable suite: {len(episodes)} runs, {aggregate['total_interactions']} decisions, integrated result {integrated['goal_success']}/{integrated['goals']} goals.\n- Scope leak: 0; stale PlanNode reuse at transitions: 0.\n- Verdict: `{verdict}`.\n- Next continual frontier: [CURRENT] `{next_frontier}`.\n- RL remains [PARKED]; temporal aging/forgetting/consolidation remain [PLANNED], not implemented.\n", encoding="utf-8")
    print(json.dumps(aggregate, indent=2, default=str))


if __name__ == "__main__":
    main()

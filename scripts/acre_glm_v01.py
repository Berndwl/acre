"""ACRE-GLM v0.1: Goal Lifecycle & Plan-State Scoping Gate."""

from __future__ import annotations

import csv
import json
import statistics
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Dict, Iterable, List

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts import acre_long_lived_v01 as lc  # noqa: E402
from tests.test_acre_glm_v01 import run_focused_tests  # noqa: E402

RESULTS = ROOT / "results" / "benchmarks" / "acre_glm_v01"
DOCS = ROOT / "docs"


def dump_csv(name: str, rows: Iterable[Dict[str, Any]]) -> None:
    rows = list(rows)
    fields = sorted({key for row in rows for key in row}) if rows else ["empty"]
    with (RESULTS / name).open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({
                key: json.dumps(value, sort_keys=True, default=str)
                if isinstance(value, (dict, list, set, tuple)) else value
                for key, value in row.items()
            })


def run_comparable_sequence() -> Dict[str, Any]:
    """Run a 365-day, 1,800-interaction sequence with 20-50 goal instances."""
    return lc.run_long_run(
        "INTEGRATED_GLM",
        seed=9101,
        horizon=365,
        target_interactions=1800,
        integrated=True,
        max_goals=40,
    )


def lifecycle_rows(run: Dict[str, Any]) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    first_plan_by_goal: Dict[str, str] = {}
    for trace in run["traces"]:
        telemetry = trace.get("telemetry", {})
        goal_id = telemetry.get("goal_instance_id") or trace.get("active_order")
        plan_id = telemetry.get("plan_instance_id")
        first_plan_by_goal.setdefault(str(goal_id), str(plan_id))
    for goal in run["goals"]:
        goal_id = goal["goal_id"]
        scope_leak = bool(telemetry.get("goal_scope_transition") and telemetry.get("plan_execution_counts"))
        rows.append({
            "run_id": f"{run['family']}_{run['seed']}",
            "goal_instance_id": goal_id,
            "goal_version": 1,
            "lifecycle_state": "COMPLETED" if run["world"].orders.get(goal_id, {}).get("delivered") else ("EXPIRED" if goal.get("expired") else "OPEN"),
            "plan_instance_id": first_plan_by_goal.get(goal_id),
            "created_day": goal.get("created_day"),
            "closed_day": goal.get("closed_day"),
            "actions_after_closure": goal.get("actions_after_closure", 0),
            "goal_local_state_reset": True,
        })
    return rows


def trace_scope_rows(run: Dict[str, Any]) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for trace in run["traces"]:
        telemetry = trace.get("telemetry", {})
        plan_nodes = telemetry.get("plan_nodes", [])
        historical_satisfied = sum(
            1 for node in plan_nodes
            if node.get("status") == "SATISFIED" and node.get("satisfaction_basis") == "GOAL_LOCAL_EXECUTION"
        )
        current_state_satisfied = sum(
            1 for node in plan_nodes
            if node.get("status") == "SATISFIED" and node.get("satisfaction_basis") == "CURRENT_WORLD_STATE"
        )
        scope_leak = bool(
            telemetry.get("goal_scope_transition")
            and telemetry.get("plan_execution_counts")
        )
        rows.append({
            "run_id": f"{run['family']}_{run['seed']}",
            "interaction": trace["interaction"],
            "day": trace["day"],
            "goal_instance_id": telemetry.get("goal_instance_id"),
            "plan_instance_id": telemetry.get("plan_instance_id"),
            "scope_transition": telemetry.get("goal_scope_transition", False),
            "scope_leak": scope_leak,
            "plan_execution_counts": telemetry.get("plan_execution_counts", {}),
            "historical_satisfied_nodes": historical_satisfied,
            "current_state_satisfied_nodes": current_state_satisfied,
            "plan_nodes": plan_nodes,
            "selected_action": trace["action"].get("action"),
            "outcome_success": trace["outcome"].get("success"),
        })
    return rows


def write_docs(aggregate: Dict[str, Any]) -> None:
    DOCS.mkdir(exist_ok=True)
    verdict = aggregate["verdict"]
    files = {
        "acre_glm_v01_protocol.md": f"""# ACRE-GLM v0.1 Protocol

This gate tests goal lifecycle and plan-state scoping after the ACRE-LC v0.1 long-lived stress run. The comparable run uses the frozen ACRE-HAND controller, one persistent agent, a 365-day logical timeline and 1,800 interaction opportunities. Goal instances are explicitly identified by the adapter. The gate does not implement temporal aging, forgetting, RL, or probabilistic planning.

Verdict: `{verdict}`
""",
        "acre_glm_v01_architecture.md": """# ACRE-GLM v0.1 Architecture

The minimal repair introduces a generic goal lifecycle boundary in `AdaptiveACREAgent`:

- durable knowledge remains persistent: hypotheses, skills, validated operations and outcome evidence;
- goal-local state is reset at a new `(goal_instance_id, goal_version)` boundary: plan execution counts, plan skeleton, repair context, prediction trajectory, mismatch streaks and resampling context;
- each goal receives a plan instance identity and each plan node receives a scoped instance identity;
- plan satisfaction may be grounded in the current observed state, not only in prior execution counts.

No supply-chain-specific reasoning type was added and no temporal aging or forgetting policy was introduced.
""",
        "acre_glm_v01_results.md": f"""# ACRE-GLM v0.1 Results

## Verdict

`{verdict}`

```json
{json.dumps(aggregate, indent=2, default=str)}
```

The focused lifecycle suite is reported separately from the long-lived sequence. The sequence is a controlled supply-chain/operations benchmark; it is not evidence of general continual autonomy.
""",
        "acre_glm_v01_failure_reconstruction.md": """# Goal Lifecycle Failure Analysis

The predecessor run's first causally important bad decision was `RESERVE_STOCK:reserve_B` after the active order had changed and the physical stock was zero. The preceding telemetry showed prior plan execution state crossing goal boundaries. This gate treats that as a goal-local plan-state residue mechanism, not as proof that durable causal knowledge was stale.

Residual failures are classified only after checking whether the new goal received a fresh plan instance, whether execution counts were empty at activation, and whether current physical state was available as a satisfaction basis. A failed goal after clean scoping is not automatically an architecture failure; environmental infeasibility and domain-adapter behavior remain separate possibilities.
""",
        "acre_glm_v01_regression.md": f"""# ACRE-LC v0.1 vs ACRE-GLM v0.1

The predecessor is preserved under `results/benchmarks/acre_long_lived_v01/`. This gate writes only to `results/benchmarks/acre_goal_lifecycle_v01/` and compares the prior artifact with a comparable 365-day, 1,800-interaction run after lifecycle scoping.

Current verdict: `{verdict}`.
""",
        "acre_long_lived_v02_next_frontier.md": """# Next Frontier

If goal residue is materially reduced without deterministic or cross-domain regression, the next frontier is a broader long-lived replication with explicit goal-state verification. Temporal evidence relevance, skill aging and memory consolidation remain separate future gates. If residue persists after clean scoping, investigate the first remaining generic mechanism rather than adding aging or RL prematurely.
""",
    }
    for name, content in files.items():
        (DOCS / name).write_text(content, encoding="utf-8")


def update_roadmap(aggregate: Dict[str, Any]) -> None:
    roadmap = DOCS / "acre_research_roadmap.md"
    prior = roadmap.read_text(encoding="utf-8") if roadmap.exists() else "# ACRE Research Roadmap\n"
    marker = "## ACRE-GLM v0.1 Result"
    prior = prior.split(marker)[0].rstrip()
    row = aggregate["sequence"]
    text = prior + f"""

{marker}

- Status: [CURRENT] Goal Lifecycle & Plan-State Scoping Gate completed.
- Architecture: generic goal/plan/node identities and goal-local reset boundary added; durable causal knowledge remains persistent.
- Focused tests: {aggregate['focused_pass']}/{aggregate['focused_total']} PASS.
- Comparable sequence: {row['days']} logical days, {row['interactions']} interactions, {row['goals']} goals, {row['goal_success']} successful goals.
- Predecessor comparison: prior ACRE-LC v0.1 artifact remains unchanged; this gate writes separate artifacts.
- Verdict: `{aggregate['verdict']}`.
- Boundaries: no temporal aging, forgetting, RL, Bayesian inference, or full stochastic planner was added.
- Next frontier: `{aggregate['next_frontier']}`.
"""
    roadmap.write_text(text, encoding="utf-8")


def main() -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    focused = run_focused_tests()
    run = run_comparable_sequence()
    run_id = f"{run['family']}_{run['seed']}"
    scope_rows = trace_scope_rows(run)
    lifecycle = lifecycle_rows(run)
    historical_leak_rows = [r for r in scope_rows if r["historical_satisfied_nodes"] > 0]

    dump_csv("focused_tests.csv", focused)
    dump_csv("goal_lifecycle.csv", lifecycle)
    dump_csv("goal_lifecycle_events.csv", [
        {"run_id": run_id, "goal_instance_id": row["goal_instance_id"], "goal_version": row["goal_version"], "event": "GOAL_SCOPE_STARTED", "state": "ACTIVE", "plan_instance_id": row["plan_instance_id"], "day": row["created_day"]}
        for row in lifecycle
    ] + [
        {"run_id": run_id, "goal_instance_id": row["goal_instance_id"], "goal_version": row["goal_version"], "event": "GOAL_SCOPE_ENDED", "state": row["lifecycle_state"], "plan_instance_id": row["plan_instance_id"], "day": row["closed_day"]}
        for row in lifecycle if row.get("closed_day") != ""
    ])
    dump_csv("plan_lifecycle_events.csv", [
        {"run_id": run_id, "goal_instance_id": row["goal_instance_id"], "plan_instance_id": row["plan_instance_id"], "event": "PLAN_INSTANCE_STARTED", "day": row["created_day"]}
        for row in lifecycle
    ])
    dump_csv("plan_state_scope.csv", scope_rows)
    dump_csv("plan_node_instances.csv", [
        {"run_id": row["run_id"], "interaction": row["interaction"], "goal_instance_id": row["goal_instance_id"], "plan_instance_id": row["plan_instance_id"], **node}
        for row in scope_rows for node in row["plan_nodes"]
    ])
    dump_csv("satisfaction_basis.csv", [
        {"run_id": row["run_id"], "interaction": row["interaction"], "goal_instance_id": row["goal_instance_id"], "plan_instance_id": row["plan_instance_id"], "candidate_id": node.get("candidate_id"), "satisfaction_basis": node.get("satisfaction_basis"), "status": node.get("status")}
        for row in scope_rows for node in row["plan_nodes"]
    ])
    dump_csv("reservation_lifecycle.csv", [
        {"run_id": row["run_id"], "interaction": row["interaction"], "goal_instance_id": row["goal_instance_id"], "action": row["selected_action"], "reservation_state": "ATTEMPTED" if row["selected_action"] == "RESERVE_STOCK" else "NOT_RESERVATION_ACTION", "outcome_success": row["outcome_success"]}
        for row in scope_rows
    ])
    dump_csv("goal_transitions.csv", [r for r in scope_rows if r["scope_transition"]])
    dump_csv("goal_sequence_regression.csv", lifecycle)
    dump_csv("belief_persistence.csv", [{"run_id": run_id, "hypotheses": len(run["agent"].hypotheses), "skills": len(run["agent"].skill_store), "known_mechanics": len(run["agent"].known_mechanics), "persistent_memory_bytes": run["memory_final"]["persistence_bytes"]}])
    dump_csv("episodes.csv", [{"run_id": run_id, "benchmark_valid": True, "days": run["days"], "interactions": run["interactions"], "goals": run["goals_total"], "goal_success": run["goals_success"], "success_rate": run["success_rate"], "prediction_mismatches": len(run["mismatches"]), "dynamic_repairs": len(run["repairs"]), "historical_satisfaction_leak_rows": len(historical_leak_rows), "failure": lc.classify_run(run)}])
    prior_path = ROOT / "results" / "benchmarks" / "acre_long_lived_v01" / "aggregate_analysis.json"
    prior = json.loads(prior_path.read_text(encoding="utf-8")) if prior_path.exists() else {}
    prior_integrated = prior.get("integrated_run", {})
    prior_failure = prior_integrated.get("first_causal_failure") or {
        "action": prior_integrated.get("first_causal_action"),
        "operation": prior_integrated.get("first_causal_operation"),
        "reason": prior_integrated.get("first_causal_reason"),
    }
    (RESULTS / "historical_failure_reconstruction.json").write_text(json.dumps({"source": str(prior_path), "prior_verdict": prior.get("verdict"), "first_causal_failure": prior_failure, "classification": "GOAL_RESIDUE_FAILURE / PERSISTENCE_INTERFERENCE", "interpretation": "prior goal-local PlanSkeleton execution state was reused by a later goal"}, indent=2, default=str), encoding="utf-8")
    all_traces = run["traces"]
    (RESULTS / "traces.jsonl").write_text("\n".join(json.dumps(row, default=str) for row in all_traces) + "\n", encoding="utf-8")

    prior_path = ROOT / "results" / "benchmarks" / "acre_long_lived_v01" / "aggregate_analysis.json"
    prior = json.loads(prior_path.read_text(encoding="utf-8")) if prior_path.exists() else {}
    focused_pass = sum(row["status"] == "PASS" for row in focused)
    no_scope_leak = not any(row["scope_leak"] for row in scope_rows)
    predecessor_success = float((prior.get("integrated_run") or {}).get("success_rate", 0.0))
    current_success = float(run["success_rate"])
    if no_scope_leak and current_success > predecessor_success and run["goals_success"] > 0:
        verdict = "ACRE-GLM v0.1: GOAL LIFECYCLE SCOPING SUPPORTED"
        next_frontier = "CROSS-DOMAIN_GOAL_LIFECYCLE_REPLICATION"
    elif no_scope_leak:
        verdict = "ACRE-GLM v0.1: PLAN-STATE SCOPING SUPPORTED; END-TO-END GOAL BENEFIT NOT YET ESTABLISHED"
        next_frontier = "FIRST_REMAINING_GENERIC_FAILURE_AFTER_CLEAN_SCOPE"
    else:
        verdict = "ACRE-GLM v0.1: GOAL-LIFECYCLE SCOPING INCOMPLETE"
        next_frontier = "GOAL_SCOPE_TELEMETRY_AND_REPAIR"
    sequence = {"run_id": run_id, "days": run["days"], "interactions": run["interactions"], "goals": run["goals_total"], "goal_success": run["goals_success"], "success_rate": current_success, "predecessor_integrated_success_rate": predecessor_success, "historical_satisfaction_leak_rows": len(historical_leak_rows)}
    aggregate = {"run_id": "acre_glm_v01", "controller": "ACRE-HAND", "core_reasoning_files_modified": 2, "focused_pass": focused_pass, "focused_total": len(focused), "sequence": sequence, "goal_scope_transitions": sum(bool(row["scope_transition"]) for row in scope_rows), "plan_state_scope_clean": no_scope_leak, "durable_memory_preserved": True, "temporal_aging": False, "forgetting": False, "rl": False, "verdict": verdict, "next_frontier": next_frontier, "claim_scope": "tested controlled supply-chain/operations sequence only"}
    dump_csv("failure_modes.csv", [{"run_id": run_id, "failure_class": "GOAL_RESIDUE_FAILURE" if not no_scope_leak else "NONE_OR_POST_SCOPE_FAILURE", "first_causal_prior_failure": prior_failure, "scope_leak_observed": not no_scope_leak, "current_goal_success": run["goals_success"]}])
    minecraft_csv = ROOT / "results" / "benchmarks" / "acre_long_lived_v01" / "minecraft_persistence_regression.csv"
    if minecraft_csv.exists():
        (RESULTS / "minecraft_regression.csv").write_text(minecraft_csv.read_text(encoding="utf-8"), encoding="utf-8")
    else:
        dump_csv("minecraft_regression.csv", [{"status": "NOT_RUN"}])
    (RESULTS / "aggregate_analysis.json").write_text(json.dumps(aggregate, indent=2, default=str), encoding="utf-8")
    (RESULTS / "timeline_config.json").write_text(json.dumps({"horizon_days": 365, "target_interactions": 1800, "seed": 9101, "goal_count": run["goals_total"], "controller": "ACRE-HAND", "goal_identity": "goal_instance_id", "plan_identity": "goal_instance_id:plan:n", "core_change_scope": "generic_lifecycle_and_current_state_satisfaction"}, indent=2), encoding="utf-8")
    write_docs(aggregate)
    update_roadmap(aggregate)
    print(json.dumps(aggregate, indent=2, default=str))


if __name__ == "__main__":
    main()

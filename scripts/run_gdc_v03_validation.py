"""Run the isolated ACRE-GDC v0.3 composition/ordering gate."""

from __future__ import annotations

import csv
import copy
import json
import os
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))

RESULTS = Path(os.environ.get("ACRE_GDC_V03_RESULTS_DIR", str(ROOT / "results" / "benchmarks" / "acre_gdc_v03")))
RESULTS.mkdir(parents=True, exist_ok=True)
os.environ["ACRE_GDC_RESULTS_DIR"] = str(RESULTS)
os.environ["ACRE_GDC_VERSION"] = "ACRE-GDC-v0.3-deep-causal-composition"
os.environ["ACRE_GDC_DYNAMIC_REPAIR"] = "1"
BENCHMARK_REVISION = os.environ.get("ACRE_GDC_BENCHMARK_REVISION", "v0.3-corrected-canonical-C-and-D")

from scripts.run_gdc_validation import (  # noqa: E402
    compute_memory_hash,
    compute_scenario_hash,
    generate_validation_scenarios,
    run_gdc_validation_episode,
)


def write_csv(name, rows, fields=None):
    if fields is None:
        fields = list(rows[0].keys()) if rows else ["run_id", "gdc_version"]
    with (RESULTS / name).open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def read_trace(scenario_id, agent):
    path = RESULTS / f"trace_{scenario_id}_{agent}.jsonl"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def episode_fields(rows):
    fields = [
        "run_id", "timestamp_utc", "gdc_version", "episode_id", "scenario_id",
        "benchmark_revision",
        "level", "seed", "agent", "enable_gdc", "scenario_state_hash",
        "memory_state_hash", "steps_taken", "goal_achieved", "final_frontier_distance",
        "goal_relevant_action_rate", "safe_action_hoarding_rate", "surplus_action_rate",
        "known_transitions_executed", "llm_calls_used", "tokens_used", "duration_ms",
        "failure_class", "goal_frontier_version", "repair_actions",
        "stale_path_actions_after_invalidation", "quantity_revision_events",
        "repair_target", "repair_required_quantity", "repair_success",
        "ordering_violation_count", "blocked_candidate_selections", "composition_enabled",
    ]
    write_csv("episodes.csv", rows, fields)


def analyze_trace(rows, run_id, timestamp, version, scenario_id, agent):
    plan_rows = []
    ordering_rows = []
    recomputation_rows = []
    reason_counts = Counter()
    ready_actions = 0
    for row in rows:
        step = row["step"]
        telemetry = row.get("telemetry", {})
        reason = telemetry.get("decision_reason", "UNKNOWN")
        reason_counts[reason] += 1
        if reason in ("PLAN_READY_EXECUTION", "PLAN_PREREQUISITE_ACQUISITION"):
            ready_actions += 1
        for node in telemetry.get("plan_nodes", []):
            plan_rows.append({
                "run_id": run_id, "timestamp_utc": timestamp, "gdc_version": version,
                "scenario_id": scenario_id, "agent": agent, "step_num": step,
                "candidate_id": node.get("candidate_id"), "operation_id": node.get("operation_id"),
                "required_inputs": json.dumps(node.get("required_inputs", {}), sort_keys=True),
                "produces": json.dumps(node.get("produces", {}), sort_keys=True),
                "dependencies": json.dumps(node.get("dependencies", []), sort_keys=True),
                "required_runs": node.get("required_runs", 0), "executed_runs": node.get("executed_runs", 0),
                "status": node.get("status"), "blocked_by": json.dumps(node.get("blocked_by", []), sort_keys=True),
            })
        ordering_rows.append({
            "run_id": run_id, "timestamp_utc": timestamp, "gdc_version": version,
            "scenario_id": scenario_id, "agent": agent, "step_num": step,
            "selected_operation_id": row.get("action", {}).get("operation_id"),
            "ordering_violation_count": telemetry.get("ordering_violation_count", 0),
            "blocked_candidate_selections": telemetry.get("blocked_candidate_selections", 0),
            "decision_reason": reason,
        })
        if telemetry.get("plan_recomputations"):
            recomputation_rows.append({
                "run_id": run_id, "timestamp_utc": timestamp, "gdc_version": version,
                "scenario_id": scenario_id, "agent": agent, "step_num": step,
                "recomputations": json.dumps(telemetry["plan_recomputations"], sort_keys=True),
            })
    return plan_rows, ordering_rows, recomputation_rows, reason_counts, ready_actions


def resource_conflicts(rows, run_id, timestamp, version, scenario_id, agent):
    if not rows:
        return [], []
    final_nodes = rows[-1].get("telemetry", {}).get("plan_nodes", [])
    consumers = defaultdict(list)
    producers = {}
    for node in final_nodes:
        for item, quantity in node.get("produces", {}).items():
            producers[item] = (node.get("operation_id"), quantity)
        for item in node.get("required_inputs", {}):
            consumers[item].append(node.get("operation_id"))
    dependencies = []
    conflicts = []
    for item, consumer_ops in sorted(consumers.items()):
        producer = producers.get(item)
        dependencies.append({
            "run_id": run_id, "timestamp_utc": timestamp, "gdc_version": version,
            "scenario_id": scenario_id, "agent": agent, "resource_item": item,
            "producer_operation": producer[0] if producer else "UNKNOWN",
            "consumer_operations": json.dumps(sorted(set(consumer_ops))),
            "consumer_count": len(set(consumer_ops)),
            "required_quantity": rows[-1].get("telemetry", {}).get("required_resources", {}).get(item, 0),
        })
        if len(set(consumer_ops)) > 1:
            conflicts.append({
                "run_id": run_id, "timestamp_utc": timestamp, "gdc_version": version,
                "scenario_id": scenario_id, "agent": agent, "resource_item": item,
                "producer_operation": producer[0] if producer else "UNKNOWN",
                "consumer_operations": json.dumps(sorted(set(consumer_ops))),
                "conflict_type": "MULTIPLE_DOWNSTREAM_CONSUMERS",
            })
    return dependencies, conflicts


def main():
    run_id = os.environ.get(
        "ACRE_GDC_RUN_ID",
        datetime.now(timezone.utc).strftime("gdc-v03-%Y%m%dT%H%M%SZ"),
    )
    timestamp = datetime.now(timezone.utc).isoformat()
    selected = os.environ.get("ACRE_GDC_TEST_CASE")
    scenarios = generate_validation_scenarios()
    episode_rows = []
    paired_rows = []
    plan_rows = []
    ordering_rows = []
    recomputation_rows = []
    dependency_rows = []
    conflict_rows = []
    decision_rows = []
    hash_rows = []
    memory_rows = []
    ordering_audit = []

    for test_case, (scenario, warm_memory, description) in scenarios.items():
        if selected and selected != test_case:
            continue
        scenario_hash = compute_scenario_hash(scenario)
        memory_agent = run_gdc_validation_episode
        # v0.2b comparator: same scenario/memory/backend, composition disabled.
        baseline = memory_agent(
            scenario, "ACRE-GDC-v0.2b", True, copy.deepcopy(warm_memory),
            run_id, timestamp, enable_plan_skeleton=False,
        )
        baseline["episode_id"] = f"{test_case}_v02b"
        baseline["benchmark_revision"] = BENCHMARK_REVISION
        # v0.3 candidate: same setup, dynamic repair retained, skeleton enabled.
        candidate = memory_agent(
            scenario, "ACRE-GDC-v0.3", True, copy.deepcopy(warm_memory),
            run_id, timestamp, enable_plan_skeleton=True,
        )
        candidate["episode_id"] = f"{test_case}_v03"
        candidate["benchmark_revision"] = BENCHMARK_REVISION
        episode_rows.extend([baseline, candidate])
        paired_rows.append({
            "run_id": run_id, "timestamp_utc": timestamp,
            "gdc_version": "ACRE-GDC-v0.3-deep-causal-composition",
            "benchmark_revision": BENCHMARK_REVISION,
            "test_case": test_case, "scenario_id": scenario.scenario_id,
            "v02b_success": baseline["goal_achieved"], "v03_success": candidate["goal_achieved"],
            "v02b_steps": baseline["steps_taken"], "v03_steps": candidate["steps_taken"],
            "v02b_calls": baseline["llm_calls_used"], "v03_calls": candidate["llm_calls_used"],
            "v02b_tokens": baseline["tokens_used"], "v03_tokens": candidate["tokens_used"],
            "v02b_hoarding_rate": baseline["safe_action_hoarding_rate"],
            "v03_hoarding_rate": candidate["safe_action_hoarding_rate"],
            "v02b_repair_actions": baseline["repair_actions"], "v03_repair_actions": candidate["repair_actions"],
            "v03_plan_ready_actions": sum(
                1 for row in candidate["step_traces"]
                if row["telemetry"].get("decision_reason") in ("PLAN_READY_EXECUTION", "PLAN_PREREQUISITE_ACQUISITION")
            ),
            "v03_ordering_violations": candidate["ordering_violation_count"],
            "v03_blocked_candidate_selections": candidate["blocked_candidate_selections"],
            "scenario_hash": scenario_hash,
            "memory_hash_match": baseline["memory_state_hash"] == candidate["memory_state_hash"],
        })
        hash_rows.append({
            "run_id": run_id, "timestamp_utc": timestamp,
            "gdc_version": "ACRE-GDC-v0.3-deep-causal-composition",
            "benchmark_revision": BENCHMARK_REVISION,
            "scenario_id": scenario.scenario_id, "scenario_hash": scenario_hash,
        })
        memory_rows.extend([
            {"run_id": run_id, "timestamp_utc": timestamp, "gdc_version": "ACRE-GDC-v0.3-deep-causal-composition", "scenario_id": scenario.scenario_id, "agent": "ACRE-GDC-v0.2b", "memory_hash": baseline["memory_state_hash"]},
            {"run_id": run_id, "timestamp_utc": timestamp, "gdc_version": "ACRE-GDC-v0.3-deep-causal-composition", "scenario_id": scenario.scenario_id, "agent": "ACRE-GDC-v0.3", "memory_hash": candidate["memory_state_hash"]},
        ])
        for agent_label, result in (("ACRE-GDC-v0.2b", baseline), ("ACRE-GDC-v0.3", candidate)):
            trace = read_trace(scenario.scenario_id, agent_label)
            p, o, r, reasons, _ = analyze_trace(trace, run_id, timestamp, "ACRE-GDC-v0.3-deep-causal-composition", scenario.scenario_id, agent_label)
            plan_rows.extend(p); ordering_rows.extend(o); recomputation_rows.extend(r)
            decision_rows.extend({
                "run_id": run_id, "timestamp_utc": timestamp, "gdc_version": "ACRE-GDC-v0.3-deep-causal-composition",
                "scenario_id": scenario.scenario_id, "agent": agent_label, "decision_reason": reason, "count": count
            } for reason, count in sorted(reasons.items()))
            deps, conflicts = resource_conflicts(trace, run_id, timestamp, "ACRE-GDC-v0.3-deep-causal-composition", scenario.scenario_id, agent_label)
            dependency_rows.extend(deps); conflict_rows.extend(conflicts)

        if test_case == "TEST_C_L4_s401_ep2_Y":
            v02_trace = read_trace(scenario.scenario_id, "ACRE-GDC-v0.2b")
            v03_trace = read_trace(scenario.scenario_id, "ACRE-GDC-v0.3")
            invalid = next((row for row in v02_trace if row["action"].get("operation_id") == "assemble_01" and not row["outcome"].get("success")), None)
            ordering_audit.append({
                "run_id": run_id, "timestamp_utc": timestamp,
                "gdc_version": "ACRE-GDC-v0.3-deep-causal-composition",
                "scenario_id": scenario.scenario_id, "scenario_hash": scenario_hash,
                "v02b_first_invalid_step": invalid["step"] if invalid else None,
                "v02b_first_invalid_operation": invalid["action"].get("operation_id") if invalid else None,
                "v02b_first_invalid_details": invalid["outcome"].get("details") if invalid else None,
                "v03_goal_achieved": candidate["goal_achieved"],
                "v03_first_plan_ready_step": next((row["step"] for row in v03_trace if row["telemetry"].get("decision_reason") in ("PLAN_READY_EXECUTION", "PLAN_PREREQUISITE_ACQUISITION")), None),
                "v03_first_plan_ready_operation": next((row["action"].get("operation_id") for row in v03_trace if row["telemetry"].get("decision_reason") in ("PLAN_READY_EXECUTION", "PLAN_PREREQUISITE_ACQUISITION")), None),
            })

    episode_fields(episode_rows)
    write_csv("paired_v02_vs_v03.csv", paired_rows)
    write_csv("plan_nodes.csv", plan_rows)
    write_csv("ordering_violations.csv", ordering_rows)
    write_csv("plan_recomputations.csv", recomputation_rows)
    write_csv("resource_dependencies.csv", dependency_rows)
    write_csv("resource_conflicts.csv", conflict_rows)
    write_csv("decision_reasons.csv", decision_rows)
    write_csv("test_c_ordering_audit.csv", ordering_audit)
    write_csv("scenario_hashes.csv", hash_rows)
    write_csv("memory_hashes.csv", memory_rows)
    write_csv("benchmark_revisions.csv", [{
        "run_id": run_id,
        "timestamp_utc": timestamp,
        "benchmark_revision": BENCHMARK_REVISION,
        "scenario_set": "canonical_A_to_F",
    }])
    write_csv("failure_modes.csv", [
        {"run_id": row["run_id"], "timestamp_utc": row["timestamp_utc"], "gdc_version": row["gdc_version"], "benchmark_revision": BENCHMARK_REVISION, "scenario_id": row["scenario_id"], "agent": row["agent"], "goal_achieved": row["goal_achieved"], "failure_class": row["failure_class"]}
        for row in episode_rows
    ])

    aggregate = {
        "run_id": run_id, "timestamp_utc": timestamp,
        "gdc_version": "ACRE-GDC-v0.3-deep-causal-composition",
        "benchmark_revision": BENCHMARK_REVISION,
        "cases": len(paired_rows),
        "v02b_successes": sum(bool(row["v02b_success"]) for row in paired_rows),
        "v03_successes": sum(bool(row["v03_success"]) for row in paired_rows),
        "v02b_actions": sum(int(row["v02b_steps"]) for row in paired_rows),
        "v03_actions": sum(int(row["v03_steps"]) for row in paired_rows),
        "v02b_llm_calls": sum(int(row["v02b_calls"]) for row in paired_rows),
        "v03_llm_calls": sum(int(row["v03_calls"]) for row in paired_rows),
        "v02b_tokens": sum(int(row["v02b_tokens"]) for row in paired_rows),
        "v03_tokens": sum(int(row["v03_tokens"]) for row in paired_rows),
        "v02b_mean_hoarding_rate": round(sum(float(row["v02b_hoarding_rate"]) for row in paired_rows) / max(len(paired_rows), 1), 3),
        "v03_mean_hoarding_rate": round(sum(float(row["v03_hoarding_rate"]) for row in paired_rows) / max(len(paired_rows), 1), 3),
        "ordering_violation_total": sum(int(row["v03_ordering_violations"]) for row in paired_rows),
        "blocked_candidate_selection_total": sum(int(row["v03_blocked_candidate_selections"]) for row in paired_rows),
        "resource_conflict_rows": len(conflict_rows),
        "test_c_ordering_audit": ordering_audit,
        "paired_results": paired_rows,
    }
    (RESULTS / "aggregate_analysis.json").write_text(json.dumps(aggregate, indent=2, sort_keys=True), encoding="utf-8")
    print(json.dumps(aggregate, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()

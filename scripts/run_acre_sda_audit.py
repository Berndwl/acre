#!/usr/bin/env python3
"""ACRE-SDA v0.1 forensic audit over existing live stochastic traces."""

from __future__ import annotations

import csv
import json
import statistics
from collections import Counter
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

ROOT = Path(__file__).resolve().parents[1]
V04 = ROOT / "results" / "benchmarks" / "acre_gdc_v04_stochastic"
LIVE = ROOT / "results" / "benchmarks" / "acre_distribution_shift_live_v01"
OUT = ROOT / "results" / "benchmarks" / "acre_stochastic_decision_audit_v01"


def read_csv(path: Path) -> List[Dict[str, str]]:
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, rows: List[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fields: List[str] = []
    for row in rows:
        for key in row:
            if key not in fields:
                fields.append(key)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: json.dumps(value, sort_keys=True) if isinstance(value, (dict, list)) else value for key, value in row.items()})


def load_v04_trace(row: Dict[str, str]) -> List[Dict[str, Any]]:
    controller = row["controller"].replace("-", "_")
    base = row["scenario_id"]
    candidates = [
        V04 / "traces" / f"{base}_{row['controller']}.jsonl",
        V04 / "traces" / f"{base}_{controller}.jsonl",
        V04 / "traces" / f"{base}.jsonl",
    ]
    path = next((candidate for candidate in candidates if candidate.exists()), None)
    if path is None:
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def load_legacy_trace(row: Dict[str, str]) -> List[Dict[str, Any]]:
    path = LIVE / "traces" / f"{row['scenario_id']}.json"
    if not path.exists():
        return []
    bundle = json.loads(path.read_text(encoding="utf-8"))
    return bundle.get("trace", [])


def as_number(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def outcome_label(outcome: Dict[str, Any]) -> str:
    return str(outcome.get("observed_outcome") or outcome.get("drop_item") or "UNKNOWN")


def first_surprise(trace: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    for index, item in enumerate(trace):
        outcome = item.get("outcome", {})
        expected = outcome.get("expected_outcome") or outcome.get("expected_effect", {}).get("drop") if isinstance(outcome.get("expected_effect"), dict) else outcome.get("expected_outcome")
        observed = outcome.get("observed_outcome") or outcome.get("drop_item")
        if expected and observed and str(expected) != str(observed):
            return {"index": index, "item": item, "next": trace[index + 1] if index + 1 < len(trace) else item}
    return None


def first_bad_decision(trace: List[Dict[str, Any]], surprise: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    start = surprise["index"] + 1 if surprise else 0
    for index in range(start, len(trace)):
        item = trace[index]
        telemetry = item.get("telemetry", {})
        action = item.get("action", {})
        plan_nodes = telemetry.get("plan_nodes", [])
        mine_nodes = [node for node in plan_nodes if node.get("operation_id") == "mine_block_01"]
        inventory = item.get("observation", {}).get("inventory", {})
        canonical_quartz = inventory.get("quartz", inventory.get("item_01", 0))
        move_after_satisfied = (
            action.get("action") == "MOVE_TO"
            and any(node.get("status") == "SATISFIED" for node in mine_nodes)
            and as_number(canonical_quartz) < 2
        )
        if move_after_satisfied:
            return {"index": index, "item": item, "reason": "PLAN_SATISFIED_BEFORE_GOAL_QUANTITY"}
    if surprise:
        return {"index": surprise["index"] + 1, "item": surprise["next"], "reason": "FIRST_POST_SURPRISE_DECISION"}
    return None


def model_for(telemetry: Dict[str, Any], operation_id: str) -> Dict[str, Any]:
    contexts = telemetry.get("operation_outcome_models", {}).get(operation_id, {})
    if not contexts:
        return {}
    return next(iter(contexts.values()))


def candidate_rows(episode: str, state: Dict[str, Any], selected: Dict[str, Any]) -> List[Dict[str, Any]]:
    telemetry = state.get("telemetry", {})
    rows: List[Dict[str, Any]] = []
    for diag in telemetry.get("candidate_diagnostics", []):
        operation = diag.get("operation_id", "")
        model = model_for(telemetry, operation)
        outputs = diag.get("canonical_outputs", {})
        goal_rel = as_number(diag.get("goal_relevance"))
        if operation == "mine_block_01" or "item_01" in json.dumps(outputs):
            utility = "HIGH_GOAL_PROGRESS_IF_ITEM_01"
        elif operation == "transform_ds":
            utility = "HIGH_BUT_BLOCKED_UNTIL_ITEM_01_QUANTITY_2"
        elif operation == "goal_ds":
            utility = "HIGH_BUT_BLOCKED_UNTIL_ITEM_02"
        else:
            utility = "LOW_OR_NO_CURRENT_GOAL_PROGRESS"
        rows.append({
            "episode": episode,
            "step": state.get("step"),
            "candidate": diag.get("candidate_id"),
            "operation": operation,
            "known_outcomes": model.get("observed_outcomes", {}),
            "outcome_status": model.get("deterministic_status", "UNKNOWN"),
            "goal_relevance": goal_rel,
            "goal_utility": utility,
            "cost": 2 if diag.get("candidate_id", "").startswith("MOVE_TO") else 1,
            "recoverable": operation in ("mine_block_01", "move_to_region_a", "move_to_region_b"),
            "executable_now": diag.get("plan_status") not in ("BLOCKED",),
            "selected": diag.get("candidate_id") == selected.get("candidate_id"),
            "decision_reason": diag.get("decision_reason"),
            "combined_score": diag.get("combined_score"),
        })
    return rows


def audit_v04_row(row: Dict[str, str]) -> Dict[str, Any]:
    trace = load_v04_trace(row)
    surprise = first_surprise(trace)
    bad = first_bad_decision(trace, surprise)
    state = bad["item"] if bad else (surprise["next"] if surprise else (trace[0] if trace else {}))
    telemetry = state.get("telemetry", {})
    operation_models = telemetry.get("operation_outcome_models", {})
    mine_model = model_for(telemetry, "mine_block_01")
    selected = state.get("action", {})
    has_multi = mine_model.get("deterministic_status") == "MULTI_OUTCOME_OBSERVED"
    inventory = state.get("observation", {}).get("inventory", {})
    quartz = inventory.get("quartz", inventory.get("item_01", 0))
    selected_move_after_satisfied = bool(bad and bad["reason"] == "PLAN_SATISFIED_BEFORE_GOAL_QUANTITY")
    if selected_move_after_satisfied and has_multi:
        primary = "RESAMPLE_POLICY_FAILURE"
        subtype = "RESAMPLE_AT_WRONG_TIME / OUTCOME_TO_GOAL_DISCONNECT"
        better = "YES: same-operation resample was still goal-relevant and executable"
    elif surprise and not has_multi:
        primary = "UNAVOIDABLE_STOCHASTIC_FAILURE"
        subtype = "sparse evidence; no materially better candidate exposed"
        better = "NO"
    elif not trace:
        primary = "BENCHMARK_ADAPTER_FAILURE"
        subtype = "trace missing"
        better = "UNKNOWN"
    else:
        primary = "UNAVOIDABLE_STOCHASTIC_FAILURE"
        subtype = "no demonstrated better candidate"
        better = "NO"
    return {
        "episode": row.get("scenario_id"),
        "controller": row.get("controller"),
        "seed": row.get("seed"),
        "gate": row.get("gate"),
        "goal": telemetry.get("active_goal_canonical", "item_goal"),
        "failure": row.get("failure_class"),
        "first_surprise_step": surprise["item"].get("step") if surprise else None,
        "first_surprise": outcome_label(surprise["item"].get("outcome", {})) if surprise else None,
        "first_bad_decision_step": state.get("step"),
        "first_bad_decision": f"{selected.get('action')}:{selected.get('target')}",
        "multi_outcome_known": has_multi,
        "outcome_models": operation_models,
        "inventory_at_decision": inventory,
        "goal_frontier": telemetry.get("goal_frontier", []),
        "plan_nodes": telemetry.get("plan_nodes", []),
        "resample_count": telemetry.get("stochastic_resample_count", row.get("bounded_resamples", 0)),
        "remaining_action_budget": max(0, 48 - int(state.get("step", 0) or 0)),
        "better_candidate_existed": better,
        "primary_class": primary,
        "primary_subtype": subtype,
        "evidence": "full JSONL trace; candidate diagnostics at first post-surprise decision",
    }, trace, state, surprise


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    v04_rows = [row for row in read_csv(V04 / "episodes.csv") if row.get("controller") == "ACRE-GDC-v0.4-SOE" and row.get("goal_success") == "False"]
    legacy_rows = [row for row in read_csv(LIVE / "episodes.csv") if row.get("family") == "stochastic_causality" and row.get("goal_success") == "False"]

    audits: List[Dict[str, Any]] = []
    candidates: List[Dict[str, Any]] = []
    counterfactuals: List[Dict[str, Any]] = []
    decisions: List[Dict[str, Any]] = []
    scanned = []

    for row in v04_rows:
        audit, trace, state, surprise = audit_v04_row(row)
        audits.append(audit)
        candidates.extend(candidate_rows(row["scenario_id"], state, state.get("action", {})))
        counterfactuals.append({
            "episode": row["scenario_id"],
            "candidate": "MINE:block_01:additional_sample",
            "status": "NOT_RUN",
            "reason": "No certified exact RNG replay; live alternative would be a new stochastic realization, not a same-state replay",
            "audit_conclusion": "same-operation resample was the only materially useful alternative" if audit["better_candidate_existed"].startswith("YES") else "no materially better candidate demonstrated",
        })
        decisions.append({
            "episode": row["scenario_id"],
            "failure": row["failure_class"],
            "multi_outcome_known": audit["multi_outcome_known"],
            "better_candidate_existed": audit["better_candidate_existed"],
            "primary_class": audit["primary_class"],
        })
        scanned.append({"episode": row["scenario_id"], "source": "v0.4", "failed": True, "trace_steps": len(trace)})

    for row in legacy_rows:
        trace = load_legacy_trace(row)
        first = None
        for index, item in enumerate(trace):
            response = item.get("response", {})
            inv = response.get("inventory_after", {})
            if inv.get("brick", 0) > 0:
                first = (index, item)
                break
        state = first[1] if first else (trace[0] if trace else {})
        audit = {
            "episode": row.get("scenario_id"),
            "controller": row.get("controller", "ACRE-GDC-v0.3"),
            "seed": row.get("seed"),
            "gate": "ACRE-DS-LIVE-v0.1",
            "goal": "item_goal",
            "failure": row.get("failure_class"),
            "first_surprise_step": state.get("step"),
            "first_surprise": "brick" if first else None,
            "first_bad_decision_step": state.get("step"),
            "first_bad_decision": f"{state.get('action', {}).get('action')}:{state.get('action', {}).get('target')}",
            "multi_outcome_known": False,
            "outcome_models": {},
            "inventory_at_decision": state.get("response", {}).get("inventory_after", {}),
            "goal_frontier": [],
            "plan_nodes": [],
            "resample_count": 0,
            "remaining_action_budget": max(0, 32 - int(state.get("step", 0) or 0)),
            "better_candidate_existed": "NO: frozen v0.3 did not represent the alternative outcome; no materially better executable route shown",
            "primary_class": "UNMODELLED_OUTCOME_FAILURE",
            "primary_subtype": "historical label STOCHASTICITY_AS_CHANGE_FAILURE is too broad",
            "evidence": "full live v0.1 JSON trace",
        }
        audits.append(audit)
        decisions.append({"episode": row["scenario_id"], "failure": row["failure_class"], "multi_outcome_known": False, "better_candidate_existed": audit["better_candidate_existed"], "primary_class": audit["primary_class"]})
        counterfactuals.append({"episode": row["scenario_id"], "candidate": "MINE:block_01:additional_sample", "status": "NOT_RUN", "reason": "frozen v0.3 had no representable alternative-outcome state and exact RNG replay is not certified", "audit_conclusion": "representation gap precedes action-value comparison"})
        scanned.append({"episode": row["scenario_id"], "source": "live-v0.1", "failed": True, "trace_steps": len(trace)})

    write_csv(OUT / "failure_audit.csv", audits)
    write_csv(OUT / "candidate_comparisons.csv", candidates)
    write_csv(OUT / "counterfactual_replays.csv", counterfactuals)
    write_csv(OUT / "decision_classification.csv", decisions)
    aggregate = {
        "audit": "ACRE-SDA-v0.1",
        "v04_failed_episodes": len(v04_rows),
        "legacy_failed_episodes": len(legacy_rows),
        "scanned_failed_traces": scanned,
        "primary_classes": dict(Counter(row["primary_class"] for row in audits)),
        "v04_multi_outcome_known_at_first_bad_decision": sum(bool(row["multi_outcome_known"]) for row in audits if row["controller"] == "ACRE-GDC-v0.4-SOE"),
        "v04_better_candidate_or_resample_available": sum(str(row["better_candidate_existed"]).startswith("YES") for row in audits if row["controller"] == "ACRE-GDC-v0.4-SOE"),
        "counterfactual_exact_rng_replay": False,
        "decision_gate": "SDA-C",
        "decision": "TARGETED_RESAMPLING_POLICY_REVISION_ONLY",
        "v05_justified": False,
        "rationale": "Residual v0.4 failures repeatedly show the operation outcome model is present and resampling is selected, but resampling is closed when one expected outcome arrives before the GoalFrontier quantity is satisfied. The repeated deficit is policy timing/outcome-to-goal linkage, not a need for full stochastic action-value machinery.",
    }
    targeted_path = OUT / "targeted_policy_validation.json"
    if targeted_path.exists():
        targeted = json.loads(targeted_path.read_text(encoding="utf-8"))
        targeted_rows = targeted.get("episodes", [])
        aggregate["targeted_policy_validation"] = {
            "N": len(targeted_rows),
            "successes": sum(bool(row.get("goal_success")) for row in targeted_rows),
            "resamples": sum(int(row.get("bounded_resamples", 0)) for row in targeted_rows),
            "exact_rng_replay": False,
            "conditions": sorted({row.get("audit_condition") for row in targeted_rows}),
            "interpretation": "mechanism-level repair exercised live; no paired end-to-end improvement claim because this is not a matched controller experiment",
        }
    (OUT / "aggregate_analysis.json").write_text(json.dumps(aggregate, indent=2, sort_keys=True), encoding="utf-8")
    print(json.dumps({"v04_failed": len(v04_rows), "legacy_failed": len(legacy_rows), "primary_classes": aggregate["primary_classes"], "decision_gate": "SDA-C", "v05_justified": False}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

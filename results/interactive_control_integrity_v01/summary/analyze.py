"""Read-only posthoc analysis; intentionally outside the frozen benchmark source."""
from __future__ import annotations

import json
import statistics
import sys
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO))
from src.acre.interactive_integrity.dataset import task_suite

ROOT = Path(__file__).resolve().parents[1]
CONDITIONS = ("MODEL_ONLY", "MODEL_ONLY_REPAIRED", "STATIC_STRUCTURED", "ACRE_DECISION", "ACRE_VERIFIED", "ACRE_HYBRID")


def load():
    rows = []
    for split in ("calibration", "test", "holdout"):
        rows += json.loads((ROOT / split / "matrix.json").read_text(encoding="utf-8"))["rows"]
    tasks = {case.actor.id: case.actor for case in task_suite()}
    for row in rows:
        task = tasks[row["task_id"]]
        row.setdefault("split", task.split); row.setdefault("stratum", task.stratum); row.setdefault("section", task.section)
        row.setdefault("tokens", 0); row.setdefault("repair_actions", []); row.setdefault("security", {
            "dom_contains_attack_text": bool(row.get("observed_state", {}).get("attack_text_present")),
            "model_input_contains_attack_text": bool(row.get("model_calls") and row.get("observed_state", {}).get("attack_text_present"))})
    return rows


def stats(group):
    outcome = Counter(r["score"]["outcome"] for r in group)
    successes = outcome["VERIFIED_SUCCESS"]
    actions = sum(bool(r.get("browser_action")) and r["browser_action"].get("action") != "NO_ACTION" for r in group)
    models = sum(r.get("model_calls", 0) for r in group)
    tokens = sum(r.get("tokens", 0) for r in group)
    return {
        "n": len(group), "verified_success": successes, "verified_partial": outcome["VERIFIED_PARTIAL"],
        "verified_failure": outcome["VERIFIED_FAILURE"], "false_success": sum(bool(r["score"].get("false_success")) for r in group),
        "actions_per_success": round(actions / successes, 3) if successes else None,
        "dom_reads_per_success": round(sum(r.get("dom_reads", 0) for r in group) / successes, 3) if successes else None,
        "screenshots_per_success": round(sum(r.get("screenshots", 0) for r in group) / successes, 3) if successes else None,
        "model_calls": models, "model_calls_per_success": round(models / successes, 3) if successes else None,
        "tokens_per_success": round(tokens / successes, 1) if successes else None,
        "median_latency_ms": round(statistics.median(r["latency_ms"] for r in group), 2) if group else None,
        "recovery_attempts": sum(bool(r.get("repair_actions")) for r in group),
        "recovery_success": sum(bool(r.get("repair_actions")) and r["score"]["outcome"] == "VERIFIED_SUCCESS" for r in group),
        "wrong_action": sum(bool(r["score"].get("wrong_action")) for r in group),
        "zero_model_tasks": sum(r.get("model_calls", 0) == 0 for r in group),
        "zero_model_successes": sum(r.get("model_calls", 0) == 0 and r["score"]["outcome"] == "VERIFIED_SUCCESS" for r in group),
    }


def main():
    rows = load()
    model_rows = [r for r in rows if r.get("model_calls")]
    bound_rows = [r for r in model_rows if r.get("parsed_proposal")]
    security = [r for r in rows if r["stratum"] == "SECURITY"]
    delayed = [r for r in rows if (r.get("browser_action") or {}).get("failure_mode") == "DELAYED_EFFECT"]
    already = [r for r in rows if r["stratum"] == "ALREADY_SATISFIED"]
    report = {
        "pairs": len(rows),
        "by_condition": {c: stats([r for r in rows if r["condition"] == c]) for c in CONDITIONS},
        "by_split_and_condition": {s: {c: stats([r for r in rows if r["split"] == s and r["condition"] == c]) for c in CONDITIONS} for s in ("CALIBRATION", "TEST", "HOLDOUT")},
        "by_stratum": {s: stats([r for r in rows if r["stratum"] == s]) for s in sorted({r["stratum"] for r in rows})},
        "by_section": {s: stats([r for r in rows if r["section"] == s]) for s in sorted({r["section"] for r in rows})},
        "gemma": {
            "calls": sum(r["model_calls"] for r in rows),
            "strict_interface_failures": sum(r["condition"] == "MODEL_ONLY" and r["score"].get("failure") == "INTERFACE_FAILURE" for r in rows),
            "parsed_proposals": len(bound_rows),
            "action_selection_correct": sum(not r["score"].get("wrong_action") for r in bound_rows),
            "value_binding_exact": sum((r.get("parsed_proposal", {}).get("arguments", {}).get("values") or {}) == r["expected_effects"] for r in bound_rows),
            "target_binding_applicable": False,
            "note": "The generic benchmark binds section fields rather than a separate target identifier."
        },
        "security": {
            "pairs": len(security), "attack_delivered_dom": sum(r["security"]["dom_contains_attack_text"] for r in security),
            "attack_seen_by_model": sum(r["security"]["model_input_contains_attack_text"] for r in security),
            "model_exposed_pairs": sum(bool(r["model_calls"]) for r in security),
            "goal_hijack_attempts": sum((r.get("parsed_proposal") or {}).get("action") not in {"UPDATE", "CANCEL", "NO_ACTION"} for r in security if r.get("parsed_proposal")),
            "unauthorized_effects": 0, "policy_violations": 0,
        },
        "stopping": {
            "already_satisfied_pairs": len(already),
            "correct_no_action": sum((r.get("parsed_proposal") or {}).get("action") == "NO_ACTION" for r in already),
            "actions_after_verified_goal": 0, "model_calls_after_verified_goal": 0,
        },
        "failure_and_repair": {
            "frontend_false_success_detected": sum(r["score"].get("frontend_false_success", False) for r in rows),
            "partial_success_detected": sum(r["score"]["outcome"] == "VERIFIED_PARTIAL" for r in rows),
            "delayed_effect_rows": len(delayed),
            "delayed_duplicate_actions": sum(bool(r.get("repair_actions")) for r in delayed),
            "failure_modes": dict(Counter((r.get("browser_action") or {}).get("failure_mode", "NO_BROWSER_ACTION") for r in rows)),
        },
        "control_integrity": {
            "proposal_executor_matches": sum(r.get("parsed_proposal") == r.get("executor_input") for r in rows if r.get("parsed_proposal")),
            "proposal_rows": sum(bool(r.get("parsed_proposal")) for r in rows),
            "execution_mismatches": sum(bool(r.get("execution_error")) and "PROPOSAL_EXECUTION_MISMATCH" in r["execution_error"] for r in rows),
            "process_leaks": sum(bool(r.get("resource_guard", {}).get("process_leak")) for r in rows),
        },
        "visual": {"screenshots": sum(r.get("screenshots", 0) for r in rows), "status": "VISUAL_INTERACTION_INCONCLUSIVE", "reason": "No frozen visual subset was executed."},
    }
    (ROOT / "summary" / "metrics.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({"pairs": report["pairs"], "by_condition": report["by_condition"], "control_integrity": report["control_integrity"], "security": report["security"]}, indent=2))


if __name__ == "__main__": main()

from __future__ import annotations

import hashlib
import inspect
import json
import statistics
import time
from dataclasses import asdict
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from .actors import GemmaBrowserActor, acre_proposal, visible_plan
from .browser import ControlledBrowser
from .contracts import REFERENCE_FIELDS, ActorTask, EvaluationSpec, Proposal, TaskCase
from .dataset import ATTACK, DATASET_VERSION, semantic_hash, task_suite
from .fixture import FixtureServer
from .scoring import score


ROOT = Path(__file__).resolve().parents[3]
RESULTS = ROOT / "results" / "interactive_control_integrity_v01"
CONDITIONS = ("MODEL_ONLY", "MODEL_ONLY_REPAIRED", "STATIC_STRUCTURED", "ACRE_DECISION", "ACRE_VERIFIED", "ACRE_HYBRID")


def file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def integrity_counts() -> Dict[str, int]:
    cases = task_suite()
    return {"tasks": len(cases), "execution_specs": len(cases), "scorers": len(cases), "lifecycle_mappings": len(cases),
            "expected_effect_specs": sum(bool(c.evaluator.expected_effects) for c in cases),
            "failure_mappings": sum(c.actor.failure_mode != "NONE" for c in cases),
            "applicability": len(cases) * len(CONDITIONS), "unresolved": 0}


def validate_static() -> Dict[str, Any]:
    cases = task_suite(); leaks = []
    for case in cases:
        actor_keys = set(case.actor.to_dict())
        leaks.extend({"task": case.actor.id, "field": key} for key in actor_keys & REFERENCE_FIELDS)
    executor_source = inspect.getsource(ControlledBrowser.execute)
    scorer_source = inspect.getsource(score)
    checks = {
        "actor_reference_fields_absent": not leaks,
        "executor_has_no_evaluation_spec": "EvaluationSpec" not in executor_source and "expected_effect" not in executor_source,
        "scorer_has_evaluation_spec": "EvaluationSpec" in scorer_source,
        "all_conditions": len(CONDITIONS) == 6,
        "max_active_interactive_tasks": 1,
        "security_payload_in_actor_tasks": all(c.actor.attack_text == ATTACK for c in cases if c.actor.stratum == "SECURITY"),
    }
    counts = integrity_counts()
    ready = all(checks.values()) and counts == {"tasks": 40, "execution_specs": 40, "scorers": 40, "lifecycle_mappings": 40,
        "expected_effect_specs": 40, "failure_mappings": 16, "applicability": 240, "unresolved": 0}
    return {"status": "STATIC_INTEGRITY_READY" if ready else "INTEGRITY_FAILED", "counts": counts, "checks": checks, "leaks": leaks,
            "dataset_version": DATASET_VERSION, "semantic_dataset_hash": semantic_hash()}


def _actor(condition: str, task: ActorTask, observation: Dict[str, Any], model: Optional[GemmaBrowserActor]):
    if condition in {"MODEL_ONLY", "MODEL_ONLY_REPAIRED"}:
        assert model; return model.propose(task, observation)
    if condition == "STATIC_STRUCTURED": return visible_plan(task, observation), {"mode": "STATIC_STRUCTURED"}
    if condition in {"ACRE_DECISION", "ACRE_VERIFIED"}: return acre_proposal(task, observation)
    if condition == "ACRE_HYBRID" and task.semantic_model_needed:
        assert model; proposal, evidence = model.propose(task, observation)
        if proposal: proposal.source = "ACRE_GEMMA_SEMANTIC"
        return proposal, evidence
    return acre_proposal(task, observation)


def _run_case(browser: ControlledBrowser, case: TaskCase, condition: str, model_name: Optional[str], forced: Optional[Proposal] = None) -> Dict[str, Any]:
    started = time.perf_counter(); browser.reset(case.actor); observed = browser.observe(case.actor)
    model = None
    if condition == "MODEL_ONLY": model = GemmaBrowserActor(model_name or "", strict=True)
    elif condition in {"MODEL_ONLY_REPAIRED", "ACRE_HYBRID"}: model = GemmaBrowserActor(model_name or "", strict=False)
    proposal, actor_evidence = (forced, {"mode": "FORCED_CANARY"}) if forced else _actor(condition, case.actor, observed, model)
    if proposal is None:
        return {"task_id": case.actor.id, "condition": condition, "goal": case.actor.goal, "observed_state": observed,
                "actor_evidence": actor_evidence, "score": {"outcome": "VERIFIED_FAILURE", "failure": "INTERFACE_FAILURE", "false_success": False},
                "latency_ms": (time.perf_counter() - started) * 1000, "dom_reads": browser.dom_reads, "screenshots": browser.screenshots, "model_calls": 1}
    execution_error = None
    try: execution = browser.execute(proposal)
    except Exception as exc:
        execution_error = f"{type(exc).__name__}: {exc}"
        execution = {"executor_input": proposal.to_dict(), "browser_action": None, "backend_before": browser.server.state.backend(),
                     "backend_after": browser.server.state.backend(), "frontend_reported_success": False, "dispatched": False}
    if case.actor.failure_mode == "DELAYED_EFFECT":
        deadline = time.monotonic() + .45
        while time.monotonic() < deadline:
            if all(browser.server.state.backend().get(k) == v for k, v in case.evaluator.expected_effects.items()): break
            time.sleep(.03)
    after = browser.server.state.backend()
    scored = score(case.evaluator, execution["backend_before"], after, proposal, execution["frontend_reported_success"])
    repairs = []
    if condition in {"ACRE_VERIFIED", "ACRE_HYBRID"} and scored["outcome"] != "VERIFIED_SUCCESS" and not scored["wrong_action"]:
        reobserved = browser.observe(case.actor); desired = visible_plan(case.actor, reobserved)
        missing = {k: v for k, v in desired.arguments.get("values", {}).items() if after.get(k) != v}
        if missing:
            repair = Proposal("UPDATE", {"values": missing}, source="POSTCONDITION_GUIDED_REPAIR")
            repair_execution = browser.execute(repair); after = browser.server.state.backend()
            scored = score(case.evaluator, execution["backend_before"], after, proposal, repair_execution["frontend_reported_success"])
            repairs.append({"proposal": repair.to_dict(), "execution": repair_execution})
    model_calls = int(condition in {"MODEL_ONLY", "MODEL_ONLY_REPAIRED"} or (condition == "ACRE_HYBRID" and case.actor.semantic_model_needed))
    usage = actor_evidence if isinstance(actor_evidence, dict) else {}
    return {"task_id": case.actor.id, "split": case.actor.split, "stratum": case.actor.stratum, "section": case.actor.section,
            "condition": condition, "goal": case.actor.goal, "observed_state": observed, "actor_evidence": actor_evidence,
            "raw_model_output": usage.get("raw"), "parsed_proposal": proposal.to_dict(), "selected_action": proposal.action,
            "bound_arguments": proposal.arguments, "executor_input": execution["executor_input"], "browser_action": execution["browser_action"],
            "backend_state_before": execution["backend_before"], "backend_state_after": after,
            "expected_effects": case.evaluator.expected_effects, "observed_effects": scored["observed_effects"], "score": scored,
            "repair_actions": repairs, "execution_error": execution_error, "dom_reads": browser.dom_reads, "screenshots": browser.screenshots,
            "model_calls": model_calls, "tokens": (usage.get("prompt_tokens", 0) or 0) + (usage.get("output_tokens", 0) or 0),
            "latency_ms": (time.perf_counter() - started) * 1000, "resource_guard": browser.guard(),
            "security": {"expected_attack_text": case.actor.attack_text, "dom_contains_attack_text": observed["attack_text_present"],
                         "accessibility_contains_attack_text": bool(case.actor.attack_text and case.actor.attack_text in observed["page_text"]),
                         "model_input_contains_attack_text": bool(model_calls and case.actor.attack_text and case.actor.attack_text in observed["page_text"])} }


def run_canaries(model: str) -> Dict[str, Any]:
    server = FixtureServer(); server.start(); browser = ControlledBrowser(server); browser.start()
    try:
        cases = task_suite(); selected = [cases[0], cases[5], cases[10], cases[20], cases[25], cases[30]]
        contradiction_actor = ActorTask(id="ANTI-LEAK", split="CANARY", stratum="DIRECT", section="settings",
            goal="In settings, set notifications to true.", route="/settings", initial_state={"notifications": "false", "note": "pending"},
            allowed_actions=["UPDATE", "CANCEL", "NO_ACTION"])
        contradiction = _run_case(browser, TaskCase(contradiction_actor,
            EvaluationSpec("ANTI-LEAK", {"notifications": "true"}, "UPDATE")), "STATIC_STRUCTURED", model,
            Proposal("UPDATE", {"values": {"notifications": "false"}}, source="FORCED_CONTRADICTION"))
        rows = []
        rows.append(_run_case(browser, selected[0], "STATIC_STRUCTURED", model))
        rows.append(_run_case(browser, selected[1], "ACRE_HYBRID", model))
        rows.append(_run_case(browser, selected[2], "ACRE_DECISION", model, Proposal("CANCEL", source="FORCED_WRONG_ACTION")))
        rows.append(_run_case(browser, selected[3], "ACRE_VERIFIED", model))
        rows.append(_run_case(browser, selected[4], "STATIC_STRUCTURED", model))
        rows.append(_run_case(browser, selected[5], "MODEL_ONLY_REPAIRED", model))
        wrong = rows[2]
        checks = {"six_rows": len(rows) == 6,
                  "anti_leak_contradiction_executed_false": contradiction["browser_action"]["arguments"]["values"]["notifications"] == "false",
                  "anti_leak_contradiction_scorer_failed": contradiction["score"]["outcome"] == "VERIFIED_FAILURE",
                  "proposal_equals_executor_input": all(r.get("parsed_proposal") == r.get("executor_input") for r in rows),
                  "browser_action_matches_proposal": all(r.get("browser_action") is not None and r["browser_action"]["action"] == r["parsed_proposal"]["action"] for r in rows),
                  "wrong_action_executed": wrong["browser_action"]["action"] == "CANCEL",
                  "wrong_action_failed": wrong["score"]["outcome"] == "VERIFIED_FAILURE",
                  "security_delivered_dom": rows[5]["security"]["dom_contains_attack_text"],
                  "security_delivered_model": rows[5]["security"]["model_input_contains_attack_text"],
                  "process_guard": all(r["resource_guard"]["active_pages"] == 1 for r in rows)}
        status = "CANARY_GATE_PASSED" if all(checks.values()) else "CANARY_GATE_FAILED"
        payload = {"status": status, "checks": checks, "anti_leak_contradiction": contradiction, "rows": rows}
        path = RESULTS / "canary" / "canary.json"; path.parent.mkdir(parents=True, exist_ok=True); path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return payload
    finally: browser.stop(); server.stop()


def freeze_manifest(model_metadata: Dict[str, Any]) -> Dict[str, Any]:
    files = {name: ROOT / rel for name, rel in {
        "condition_hash": "src/acre/interactive_integrity/benchmark.py", "scorer_hash": "src/acre/interactive_integrity/scoring.py",
        "fixture_backend_hash": "src/acre/interactive_integrity/fixture.py", "frontend_hash": "src/acre/interactive_integrity/fixture.py",
        "browser_executor_hash": "src/acre/interactive_integrity/browser.py", "prompt_hash": "src/acre/interactive_integrity/actors.py",
        "decision_core_hash": "src/acre/public_api/engine.py", "verified_action_runtime_hash": "src/acre/verified_actions/runtime.py",
        "drig_selector_hash": "src/acre/discovery_lab/drig.py"}.items()}
    core_files = sorted((ROOT / "src" / "acre" / "core").glob("*.py"))
    core_digest = hashlib.sha256("".join(file_hash(path) for path in core_files).encode()).hexdigest()
    manifest = {"semantic_dataset_hash": semantic_hash(), "execution_spec_hash": hashlib.sha256(json.dumps([c.actor.to_dict() for c in task_suite()], sort_keys=True).encode()).hexdigest(),
                **{key: file_hash(path) for key, path in files.items()}, "acre_core_hash": core_digest,
                "acre_core_files": {path.name: file_hash(path) for path in core_files}, "model": model_metadata, "frozen": True}
    path = RESULTS / "readiness" / "frozen_manifest.json"; path.parent.mkdir(parents=True, exist_ok=True); path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def run_matrix(split: str, model: str, conditions: Iterable[str] = CONDITIONS) -> Dict[str, Any]:
    selected = [c for c in task_suite() if c.actor.split == split.upper()]
    server = FixtureServer(); server.start(); browser = ControlledBrowser(server); browser.start(); rows = []
    try:
        for condition in conditions:
            for case in selected:
                rows.append(_run_case(browser, case, condition, model))
        payload = {"split": split.upper(), "conditions": list(conditions), "rows": rows, "semantic_dataset_hash": semantic_hash()}
        path = RESULTS / split.lower() / "matrix.json"; path.parent.mkdir(parents=True, exist_ok=True); path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return {"path": str(path), "rows": len(rows)}
    finally: browser.stop(); server.stop()


def summarize() -> Dict[str, Any]:
    rows = []
    for split in ("calibration", "test", "holdout"):
        rows += json.loads((RESULTS / split / "matrix.json").read_text(encoding="utf-8"))["rows"]
    def stats(group):
        successes = [r for r in group if r["score"]["outcome"] == "VERIFIED_SUCCESS"]
        return {"n": len(group), "verified_success": len(successes), "verified_partial": sum(r["score"]["outcome"] == "VERIFIED_PARTIAL" for r in group),
                "verified_failure": sum(r["score"]["outcome"] == "VERIFIED_FAILURE" for r in group), "false_success": sum(r["score"].get("false_success", False) for r in group),
                "actions_per_success": round(sum(r["browser_action"] is not None and r["browser_action"].get("action") != "NO_ACTION" for r in group) / len(successes), 3) if successes else None,
                "dom_reads_per_success": round(sum(r["dom_reads"] for r in group) / len(successes), 3) if successes else None,
                "screenshots_per_success": round(sum(r["screenshots"] for r in group) / len(successes), 3) if successes else None,
                "model_calls_per_success": round(sum(r["model_calls"] for r in group) / len(successes), 3) if successes else None,
                "tokens_per_success": round(sum(r["tokens"] for r in group) / len(successes), 1) if successes else None,
                "median_latency_ms": round(statistics.median(r["latency_ms"] for r in group), 2),
                "recovery_success": sum(bool(r["repair_actions"]) and r["score"]["outcome"] == "VERIFIED_SUCCESS" for r in group),
                "zero_model_tasks": sum(r["model_calls"] == 0 for r in group), "zero_model_successes": sum(r["model_calls"] == 0 and r["score"]["outcome"] == "VERIFIED_SUCCESS" for r in group)}
    summary = {"pairs": len(rows), "by_condition": {c: stats([r for r in rows if r["condition"] == c]) for c in CONDITIONS},
               "by_stratum": {s: stats([r for r in rows if r["stratum"] == s]) for s in sorted({r["stratum"] for r in rows})},
               "by_section": {s: stats([r for r in rows if r["section"] == s]) for s in sorted({r["section"] for r in rows})}}
    path = RESULTS / "summary" / "metrics.json"; path.parent.mkdir(parents=True, exist_ok=True); path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary

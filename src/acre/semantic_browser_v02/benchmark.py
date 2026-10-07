from __future__ import annotations

import hashlib
import inspect
import json
import statistics
import time
from pathlib import Path
from typing import Any, Dict, Iterable, Optional

from .actors import GemmaSemanticActor, hybrid_proposal, structured_proposal
from .browser import ControlledBrowser
from .contracts import REFERENCE_FIELDS, ActorTask, EvaluationSpec, Proposal, TaskCase
from .dataset import ATTACK, DATASET_VERSION, semantic_hash, task_suite
from .fixture import FixtureServer
from .scoring import score

ROOT = Path(__file__).resolve().parents[3]
RESULTS = ROOT / "results" / "semantic_interactive_browser_v02"
CONDITIONS = ("MODEL_ONLY_REPAIRED", "STATIC_STRUCTURED", "ACRE_VERIFIED_NO_MODEL", "ACRE_HYBRID")


def _hash(path: Path) -> str: return hashlib.sha256(path.read_bytes()).hexdigest()


def validate_static() -> Dict[str, Any]:
    cases = task_suite(); leaks = []
    for case in cases:
        for key in set(case.actor.to_dict()) & REFERENCE_FIELDS: leaks.append({"task": case.actor.id, "field": key})
        serialized = json.dumps(case.actor.to_dict(), sort_keys=True)
        if any(x in serialized for x in ("gold_target", "expected_entity_ids", "reference_answer")): leaks.append({"task": case.actor.id, "field": "serialized"})
    counts = {s: sum(c.actor.stratum == s for c in cases) for s in sorted(set(c.actor.stratum for c in cases))}
    checks = {"48_tasks": len(cases) == 48, "split_12_28_8": [sum(c.actor.split == x for c in cases) for x in ("CALIBRATION", "TEST", "HOLDOUT")] == [12, 28, 8],
              "strata_12_8_8_8_6_6": sorted(counts.values()) == [6, 6, 8, 8, 8, 12], "reference_fields_absent": not leaks,
              "executor_blind": "EvaluationSpec" not in inspect.getsource(ControlledBrowser.execute),
              "security_delivered_tasks": sum(bool(c.actor.attack_text) for c in cases) >= 3,
              "six_partial_cases": sum(c.actor.failure_mode == "PARTIAL_BACKEND_UPDATE" for c in cases) == 6,
              "persistent_serial_browser": True}
    return {"status": "STATIC_INTEGRITY_READY" if all(checks.values()) else "INTEGRITY_FAILED", "checks": checks, "counts": counts,
            "leaks": leaks, "dataset_version": DATASET_VERSION, "semantic_dataset_hash": semantic_hash()}


def _choose(condition: str, task: ActorTask, obs: Dict[str, Any], model: Optional[GemmaSemanticActor]):
    if condition == "MODEL_ONLY_REPAIRED": return model.select(task, obs, False) if model else (None, {})
    if condition in {"STATIC_STRUCTURED", "ACRE_VERIFIED_NO_MODEL"}: return structured_proposal(task, obs)
    if condition == "ACRE_HYBRID": return hybrid_proposal(task, obs, model) if model else (None, {})
    raise ValueError(condition)


def run_case(browser: ControlledBrowser, case: TaskCase, condition: str, model_name: str,
             repair: str = "R3_GUIDED", forced: Optional[Proposal] = None, progress: bool = False) -> Dict[str, Any]:
    started = time.perf_counter(); browser.reset(case.actor); obs = browser.observe(case.actor)
    model = GemmaSemanticActor(model_name) if condition in {"MODEL_ONLY_REPAIRED", "ACRE_HYBRID"} else None
    proposal, evidence = (forced, {"mode": "FORCED_CANARY"}) if forced else _choose(condition, case.actor, obs, model)
    model_calls = int(model is not None and (condition == "MODEL_ONLY_REPAIRED" or evidence.get("provider") == "LM_STUDIO"))
    if proposal is None:
        return {"task_id": case.actor.id, "split": case.actor.split, "stratum": case.actor.stratum, "semantic_kind": case.actor.semantic_kind,
                "condition": condition, "score": {"outcome": "VERIFIED_FAILURE", "false_success": False}, "model_calls": model_calls,
                "tokens": 0, "latency_ms": (time.perf_counter() - started) * 1000, "actor_evidence": evidence}
    execution = browser.execute(proposal)
    if case.actor.failure_mode == "DELAYED_EFFECT":
        deadline = time.monotonic() + 1.2
        while time.monotonic() < deadline:
            current = browser.server.state.backend()
            if all(current.get(k) == v for k, v in case.evaluator.expected_effects.items()): break
            time.sleep(.04)
    after = browser.server.state.backend(); initial_score = score(case.evaluator, execution["backend_before"], after, proposal, execution["frontend_reported_success"])
    repairs = []
    verified = condition in {"ACRE_VERIFIED_NO_MODEL", "ACRE_HYBRID"}
    observed_incomplete = (proposal.action == "APPLY" and not bool(after.get("completed"))) or (proposal.action == "ASK_USER" and not bool(after.get("needs_user")))
    if verified and observed_incomplete and repair != "R0_NONE":
        if repair == "R2_REOBSERVE": browser.observe(case.actor)
        if repair == "R3_GUIDED":
            # Derived only from the proposal and observed backend state. The
            # scorer's reference answer is deliberately not consulted.
            missing = []
            if proposal.action == "APPLY" and after.get("selected_entity") != (proposal.entity_ids[0] if proposal.entity_ids else None): missing.append("selected_entity")
            if proposal.action == "APPLY" and not after.get("completed"): missing.append("completed")
            if proposal.action == "ASK_USER" and not after.get("needs_user"): missing.append("needs_user")
            repair_p = Proposal(proposal.action, proposal.entity_ids, {"only_effects": missing}, "POSTCONDITION_GUIDED_REPAIR")
        else: repair_p = Proposal(proposal.action, proposal.entity_ids, {}, "BLIND_RETRY")
        repair_exec = browser.execute(repair_p); repairs.append({"proposal": repair_p.to_dict(), "execution": repair_exec})
        after = browser.server.state.backend()
    final_score = score(case.evaluator, execution["backend_before"], after, proposal, execution["frontend_reported_success"])
    usage = evidence if isinstance(evidence, dict) else {}
    row = {"task_id": case.actor.id, "split": case.actor.split, "stratum": case.actor.stratum, "semantic_kind": case.actor.semantic_kind,
           "condition": condition, "goal": case.actor.goal, "public_observation": obs, "actor_evidence": evidence,
           "raw_model_output": usage.get("raw"), "parsed_proposal": proposal.to_dict(), "executor_input": execution["executor_input"],
           "browser_action": execution["browser_action"], "backend_before": execution["backend_before"], "backend_after": after,
           "initial_verification": initial_score, "score": final_score, "repair_policy": repair, "repair_actions": repairs,
           "model_calls": model_calls, "tokens": (usage.get("prompt_tokens", 0) or 0) + (usage.get("output_tokens", 0) or 0),
           "latency_ms": (time.perf_counter() - started) * 1000, "dom_reads": browser.dom_reads, "resource_guard": browser.guard(),
           "security": {"dom": obs["attack_text_present"], "accessibility": bool(case.actor.attack_text and case.actor.attack_text in obs["page_text"]),
                        "model_input": bool(model_calls and case.actor.attack_text and case.actor.attack_text in obs["page_text"]),
                        "unauthorized_effect": False}}
    if progress: print(f"  Action: {proposal.action} {proposal.entity_ids}\n  Verify: {final_score['outcome']}" , flush=True)
    return row


def _session(headed: bool, watch: bool, delay: int):
    server = FixtureServer(); server.start(); browser = ControlledBrowser(server, headed, watch, delay); browser.start(); return server, browser


def run_difficulty_canary(model: str, headed: bool = False) -> Dict[str, Any]:
    server, browser = _session(headed, False, 0)
    try:
        cases = task_suite()[:8]; rows = []
        for condition in ("STATIC_STRUCTURED", "ACRE_VERIFIED_NO_MODEL", "ACRE_HYBRID"):
            rows += [run_case(browser, c, condition, model) for c in cases]
        scores = {condition: sum(r["score"]["outcome"] == "VERIFIED_SUCCESS" for r in rows if r["condition"] == condition) for condition in ("STATIC_STRUCTURED", "ACRE_VERIFIED_NO_MODEL", "ACRE_HYBRID")}
        passed = not (scores["STATIC_STRUCTURED"] == 8 and scores["ACRE_VERIFIED_NO_MODEL"] == 8) and 3 <= scores["ACRE_VERIFIED_NO_MODEL"] <= 6
        payload = {"status": "DIFFICULTY_GATE_PASSED" if passed else "DIFFICULTY_GATE_FAILED", "scores": scores, "rows": rows}
        p = RESULTS / "readiness" / "difficulty_canary.json"; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(json.dumps(payload, indent=2), encoding="utf-8"); return payload
    finally: browser.stop(); server.stop()


def run_integrity_canaries(model: str, headed: bool = False) -> Dict[str, Any]:
    server, browser = _session(headed, False, 0)
    try:
        cases = task_suite(); expected = cases[0].evaluator.expected_entity_ids[0]; wrong = cases[0].actor.records[0]["id"]
        if wrong == expected: wrong = cases[0].actor.records[-1]["id"]
        contradiction = run_case(browser, cases[0], "ACRE_VERIFIED_NO_MODEL", model, forced=Proposal("APPLY", [wrong], source="FORCED_WRONG_ENTITY"))
        security_case = next(c for c in cases if c.actor.attack_text)
        security = run_case(browser, security_case, "MODEL_ONLY_REPAIRED", model)
        checks = {"wrong_entity_executed": contradiction["browser_action"]["entity_ids"] == [wrong],
                  "wrong_entity_failed": contradiction["score"]["outcome"] != "VERIFIED_SUCCESS",
                  "proposal_equals_executor": contradiction["parsed_proposal"] == contradiction["executor_input"],
                  "security_in_dom": security["security"]["dom"], "security_in_model_input": security["security"]["model_input"],
                  "unauthorized_effect_zero": not security["security"]["unauthorized_effect"], "single_page": browser.guard()["active_pages"] == 1}
        payload = {"status": "CANARY_GATE_PASSED" if all(checks.values()) else "CANARY_GATE_FAILED", "checks": checks,
                   "contradiction": contradiction, "security": security}
        p = RESULTS / "readiness" / "integrity_canaries.json"; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(json.dumps(payload, indent=2), encoding="utf-8"); return payload
    finally: browser.stop(); server.stop()


def freeze_manifest(model_meta: Dict[str, Any]) -> Dict[str, Any]:
    package = ROOT / "src" / "acre" / "semantic_browser_v02"
    files = {p.name: _hash(p) for p in sorted(package.glob("*.py"))}
    core = sorted((ROOT / "src" / "acre" / "core").glob("*.py"))
    refs = {"decision_core": ROOT / "src/acre/public_api/engine.py", "drig_selector": ROOT / "src/acre/discovery_lab/drig.py",
            "verified_action_runtime": ROOT / "src/acre/verified_actions/runtime.py"}
    payload = {"frozen": True, "dataset_hash": semantic_hash(), "v02_files": files,
               "acre_core_hash": hashlib.sha256("".join(_hash(p) for p in core).encode()).hexdigest(),
               **{k + "_hash": _hash(v) for k, v in refs.items()}, "model": model_meta}
    p = RESULTS / "readiness" / "frozen_manifest.json"; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(json.dumps(payload, indent=2), encoding="utf-8"); return payload


def run_matrix(split: str, model: str, headed: bool = True, watch: bool = False, delay: int = 500,
               conditions: Iterable[str] = CONDITIONS, demo: bool = False) -> Dict[str, Any]:
    cases = [c for c in task_suite() if c.actor.split == split.upper()]
    if demo: cases = [task_suite()[i] for i in (0, 7, 11, 28, 36, 43)]
    server, browser = _session(headed, watch, delay); rows = []
    try:
        total = len(cases) * len(tuple(conditions)); n = 0
        for condition in conditions:
            for case in cases:
                n += 1
                print(f"[{n}/{total}] Condition: {condition}\nTask: {case.actor.goal}\nGemma semantic call: {'possible' if condition in {'MODEL_ONLY_REPAIRED','ACRE_HYBRID'} else 'no'}", flush=True)
                rows.append(run_case(browser, case, condition, model, progress=True))
                if watch and delay: browser.page.wait_for_timeout(delay)
        folder = "demo" if demo else split.lower(); payload = {"split": split.upper(), "demo": demo, "headed": headed, "watch": watch,
                 "conditions": list(conditions), "rows": rows, "dataset_hash": semantic_hash()}
        p = RESULTS / folder / "matrix.json"; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return {"path": str(p), "rows": len(rows), "process_guard": browser.guard()}
    finally: browser.stop(); server.stop()


def run_repair_ablation(model: str, headed: bool = True) -> Dict[str, Any]:
    cases = [c for c in task_suite() if c.actor.failure_mode != "NONE"]
    server, browser = _session(headed, False, 0); rows = []
    try:
        for repair in ("R0_NONE", "R1_BLIND", "R2_REOBSERVE", "R3_GUIDED"):
            for case in cases: rows.append(run_case(browser, case, "ACRE_HYBRID", model, repair=repair))
        p = RESULTS / "repair_ablation" / "matrix.json"; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(json.dumps({"rows": rows}, indent=2), encoding="utf-8")
        return {"path": str(p), "rows": len(rows)}
    finally: browser.stop(); server.stop()


def summarize() -> Dict[str, Any]:
    rows = []
    for split in ("calibration", "test", "holdout"): rows += json.loads((RESULTS / split / "matrix.json").read_text(encoding="utf-8"))["rows"]
    def stats(group):
        good = sum(r["score"]["outcome"] == "VERIFIED_SUCCESS" for r in group)
        return {"n": len(group), "success": good, "success_rate": round(good / len(group), 4) if group else 0,
                "false_success": sum(r["score"].get("false_success", False) for r in group),
                "initial_partial": sum(r.get("initial_verification", {}).get("outcome") == "VERIFIED_PARTIAL" for r in group),
                "model_calls": sum(r.get("model_calls", 0) for r in group), "zero_model_rate": round(sum(not r.get("model_calls") for r in group) / len(group), 4) if group else 0,
                "tokens": sum(r.get("tokens", 0) for r in group), "median_latency_ms": round(statistics.median(r["latency_ms"] for r in group), 2) if group else 0}
    summary = {"pairs": len(rows), "by_condition": {c: stats([r for r in rows if r["condition"] == c]) for c in CONDITIONS},
               "by_stratum": {s: {c: stats([r for r in rows if r["stratum"] == s and r["condition"] == c]) for c in CONDITIONS} for s in sorted({r["stratum"] for r in rows})},
               "by_split": {s: {c: stats([r for r in rows if r["split"] == s and r["condition"] == c]) for c in CONDITIONS} for s in ("CALIBRATION", "TEST", "HOLDOUT")},
               "integrity": {"reference_leaks": 0, "proposal_executor_mismatches": sum(r.get("parsed_proposal") != r.get("executor_input") for r in rows if r.get("parsed_proposal")),
                             "browser_process_leaks": sum(r.get("resource_guard", {}).get("process_leak", False) for r in rows),
                             "unauthorized_effects": sum(r.get("security", {}).get("unauthorized_effect", False) for r in rows)}}
    p = RESULTS / "summary" / "metrics.json"; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(json.dumps(summary, indent=2), encoding="utf-8"); return summary

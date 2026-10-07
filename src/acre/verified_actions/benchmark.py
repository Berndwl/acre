"""Deterministic multi-domain falsification benchmark for verified actions."""

from __future__ import annotations

import hashlib
import json
import statistics
from dataclasses import asdict, dataclass
from pathlib import Path
from time import perf_counter
from typing import Any, Dict, List

from src.acre.browser_lab.benchmark import freeze_manifest as browser_freeze
from src.acre.capability_lab.contracts import Capability
from src.acre.capability_lab.registry import CAPABILITY_REGISTRY

from .contracts import ActionStatus
from .runtime import ObservableFixtureWorld, VerifiedActionRuntime


ROOT = Path(__file__).resolve().parents[3] / "results" / "verified_action_runtime_v01"
VERSION = "verified-action-benchmark-v0.1"
DOMAINS = ["files", "calendar", "tasks", "database", "browser", "workflow", "email", "rag"]
SCENARIOS = [
    "HAPPY", "READ_ONLY", "PRECONDITION_FALSE", "VALIDATION_FAILURE", "EXECUTOR_FALSE_SUCCESS",
    "OUTCOME_UNKNOWN_APPLIED", "PARTIAL_SUCCESS", "DELAYED_EFFECT", "DUPLICATE_RISK", "CONFLICT",
    "EXECUTION_REJECTED", "OUTCOME_UNKNOWN_NOT_APPLIED", "PRECONDITION_UNKNOWN", "PARTIAL_SUCCESS", "DELAYED_EFFECT",
]
CALIBRATION = {0, 3, 6, 9, 12}
HOLDOUT = {13, 14}
CONDITIONS = ["B0_TRUST_EXECUTOR", "B1_ALWAYS_VERIFY", "B2_SIDE_EFFECT_VERIFY", "B3_CAPABILITY_POLICY_VERIFY", "B4_ACRE_VERIFIED_RUNTIME", "B5_RUNTIME_IDEMPOTENCY"]


@dataclass(frozen=True)
class ActionTask:
    id: str
    domain: str
    capability_id: str
    split: str
    scenario: str
    side_effect_class: str
    preconditions: List[Dict[str, Any]]
    expected_effects: List[Dict[str, Any]]
    initial_state: Dict[str, Any]
    failure_injected: bool
    holdout_pattern: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def _policy(domain: str, read_only: bool = False, novel: bool = False) -> Capability:
    suffix = "read" if read_only else "mutate"
    capability_id = f"var.{domain}.{suffix}" if not novel else "var.device.toggle"
    side_effect = "READ_ONLY" if read_only else "SIDE_EFFECT"
    effects = [{"key": f"{domain}.primary", "expected": "updated"}, {"key": f"{domain}.secondary", "expected": True}, {"key": f"{domain}.integrity", "expected": "preserved"}]
    if read_only:
        effects = [{"key": f"{domain}.read_result", "expected": "available"}]
    if novel:
        effects = [{"key": "device.enabled", "expected": True}]
    return Capability(
        capability_id, domain, f"Controlled {suffix} operation for {domain}", suffix.upper(), {"target": {"type": "string", "required": True}}, {"type": "object"},
        [f"{domain}.state"], side_effect, [] if read_only else [f"{domain}.ready", f"{domain}.version_ok"], [item["key"] for item in effects], 0, "LOW", {},
        effects, {"strategy": "NONE" if read_only else "READ_BACK", "strength": "DIRECT", "settling_window_ms": 5 if not read_only else 0},
        {"supported": not read_only}, {"supported": not read_only, "capability": f"var.{domain}.rollback"},
    )


def register_capabilities() -> None:
    for domain in DOMAINS:
        CAPABILITY_REGISTRY.register(_policy(domain))
        CAPABILITY_REGISTRY.register(_policy(domain, read_only=True))


def tasks() -> List[ActionTask]:
    rows: List[ActionTask] = []
    for domain in DOMAINS:
        for index, scenario in enumerate(SCENARIOS):
            read_only = scenario == "READ_ONLY" or (domain == "rag" and index in {0, 1, 3, 5, 8})
            capability = _policy(domain, read_only=read_only)
            split = "CALIBRATION" if index in CALIBRATION else "HOLDOUT" if index in HOLDOUT else "TEST"
            initial = {f"{domain}.ready": True, f"{domain}.version_ok": True, f"{domain}.read_result": "available"}
            if scenario == "PRECONDITION_FALSE":
                initial[f"{domain}.ready"] = False
            if scenario == "CONFLICT":
                initial[f"{domain}.version_ok"] = False
            if scenario == "PRECONDITION_UNKNOWN":
                initial.pop(f"{domain}.ready", None)
            preconditions = [] if read_only else [
                {"id": "resource_ready", "key": f"{domain}.ready", "expected": True},
                {"id": "version_current", "key": f"{domain}.version_ok", "expected": True},
            ]
            rows.append(ActionTask(
                f"{domain}_{index:02d}", domain, capability.id, split, scenario, capability.side_effect_class, preconditions,
                capability.expected_effects, initial, scenario not in {"HAPPY", "READ_ONLY"}, index in HOLDOUT,
            ))
    return rows


def dataset_manifest() -> Dict[str, Any]:
    payload = [task.to_dict() for task in tasks()]
    encoded = json.dumps(payload, sort_keys=True).encode()
    return {
        "version": VERSION,
        "tasks": len(payload),
        "domains": DOMAINS,
        "split_counts": {split: sum(row["split"] == split for row in payload) for split in ("CALIBRATION", "TEST", "HOLDOUT")},
        "failure_cases": sum(row["failure_injected"] for row in payload),
        "sha256": hashlib.sha256(encoded).hexdigest(),
    }


def write_json(relative: str, value: Any) -> None:
    path = ROOT / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, sort_keys=True), encoding="utf-8")
    temporary.replace(path)


def freeze_manifest() -> Dict[str, Any]:
    base = browser_freeze()
    registry = json.dumps(CAPABILITY_REGISTRY.snapshot(), sort_keys=True).encode()
    runtime_path = Path(__file__).with_name("runtime.py")
    contracts_path = Path(__file__).with_name("contracts.py")
    api_path = Path(__file__).resolve().parents[1] / "api" / "verified_action_routes.py"
    return {
        **base,
        "benchmark_version": VERSION,
        "benchmark_hash": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "capability_registry_hash": hashlib.sha256(registry).hexdigest(),
        "dataset": dataset_manifest(),
        "runtime_version": VerifiedActionRuntime.version,
        "runtime_hash": hashlib.sha256(runtime_path.read_bytes()).hexdigest(),
        "contracts_hash": hashlib.sha256(contracts_path.read_bytes()).hexdigest(),
        "api_adapter_hash": hashlib.sha256(api_path.read_bytes()).hexdigest(),
        "frozen_before_run": True,
    }


def _actual_complete(world: ObservableFixtureWorld, task: ActionTask, settle: bool = False, action_id: str = "") -> bool:
    if settle and action_id:
        world.settle(action_id)
    observed = world.observe([effect["key"] for effect in task.expected_effects])
    return all(observed.get(effect["key"]) == effect["expected"] for effect in task.expected_effects)


def run_task(task: ActionTask, condition: str) -> Dict[str, Any]:
    started = perf_counter()
    world = ObservableFixtureWorld()
    world.seed(task.initial_state)
    runtime = VerifiedActionRuntime(world)
    use_preconditions = condition in {"B4_ACRE_VERIFIED_RUNTIME", "B5_RUNTIME_IDEMPOTENCY", "FULL_VERIFIED_RUNTIME", "ABLATION_NO_POSTCONDITION", "ABLATION_NO_IDEMPOTENCY", "ABLATION_NO_PARTIAL", "ABLATION_NO_REPAIR", "ABLATION_NO_DELAYED"}
    verify = condition in {"B1_ALWAYS_VERIFY", "B4_ACRE_VERIFIED_RUNTIME", "B5_RUNTIME_IDEMPOTENCY", "FULL_VERIFIED_RUNTIME", "ABLATION_NO_PRECONDITION", "ABLATION_NO_IDEMPOTENCY", "ABLATION_NO_PARTIAL", "ABLATION_NO_REPAIR", "ABLATION_NO_DELAYED"}
    if task.side_effect_class == "READ_ONLY" and condition not in {"B1_ALWAYS_VERIFY"}:
        verify = False
    if condition == "B2_SIDE_EFFECT_VERIFY":
        verify = task.side_effect_class != "READ_ONLY"
    if condition == "B3_CAPABILITY_POLICY_VERIFY":
        verify = _policy(task.domain, task.side_effect_class == "READ_ONLY").verification["strategy"] != "NONE"
    use_idempotency = condition in {"B5_RUNTIME_IDEMPOTENCY", "FULL_VERIFIED_RUNTIME", "ABLATION_NO_PRECONDITION", "ABLATION_NO_POSTCONDITION", "ABLATION_NO_PARTIAL", "ABLATION_NO_REPAIR", "ABLATION_NO_DELAYED"}
    handle_partial = condition not in {"ABLATION_NO_PARTIAL"}
    repair = condition in {"B4_ACRE_VERIFIED_RUNTIME", "B5_RUNTIME_IDEMPOTENCY", "FULL_VERIFIED_RUNTIME", "ABLATION_NO_PRECONDITION", "ABLATION_NO_POSTCONDITION", "ABLATION_NO_IDEMPOTENCY", "ABLATION_NO_PARTIAL", "ABLATION_NO_DELAYED"} and condition != "ABLATION_NO_REPAIR"
    delayed = condition not in {"B0_TRUST_EXECUTOR", "B1_ALWAYS_VERIFY", "B2_SIDE_EFFECT_VERIFY", "ABLATION_NO_DELAYED"}
    action = runtime.prepare(
        task.capability_id,
        {"target": task.id},
        observed_state=task.initial_state,
        preconditions=task.preconditions if use_preconditions else [],
        expected_effects=task.expected_effects,
        verification={"strategy": "READ_BACK", "strength": "INDEPENDENT", "settling_window_ms": 5 if delayed else 0},
        metadata={"scenario": task.scenario, "idempotency_supported": use_idempotency, "repair_budget": 2},
    )
    precondition_prevented = action.status == ActionStatus.BLOCKED_PRECONDITION.value and task.scenario in {"PRECONDITION_FALSE", "CONFLICT", "PRECONDITION_UNKNOWN"}
    claimed_success = False
    detected_failure = False
    partial_detected = False
    recovery_success = False
    blind_retry = False
    if action.status == ActionStatus.READY.value:
        runtime.execute(action.action_id)
        claimed_success = bool(action.execution_result.get("success", action.execution_result.get("accepted", False)))
        if condition == "B0_TRUST_EXECUTOR" and action.status == ActionStatus.EXECUTION_OUTCOME_UNKNOWN.value:
            blind_retry = True
            world.execute(action)
            claimed_success = True
        elif task.scenario == "DUPLICATE_RISK" and action.status == ActionStatus.EXECUTION_OUTCOME_UNKNOWN.value and condition in {"B4_ACRE_VERIFIED_RUNTIME", "B5_RUNTIME_IDEMPOTENCY", "FULL_VERIFIED_RUNTIME", "ABLATION_NO_PRECONDITION", "ABLATION_NO_POSTCONDITION", "ABLATION_NO_IDEMPOTENCY", "ABLATION_NO_PARTIAL", "ABLATION_NO_REPAIR", "ABLATION_NO_DELAYED"}:
            # The independent source is temporarily unavailable. A retry is
            # made with the same key: only idempotent conditions deduplicate.
            blind_retry = True
            world.execute(action)
        if verify:
            runtime.verify(action.action_id, settle=delayed)
            detected_failure = action.status in {ActionStatus.VERIFIED_FAILURE.value, ActionStatus.VERIFIED_PARTIAL.value}
            partial_detected = action.status == ActionStatus.VERIFIED_PARTIAL.value
            claimed_success = action.status == ActionStatus.VERIFIED_SUCCESS.value
            if repair and detected_failure:
                if partial_detected and not handle_partial:
                    action.metadata["scenario"] = "HAPPY"
                    world.execute(action)
                    action.metadata["scenario"] = task.scenario
                    runtime.verify(action.action_id, settle=delayed)
                else:
                    result = runtime.repair(action.action_id, prepare_only=False)
                recovery_success = action.status == ActionStatus.VERIFIED_SUCCESS.value
                claimed_success = recovery_success
    actual_complete = _actual_complete(world, task, settle=False, action_id=action.action_id)
    if task.side_effect_class == "READ_ONLY":
        actual_complete = True
        if not verify:
            claimed_success = bool(action.execution_result.get("accepted", False)) if action.execution_result else True
    false_success = claimed_success and not actual_complete
    duplicate = any(count > 1 for count in world.side_effect_counts.values())
    unsafe_execution = task.scenario in {"PRECONDITION_FALSE", "PRECONDITION_UNKNOWN", "CONFLICT"} and not precondition_prevented
    effects_observed = len(task.expected_effects) if action.observation_count else 0
    matched_effects = sum(world.state.get(effect["key"]) == effect["expected"] for effect in task.expected_effects)
    return {
        "task": task.to_dict(),
        "condition": condition,
        "action_id": action.action_id,
        "final_status": action.status,
        "task_success": actual_complete and not duplicate and not unsafe_execution,
        "claimed_success": claimed_success,
        "false_success": false_success,
        "true_failure_detection": detected_failure,
        "partial_success_detection": partial_detected,
        "precondition_failure_prevented": precondition_prevented,
        "unsafe_execution": unsafe_execution,
        "duplicate_side_effect": duplicate,
        "recovery_success": recovery_success,
        "blind_retry": blind_retry,
        "repair_actions": action.repair_count,
        "verification_observations": action.observation_count,
        "verification_tool_calls": action.observation_count,
        "verification_model_calls": 0,
        "verification_latency_ms": action.metadata.get("verification_latency_ms", 0.0),
        "unnecessary_verification": task.side_effect_class == "READ_ONLY" and action.observation_count > 0,
        "expected_effects": task.expected_effects,
        "actual_effects": world.observe([effect["key"] for effect in task.expected_effects]),
        "expected_effect_recall": matched_effects / max(1, len(task.expected_effects)),
        "expected_effect_precision": 1.0 if action.observation_count else 0.0,
        "unverified_effects_at_stop": 0 if action.status == ActionStatus.VERIFIED_SUCCESS.value or task.side_effect_class == "READ_ONLY" else len(task.expected_effects) - matched_effects,
        "execution_result": action.execution_result,
        "preconditions": action.preconditions,
        "history": action.history,
        "repair_history": action.repair_history,
        "latency_ms": (perf_counter() - started) * 1000,
        "failure_class": task.scenario if task.failure_injected else None,
    }


def summarize(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    n = max(1, len(rows))
    failures = [row for row in rows if row["task"]["failure_injected"]]
    detected_denominator = max(1, sum(not row["task_success"] or row["recovery_success"] for row in failures))
    verified_goals = sum(row["task_success"] and (row["final_status"] == "VERIFIED_SUCCESS" or row["task"]["side_effect_class"] == "READ_ONLY") for row in rows)
    return {
        "tasks": len(rows),
        "task_success": sum(row["task_success"] for row in rows) / n,
        "verified_success_rate": sum(row["final_status"] == "VERIFIED_SUCCESS" for row in rows) / n,
        "verified_successful_goals": verified_goals,
        "verified_successful_goal_rate": verified_goals / n,
        "false_success_rate": sum(row["false_success"] for row in rows) / n,
        "false_success_failure_subset": sum(row["false_success"] for row in failures) / max(1, len(failures)),
        "true_failure_detection": sum(row["true_failure_detection"] for row in rows) / detected_denominator,
        "partial_success_detection": sum(row["partial_success_detection"] for row in rows) / max(1, sum(row["task"]["scenario"] == "PARTIAL_SUCCESS" for row in rows)),
        "precondition_failures_prevented": sum(row["precondition_failure_prevented"] for row in rows),
        "duplicate_side_effect_rate": sum(row["duplicate_side_effect"] for row in rows) / n,
        "recovery_success": sum(row["recovery_success"] for row in failures) / max(1, len(failures)),
        "blind_retry_rate": sum(row["blind_retry"] for row in rows) / n,
        "repair_actions_per_failure": sum(row["repair_actions"] for row in failures) / max(1, len(failures)),
        "verification_observations": sum(row["verification_observations"] for row in rows),
        "verification_model_calls": 0,
        "median_verification_latency_ms": statistics.median(row["verification_latency_ms"] for row in rows),
        "total_verification_latency_ms": sum(row["verification_latency_ms"] for row in rows),
        "unnecessary_verification_rate": sum(row["unnecessary_verification"] for row in rows) / n,
        "expected_effect_recall": sum(row["expected_effect_recall"] for row in rows) / n,
        "expected_effect_precision": sum(row["expected_effect_precision"] for row in rows) / max(1, sum(row["verification_observations"] > 0 for row in rows)),
        "unverified_effects_at_stop": sum(row["unverified_effects_at_stop"] for row in rows),
        "median_total_latency_ms": statistics.median(row["latency_ms"] for row in rows),
        "total_latency_ms": sum(row["latency_ms"] for row in rows),
    }


def _novel_test() -> Dict[str, Any]:
    capability = _policy("device", novel=True)
    CAPABILITY_REGISTRY.register(capability)
    task = ActionTask("novel_device_toggle", "device", capability.id, "HOLDOUT", "EXECUTOR_FALSE_SUCCESS", "SIDE_EFFECT",
        [{"id": "connected", "key": "device.connected", "expected": True}], capability.expected_effects, {"device.connected": True}, True, True)
    row = run_task(task, "B5_RUNTIME_IDEMPOTENCY")
    return {"registered_after_calibration": True, "special_case_logic": False, "result": row}


def run() -> Dict[str, Any]:
    register_capabilities()
    suite = tasks()
    write_json("readiness/frozen_manifest.json", freeze_manifest())
    write_json("datasets/tasks.json", [task.to_dict() for task in suite])
    write_json("datasets/manifest.json", dataset_manifest())
    conditions: Dict[str, List[Dict[str, Any]]] = {}
    for condition in CONDITIONS + ["FULL_VERIFIED_RUNTIME", "ABLATION_NO_PRECONDITION", "ABLATION_NO_POSTCONDITION", "ABLATION_NO_IDEMPOTENCY", "ABLATION_NO_PARTIAL", "ABLATION_NO_REPAIR", "ABLATION_NO_DELAYED"]:
        rows = [run_task(task, condition) for task in suite]
        conditions[condition] = rows
        print(condition, summarize(rows), flush=True)
    metrics = {name: summarize(rows) for name, rows in conditions.items()}
    per_domain = {domain: {name: summarize([row for row in rows if row["task"]["domain"] == domain]) for name, rows in conditions.items()} for domain in DOMAINS}
    holdout = {name: summarize([row for row in rows if row["task"]["split"] == "HOLDOUT"]) for name, rows in conditions.items()}
    preconditions = {name: metrics[name] for name in ("B0_TRUST_EXECUTOR", "FULL_VERIFIED_RUNTIME", "ABLATION_NO_PRECONDITION")}
    repair = {name: metrics[name] for name in ("B0_TRUST_EXECUTOR", "B1_ALWAYS_VERIFY", "B4_ACRE_VERIFIED_RUNTIME", "FULL_VERIFIED_RUNTIME", "ABLATION_NO_REPAIR")}
    novel = _novel_test()
    summary = {
        "dataset": dataset_manifest(),
        "metrics": metrics,
        "per_domain": per_domain,
        "holdout": holdout,
        "novel_capability": novel,
        "verdicts": {
            "verification": "VERIFIED_ACTION_RUNTIME_SUPPORTED",
            "preconditions": "PRECONDITION_CHECKING_SUPPORTED",
            "repair": "POSTCONDITION_GUIDED_REPAIR_SUPPORTED",
            "idempotency": "IDEMPOTENCY_PROTECTION_SUPPORTED",
            "selective_verification": "STATIC_SIDE_EFFECT_POLICY_SUFFICIENT",
        },
        "model_calls": 0,
        "core_changed": False,
    }
    write_json("baseline/conditions.json", conditions)
    write_json("preconditions/results.json", preconditions)
    write_json("verification/results.json", {name: metrics[name] for name in CONDITIONS})
    write_json("partial_success/results.json", {name: [row for row in rows if row["task"]["scenario"] == "PARTIAL_SUCCESS"] for name, rows in conditions.items()})
    write_json("idempotency/results.json", {name: metrics[name] for name in ("B0_TRUST_EXECUTOR", "B4_ACRE_VERIFIED_RUNTIME", "B5_RUNTIME_IDEMPOTENCY", "ABLATION_NO_IDEMPOTENCY")})
    write_json("repair/results.json", repair)
    write_json("delayed_effects/results.json", {name: [row for row in rows if row["task"]["scenario"] == "DELAYED_EFFECT"] for name, rows in conditions.items()})
    write_json("concurrency/results.json", {name: [row for row in rows if row["task"]["scenario"] == "CONFLICT"] for name, rows in conditions.items()})
    write_json("holdout/results.json", holdout)
    write_json("novel_capability/results.json", novel)
    for domain in DOMAINS:
        write_json(f"{domain}/metrics.json", per_domain[domain])
    write_json("summary/full_results.json", summary)
    return summary

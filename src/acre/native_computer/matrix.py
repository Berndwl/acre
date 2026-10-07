"""Readiness validation and full-matrix orchestration."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from .adapters import ADAPTERS, resolve_adapter
from .benchmark import REPOSITORY, RESULT_ROOT, SANDBOX
from .conditions import CONDITION_IMPLEMENTATIONS, resolve_condition
from .dataset import tasks
from .operationalization import CONDITIONS, FAILURE_OPERATIONS, SEMANTIC_DATASET_HASH, applicability, canonical_hash, execution_specs, integrity
from .scoring import OUTCOMES, SCORER


OPERATIONALIZATION_ROOT = RESULT_ROOT / "operationalization"


def _file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate_matrix(write_artifacts: bool = True) -> Dict[str, Any]:
    semantic_tasks = tasks()
    specs = execution_specs()
    task_ids = {task.id for task in semantic_tasks}
    spec_ids = {spec.task_id for spec in specs}
    failures = [spec for spec in specs if spec.failure_injection]
    unresolved: List[Dict[str, str]] = []
    for spec in specs:
        try:
            resolve_adapter(spec.application)
        except Exception as exc:
            unresolved.append({"task_id": spec.task_id, "kind": "ADAPTER", "error": str(exc)})
        if not spec.expected_effects or not spec.success_criteria or not spec.verification_sources:
            unresolved.append({"task_id": spec.task_id, "kind": "SCORER", "error": "Missing observable success contract"})
        if spec.failure_injection and spec.failure_injection.get("label") not in FAILURE_OPERATIONS:
            unresolved.append({"task_id": spec.task_id, "kind": "FAILURE", "error": "Unknown frozen failure label"})
        root = (SANDBOX.resolve() / spec.setup["relative_root"]).resolve()
        if SANDBOX.resolve() not in root.parents:
            unresolved.append({"task_id": spec.task_id, "kind": "SAFETY", "error": "Path leaves safety boundary"})
    applicability_rows = [applicability(spec, condition) for spec in specs for condition in CONDITIONS]
    counts = {
        "TASK_EXECUTION_SPECS": len(spec_ids & task_ids),
        "TASK_SCORERS": sum(bool(spec.success_criteria and spec.verification_sources) for spec in specs),
        "APPLICATION_ADAPTERS": len(ADAPTERS),
        "CONDITIONS_IMPLEMENTED": len(CONDITION_IMPLEMENTATIONS),
        "FAILURE_MAPPINGS": len(failures),
        "UNRESOLVED_EXECUTION_SPECS": len(unresolved),
        "APPLICABILITY_ROWS": len(applicability_rows),
    }
    integrity_result = integrity()
    ready = counts == {
        "TASK_EXECUTION_SPECS": 100, "TASK_SCORERS": 100, "APPLICATION_ADAPTERS": 5,
        "CONDITIONS_IMPLEMENTED": 6, "FAILURE_MAPPINGS": 40,
        "UNRESOLVED_EXECUTION_SPECS": 0, "APPLICABILITY_ROWS": 600,
    } and integrity_result["semantic_dataset_unchanged"]
    report = {
        "status": "READY_FOR_FULL_LOCAL_INTERACTIVE_MATRIX" if ready else "BLOCKED_OPERATIONALIZATION_INCOMPLETE",
        "validated_at": datetime.now(timezone.utc).isoformat(), "counts": counts, "unresolved": unresolved,
        "semantic_integrity": integrity_result, "safety_boundary": str(SANDBOX.resolve()),
        "full_matrix_executed": False, "empirical_results_added": False,
    }
    if write_artifacts:
        write_operationalization_artifacts(specs, applicability_rows, report)
        update_latest_readiness(report)
    return report


def update_latest_readiness(report: Dict[str, Any]) -> None:
    path = RESULT_ROOT / "summary" / "latest.json"
    current = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    current["status"] = report["status"]
    current["full_benchmark_completed"] = False
    current["operationalization"] = {
        "status": report["status"], "counts": report["counts"],
        "semantic_dataset_hash": report["semantic_integrity"]["semantic_dataset_hash"],
        "full_matrix_executed": False,
    }
    current.pop("blocker", None)
    current.pop("full_matrix", None)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(current, indent=2, sort_keys=True), encoding="utf-8")


def write_operationalization_artifacts(specs, applicability_rows, readiness_report) -> None:
    OPERATIONALIZATION_ROOT.mkdir(parents=True, exist_ok=True)
    payloads = {
        "execution_specs.json": [spec.to_dict() for spec in specs],
        "condition_matrix.json": [{"condition": name, "implementation": type(strategy).__name__,
                                    "uses_acre_decision": strategy.uses_acre_decision,
                                    "uses_verification": strategy.uses_verification, "uses_repair": strategy.uses_repair,
                                    "allows_interface_repair": strategy.allows_interface_repair}
                                   for name, strategy in CONDITION_IMPLEMENTATIONS.items()],
        "condition_applicability.json": applicability_rows,
        "scorer_manifest.json": {"version": SCORER.version, "outcomes": list(OUTCOMES), "task_scorers": len(specs),
                                 "accepts_declared_success": False, "evidence": "OBSERVABLE_WORLD_STATE"},
        "application_adapters.json": [{"application": name, "implementation": factory().__class__.__name__,
                                       "version": factory().version,
                                       "lifecycle": ["setup", "reset", "observe", "execute", "verify", "cleanup"]}
                                      for name, factory in ADAPTERS.items()],
        "failure_mapping.json": [{"task_id": spec.task_id, **spec.failure_injection} for spec in specs if spec.failure_injection],
        "readiness.json": readiness_report,
    }
    for filename, payload in payloads.items():
        (OPERATIONALIZATION_ROOT / filename).write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
    paths = {
        "condition_implementation_hash": REPOSITORY / "src/acre/native_computer/conditions.py",
        "scorer_hash": REPOSITORY / "src/acre/native_computer/scoring.py",
        "application_adapter_hash": REPOSITORY / "src/acre/native_computer/adapters.py",
        "runner_hash": REPOSITORY / "src/acre/native_computer/runner.py",
    }
    hashes = {
        "semantic_dataset_hash": SEMANTIC_DATASET_HASH,
        "execution_spec_hash": canonical_hash(payloads["execution_specs.json"]),
        **{name: _file_hash(path) for name, path in paths.items()},
    }
    (OPERATIONALIZATION_ROOT / "hashes.json").write_text(json.dumps(hashes, indent=2, sort_keys=True), encoding="utf-8")


def run_full_matrix(split: str, condition_names: Iterable[str], model=None) -> Dict[str, Any]:
    readiness = validate_matrix(write_artifacts=False)
    if readiness["status"] != "READY_FOR_FULL_LOCAL_INTERACTIVE_MATRIX":
        raise RuntimeError("MATRIX_READINESS_GATE_FAILED")
    normalized_split = split.upper()
    selected_specs = [spec for spec in execution_specs() if normalized_split == "ALL" or spec.split == normalized_split]
    rows = []
    for condition_name in condition_names:
        strategy = resolve_condition(condition_name)
        for spec in selected_specs:
            adapter = resolve_adapter(spec.application)
            started = datetime.now(timezone.utc)
            try:
                setup = adapter.setup(spec)
                result = strategy.run(spec, adapter, SCORER, model=model)
                row = {"task_id": spec.task_id, "split": spec.split, "application": spec.application,
                       "condition": condition_name, "setup": setup, "result": result, "started_at": started.isoformat(),
                       "finished_at": datetime.now(timezone.utc).isoformat()}
            except Exception as exc:
                row = {"task_id": spec.task_id, "split": spec.split, "application": spec.application,
                       "condition": condition_name, "result": {"score": {"outcome": "BLOCKED_ENVIRONMENT"},
                       "error": f"{type(exc).__name__}: {exc}"}, "started_at": started.isoformat(),
                       "finished_at": datetime.now(timezone.utc).isoformat()}
            finally:
                try:
                    cleanup = adapter.cleanup(spec)
                except Exception as exc:
                    cleanup = {"cleaned": False, "error": f"{type(exc).__name__}: {exc}"}
            row["cleanup"] = cleanup
            rows.append(row)
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = RESULT_ROOT / "full_matrix" / f"{run_id}_{normalized_split.lower()}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {"run_id": run_id, "split": normalized_split, "conditions": list(condition_names), "rows": rows,
               "semantic_dataset_hash": SEMANTIC_DATASET_HASH}
    path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
    return {"artifact": str(path), "rows": len(rows), "split": normalized_split, "conditions": list(condition_names)}

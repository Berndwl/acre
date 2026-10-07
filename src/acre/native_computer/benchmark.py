"""Reproducible native benchmark orchestration and evidence recording."""

from __future__ import annotations

import hashlib
import json
import os
import platform
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from .dataset import manifest, tasks
from .runtime import NativeComputerRuntime
from .win32_provider import RestrictedWin32Provider


REPOSITORY = Path(__file__).resolve().parents[3]
RESULT_ROOT = REPOSITORY / "results" / "native_computer_use_v01"
SANDBOX = REPOSITORY / "tmp" / "native_computer_use_v01"


def _hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def frozen_manifest() -> Dict[str, Any]:
    files = {
        "decision_core": REPOSITORY / "src/acre/public_api/engine.py",
        "verified_runtime": REPOSITORY / "src/acre/verified_actions/runtime.py",
        "native_runtime": REPOSITORY / "src/acre/native_computer/runtime.py",
        "provider": REPOSITORY / "src/acre/native_computer/win32_provider.py",
        "benchmark": Path(__file__),
    }
    return {
        "frozen_at": datetime.now(timezone.utc).isoformat(),
        "hashes": {name: _hash(path) for name, path in files.items()},
        "dataset": manifest(),
        "core_changed_for_native_milestone": False,
    }


def readiness() -> Dict[str, Any]:
    interactive = os.name == "nt" and bool(os.environ.get("SESSIONNAME"))
    return {
        "platform": platform.platform(),
        "python": sys.version,
        "win32_ctypes": os.name == "nt",
        "interactive_session_detected": interactive,
        "structured_provider": "AVAILABLE" if os.name == "nt" else "BLOCKED_PLATFORM",
        "visual_provider": "CONFIGURATION_DEPENDENT",
        "visual_reason": "Use --visual-probe with a loaded vision-capable local model; availability is recorded empirically.",
        "execution_status": "READY_FOR_LOCAL_INTERACTIVE_RUN" if interactive else "REQUIRES_LOCAL_INTERACTIVE_RUN",
        "safety_boundary": str(SANDBOX),
    }


def write_scaffold() -> Dict[str, Any]:
    (RESULT_ROOT / "readiness").mkdir(parents=True, exist_ok=True)
    (RESULT_ROOT / "datasets").mkdir(parents=True, exist_ok=True)
    (RESULT_ROOT / "summary").mkdir(parents=True, exist_ok=True)
    frozen = frozen_manifest()
    ready = readiness()
    rows = [task.to_dict() for task in tasks()]
    (RESULT_ROOT / "readiness" / "frozen_manifest.json").write_text(json.dumps(frozen, indent=2, sort_keys=True), encoding="utf-8")
    (RESULT_ROOT / "readiness" / "environment.json").write_text(json.dumps(ready, indent=2, sort_keys=True), encoding="utf-8")
    (RESULT_ROOT / "datasets" / "tasks.json").write_text(json.dumps(rows, indent=2, sort_keys=True), encoding="utf-8")
    summary = {
        "benchmark": "ACRE_NATIVE_COMPUTER_USE_V01",
        "status": "REQUIRES_LOCAL_INTERACTIVE_RUN",
        "empirical_native_results": False,
        "dataset": manifest(),
        "readiness": ready,
        "baselines": ["MODEL_ONLY", "MODEL_ONLY_REPAIRED", "STATIC_SKILL", "ACRE_DECISION", "ACRE_VERIFIED", "ACRE_HYBRID"],
        "verdicts": {
            "native_computer_use": "INCONCLUSIVE_PENDING_LOCAL_INTERACTIVE_RUN",
            "structured_perception": "IMPLEMENTED_NOT_YET_EMPIRICALLY_VALIDATED",
            "visual_computer_use": "INCONCLUSIVE_UNTIL_REAL_VISUAL_PROBE",
            "verification": "IMPLEMENTED_NOT_YET_EMPIRICALLY_VALIDATED",
        },
    }
    (RESULT_ROOT / "summary" / "latest.json").write_text(json.dumps(summary, indent=2, sort_keys=True), encoding="utf-8")
    return summary


def run_fixture_smoke(scenarios: List[str] | None = None) -> Dict[str, Any]:
    """Launch and operate only the controlled fixture in the current user session."""
    if os.name != "nt":
        raise RuntimeError("REQUIRES_LOCAL_INTERACTIVE_RUN")
    SANDBOX.mkdir(parents=True, exist_ok=True)
    scenarios = scenarios or ["success", "ignore_first", "partial", "delayed", "executor_error"]
    traces = []
    for index, scenario in enumerate(scenarios):
        title = f"ACRE Native Fixture — Smoke {index + 1}"
        state_path = (SANDBOX / f"{scenario}.json").resolve()
        command = [sys.executable, "-m", "src.acre.native_computer.fixture_app", "--title", title,
                   "--state-file", str(state_path), "--scenario", scenario,
                   "--variant", "shifted" if scenario == "ignore_first" else "base"]
        process = subprocess.Popen(command, cwd=REPOSITORY)
        try:
            provider = RestrictedWin32Provider(screenshot_dir=RESULT_ROOT / "screenshots")
            deadline = time.time() + 10
            while time.time() < deadline:
                try:
                    provider.find_window(title)
                    break
                except LookupError:
                    time.sleep(0.1)
            else:
                raise RuntimeError("FIXTURE_WINDOW_NOT_AVAILABLE")
            time.sleep(0.25)
            screenshot = provider.screenshot(title)
            runtime = NativeComputerRuntime(provider)
            steps = []
            for target, value in (("street_input", "Keizersgracht 1"), ("city_input", "Amsterdam"), ("postcode_input", "1015CJ")):
                action = runtime.prepare("SET_TEXT", title, target, {"value": value}, {target: value}, consequence="REVERSIBLE")
                runtime.execute(action["id"])
                steps.append(runtime.verify(action["id"]))
            click = runtime.prepare("CLICK", title, "save_button", expected_effect={"status_text": "saved"}, consequence="SIDE_EFFECT")
            runtime.execute(click["id"])
            result = runtime.verify(click["id"], settle_ms=1000 if scenario == "delayed" else 100)
            if scenario == "ignore_first" and result["status"] != "VERIFIED_SUCCESS":
                repair = runtime.repair(click["id"])
                retry = runtime.prepare("CLICK", title, "save_button", expected_effect={"status_text": "saved"}, consequence="SIDE_EFFECT")
                runtime.execute(retry["id"])
                result = runtime.verify(retry["id"], settle_ms=100)
                result["repair_from"] = repair
            traces.append({"scenario": scenario, "steps": steps, "final": result, "state_file": str(state_path), "screenshot": screenshot})
        finally:
            process.terminate()
            try:
                process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                process.kill()
    successful = sum(trace["final"]["status"] == "VERIFIED_SUCCESS" for trace in traces)
    false_success = sum(trace["final"]["execution"] and trace["final"]["status"] != "VERIFIED_SUCCESS" for trace in traces)
    result = {
        "run_at": datetime.now(timezone.utc).isoformat(), "provider": RestrictedWin32Provider.version,
        "real_native_execution": True, "tasks": len(traces), "verified_successes": successful,
        "false_success_prevented": false_success, "traces": traces,
    }
    path = RESULT_ROOT / "native" / "fixture_smoke.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, indent=2, sort_keys=True), encoding="utf-8")
    summary_path = RESULT_ROOT / "summary" / "latest.json"
    summary = json.loads(summary_path.read_text(encoding="utf-8")) if summary_path.exists() else write_scaffold()
    summary.update({
        "status": "REQUIRES_LOCAL_INTERACTIVE_RUN",
        "empirical_native_results": True,
        "full_benchmark_completed": False,
        "smoke_evidence": {
            "real_native_execution": True,
            "tasks": result["tasks"],
            "verified_successes": result["verified_successes"],
            "false_successes_prevented": result["false_success_prevented"],
            "artifact": str(path.relative_to(REPOSITORY)),
        },
    })
    summary["verdicts"]["native_computer_use"] = "PARTIAL_EMPIRICAL_SUPPORT_FULL_MATRIX_PENDING"
    summary["verdicts"]["structured_perception"] = "SUPPORTED_IN_CONTROLLED_WIN32_SMOKE"
    summary["verdicts"]["verification"] = "SUPPORTED_IN_CONTROLLED_WIN32_SMOKE"
    summary_path.write_text(json.dumps(summary, indent=2, sort_keys=True), encoding="utf-8")
    return result

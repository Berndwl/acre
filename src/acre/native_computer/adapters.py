"""Sandboxed application adapters for the frozen native benchmark."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, Optional

from .benchmark import REPOSITORY, SANDBOX
from .operationalization import ExecutionSpec
from .runtime import NativeComputerRuntime
from .win32_provider import RestrictedWin32Provider


def _safe_path(relative: str) -> Path:
    root = SANDBOX.resolve()
    target = (root / relative).resolve()
    if target != root and root not in target.parents:
        raise PermissionError("BENCHMARK_SAFETY_BOUNDARY_VIOLATION")
    return target


class ApplicationAdapter:
    application = "base"
    version = "native-adapter-v0.1"

    def __init__(self):
        self.process: Optional[subprocess.Popen] = None
        self.window_title: Optional[str] = None
        self.provider: Optional[RestrictedWin32Provider] = None

    def reset(self, spec: ExecutionSpec) -> Dict[str, Any]:
        self.cleanup(spec)
        root = _safe_path(spec.setup["relative_root"])
        if root.exists():
            shutil.rmtree(root)
        root.mkdir(parents=True, exist_ok=True)
        return {"reset": True, "root": str(root)}

    def setup(self, spec: ExecutionSpec) -> Dict[str, Any]:
        raise NotImplementedError

    def observe(self, spec: ExecutionSpec) -> Dict[str, Any]:
        return {"application": self.application, "window_title": self.window_title, "provenance": "ENVIRONMENT_OBSERVATION"}

    def execute(self, spec: ExecutionSpec, action: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        raise NotImplementedError

    def verify(self, spec: ExecutionSpec) -> Dict[str, Any]:
        raise NotImplementedError

    def cleanup(self, spec: ExecutionSpec) -> Dict[str, Any]:
        if self.process is not None and self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.process.kill()
        self.process = None
        root = _safe_path(spec.setup["relative_root"])
        if root.exists():
            shutil.rmtree(root)
        return {"cleaned": True, "root": str(root)}

    @staticmethod
    def _injected_no_effect(spec: ExecutionSpec) -> bool:
        return bool(spec.failure_injection and spec.failure_injection["mode"] in {"CLICK_NO_EFFECT", "TYPE_NO_EFFECT", "SAVE_FAILED", "POSTCONDITION_NOT_MET"})

    def _wait_for_window(self, prefix: str, timeout: float = 10) -> None:
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                self.provider.find_window(prefix)
                return
            except LookupError:
                time.sleep(0.1)
        raise RuntimeError("WINDOW_NOT_FOUND")

    def _wait_for_elements(self, prefix: str, required: set[str], timeout: float = 5) -> None:
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                found = {element.id for element in self.provider.find_window(prefix).elements}
                if required <= found:
                    return
            except LookupError:
                pass
            time.sleep(0.05)
        raise RuntimeError(f"ELEMENT_NOT_FOUND: {sorted(required)}")


class FixtureAdapter(ApplicationAdapter):
    def __init__(self, application: str):
        super().__init__()
        self.application = application

    def setup(self, spec: ExecutionSpec) -> Dict[str, Any]:
        self.reset(spec)
        root = _safe_path(spec.setup["relative_root"])
        state = root / "state.json"
        self.window_title = f"ACRE Native Fixture — {spec.task_id}"
        scenario = "success"
        if spec.failure_injection:
            scenario = {"CLICK_NO_EFFECT": "ignore_first", "POSTCONDITION_NOT_MET": "partial", "SAVE_FAILED": "executor_error"}.get(spec.failure_injection["mode"], "success")
        self.process = subprocess.Popen([
            sys.executable, "-m", "src.acre.native_computer.fixture_app", "--title", self.window_title,
            "--state-file", str(state), "--scenario", scenario, "--variant", spec.setup["variant"] if spec.setup["variant"] in {"base", "shifted", "novel"} else "base",
        ], cwd=REPOSITORY)
        self.provider = RestrictedWin32Provider(["ACRE Native Fixture"])
        self._wait_for_window(self.window_title)
        self._wait_for_elements(self.window_title, {"street_input", "city_input", "postcode_input", "save_button", "status_text"})
        return {"ready": True, "window": self.window_title, "state_file": str(state)}

    def execute(self, spec: ExecutionSpec, action: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        runtime = NativeComputerRuntime(self.provider)
        trace = []
        for target, value in (("street_input", spec.action_arguments["street"]), ("city_input", spec.action_arguments["city"]), ("postcode_input", spec.action_arguments["postcode"])):
            prepared = runtime.prepare("SET_TEXT", self.window_title, target, {"value": value}, {target: value}, "REVERSIBLE")
            runtime.execute(prepared["id"])
            trace.append(runtime.verify(prepared["id"], settle_ms=50))
        click = runtime.prepare("CLICK", self.window_title, "save_button", expected_effect={"status_text": "saved"}, consequence="SIDE_EFFECT")
        runtime.execute(click["id"])
        trace.append(runtime.verify(click["id"], settle_ms=1000 if spec.failure_injection and spec.failure_injection["mode"] == "DELAYED_EFFECT" else 100))
        return {"dispatched": True, "trace": trace, "verified": False}

    def verify(self, spec: ExecutionSpec) -> Dict[str, Any]:
        state_path = _safe_path(spec.setup["relative_root"]) / "state.json"
        state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {}
        try:
            status = self.provider.read_element(self.window_title, "status_text")["value"]
        except (LookupError, RuntimeError):
            status = None
        criteria = {"state_file.street_matches": state.get("street") == spec.action_arguments["street"], "ui.status_saved": status == "saved"}
        return {"criteria": criteria, "observed": {"state": state, "status_text": status}, "provenance": "VERIFIED_CURRENT_RESULT"}


class NotepadAdapter(ApplicationAdapter):
    application = "notepad"

    def setup(self, spec: ExecutionSpec) -> Dict[str, Any]:
        self.reset(spec)
        root = _safe_path(spec.setup["relative_root"])
        path = root / spec.setup["filename"]
        path.write_text(spec.setup["initial_content"], encoding="utf-8")
        self.window_title = path.name
        self.process = subprocess.Popen(["notepad.exe", str(path)])
        self.provider = RestrictedWin32Provider([path.name])
        self._wait_for_window(path.name)
        return {"ready": True, "file": str(path), "window_prefix": path.name}

    def execute(self, spec: ExecutionSpec, action: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        window = self.provider.find_window(self.window_title)
        editor = next((element for element in window.elements if "edit" in element.role or "edit" in element.id), None)
        if editor is None:
            return {"dispatched": False, "error": "ACCESSIBILITY_EDITOR_NOT_EXPOSED", "verified": False}
        self.provider.set_text(self.window_title, editor.id, spec.action_arguments["content"])
        if not self._injected_no_effect(spec):
            self.provider.key_chord(self.window_title, [0x11, 0x53])
            time.sleep(0.2)
        return {"dispatched": True, "target": editor.id, "verified": False}

    def verify(self, spec: ExecutionSpec) -> Dict[str, Any]:
        path = _safe_path(spec.setup["relative_root"]) / spec.setup["filename"]
        actual = path.read_text(encoding="utf-8") if path.exists() else None
        return {"criteria": {"file.exists": path.exists(), "file.content_matches": actual == spec.action_arguments["content"]},
                "observed": {"exists": path.exists(), "content": actual}, "provenance": "VERIFIED_CURRENT_RESULT"}


class ExplorerAdapter(ApplicationAdapter):
    application = "explorer"

    def setup(self, spec: ExecutionSpec) -> Dict[str, Any]:
        self.reset(spec)
        root = _safe_path(spec.setup["relative_root"])
        (root / spec.setup["source_name"]).mkdir()
        self.window_title = root.name
        self.process = subprocess.Popen(["explorer.exe", str(root)])
        self.provider = RestrictedWin32Provider([root.name])
        self._wait_for_window(root.name)
        return {"ready": True, "directory": str(root), "window_prefix": root.name}

    def execute(self, spec: ExecutionSpec, action: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        if self._injected_no_effect(spec):
            return {"dispatched": True, "injected": "NO_EFFECT", "verified": False}
        self.provider.key_chord(self.window_title, [0x11, 0x41])
        self.provider.keypress(self.window_title, 0x71)
        self.provider.type_text(self.window_title, spec.action_arguments["destination_name"])
        self.provider.keypress(self.window_title, 0x0D)
        time.sleep(0.25)
        return {"dispatched": True, "verified": False}

    def verify(self, spec: ExecutionSpec) -> Dict[str, Any]:
        root = _safe_path(spec.setup["relative_root"])
        source = root / spec.action_arguments["source_name"]
        destination = root / spec.action_arguments["destination_name"]
        return {"criteria": {"destination.exists": destination.exists(), "source.absent": not source.exists()},
                "observed": {"source_exists": source.exists(), "destination_exists": destination.exists()}, "provenance": "VERIFIED_CURRENT_RESULT"}


class CalculatorAdapter(ApplicationAdapter):
    application = "calculator"

    def setup(self, spec: ExecutionSpec) -> Dict[str, Any]:
        self.reset(spec)
        self.window_title = "Calculator"
        self.process = subprocess.Popen(["calc.exe"])
        self.provider = RestrictedWin32Provider(["Calculator", "Rekenmachine"])
        try:
            self._wait_for_window("Calculator", timeout=5)
        except RuntimeError:
            self.window_title = "Rekenmachine"
            self._wait_for_window("Rekenmachine", timeout=5)
        return {"ready": True, "window_prefix": self.window_title,
                "known_limitation": "If the display is not exposed as child text, verification returns BLOCKED_ENVIRONMENT."}

    def execute(self, spec: ExecutionSpec, action: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        self.provider.keypress(self.window_title, 0x1B)
        if not self._injected_no_effect(spec):
            self.provider.type_text(self.window_title, spec.action_arguments["expression"])
            self.provider.keypress(self.window_title, 0x0D)
            time.sleep(0.15)
        return {"dispatched": True, "verified": False}

    def verify(self, spec: ExecutionSpec) -> Dict[str, Any]:
        expected = spec.expected_effects[0]["equals"]
        window = self.provider.find_window(self.window_title)
        texts = [element.text for element in window.elements if element.text]
        exposed = bool(texts)
        matched = any(text.strip() == expected or text.rstrip(" ").endswith(expected) for text in texts)
        return {"criteria": {"calculator.display_matches": matched}, "observed": {"expected": expected, "texts": texts},
                "provenance": "VERIFIED_CURRENT_RESULT", "blocked_environment": not exposed}


ADAPTERS = {
    "fixture_primary": lambda: FixtureAdapter("fixture_primary"),
    "fixture_secondary": lambda: FixtureAdapter("fixture_secondary"),
    "notepad": NotepadAdapter,
    "explorer": ExplorerAdapter,
    "calculator": CalculatorAdapter,
}


def resolve_adapter(application: str) -> ApplicationAdapter:
    return ADAPTERS[application]()

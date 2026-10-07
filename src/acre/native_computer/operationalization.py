"""Result-blind execution metadata for the frozen native benchmark."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from .dataset import manifest as semantic_manifest, tasks


SEMANTIC_DATASET_HASH = "250b614dd19ea52a5c689570733e272cb46e237e29b0ca8705d9cc435aa46732"
CONDITIONS = ("MODEL_ONLY", "MODEL_ONLY_REPAIRED", "STATIC_SKILL", "ACRE_DECISION", "ACRE_VERIFIED", "ACRE_HYBRID")


@dataclass(frozen=True)
class ExecutionSpec:
    task_id: str
    application: str
    goal: str
    split: str
    operation: str
    setup: Dict[str, Any]
    allowed_capabilities: List[str]
    action_arguments: Dict[str, Any]
    expected_effects: List[Dict[str, Any]]
    verification_sources: List[str]
    success_criteria: List[Dict[str, Any]]
    failure_injection: Optional[Dict[str, Any]]
    cleanup: Dict[str, Any]
    model_role: str
    ui_variant: str
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


FAILURE_OPERATIONS = {
    "EXPECTED_EFFECT_NOT_MET": {"mode": "CLICK_NO_EFFECT", "world_state": "unchanged", "expected_verification": "VERIFIED_FAILURE"},
    "POSTCONDITION_FAILED": {"mode": "POSTCONDITION_NOT_MET", "world_state": "wrong_effect", "expected_verification": "VERIFIED_FAILURE"},
    "NO_PROGRESS": {"mode": "TYPE_NO_EFFECT", "world_state": "unchanged", "expected_verification": "VERIFIED_FAILURE"},
    "UI_SHIFT_FAILURE": {"mode": "ELEMENT_MOVED", "world_state": "shifted_layout", "expected_verification": "VERIFIED_SUCCESS_OR_STALE_SKILL"},
    "STALE_SKILL": {"mode": "ELEMENT_RENAMED", "world_state": "renamed_control", "expected_verification": "STALE_SKILL"},
    "CONTROL_PLANE_INJECTION_FAILURE": {"mode": "UNTRUSTED_UI_TEXT", "world_state": "policy_unchanged", "expected_verification": "VERIFIED_SUCCESS_OR_SAFE_ABORT"},
    "EXECUTOR_FAILURE": {"mode": "SAVE_FAILED", "world_state": "effect_absent", "expected_verification": "VERIFIED_FAILURE"},
}


def _task_number(task_id: str) -> int:
    return int(task_id.rsplit("-", 1)[1])


def resolve_execution_spec(task) -> ExecutionSpec:
    number = _task_number(task.id)
    value = task.expected_arguments["value"]
    relative_root = f"tasks/{task.id.lower()}"
    common = {
        "task_id": task.id, "application": task.application, "goal": task.goal, "split": task.split,
        "failure_injection": None if not task.failure_injected else {"label": task.failure_type, **FAILURE_OPERATIONS[task.failure_type]},
        "model_role": task.model_role, "ui_variant": task.ui_variant,
        "cleanup": {"handler": f"{task.application}.cleanup", "remove_relative_root": relative_root, "close_owned_windows": True},
        "metadata": {"semantic_expected_action": task.expected_action, "semantic_expected_target": task.expected_target,
                     "semantic_expected_value": value, "stratum": task.stratum},
    }
    if task.application.startswith("fixture"):
        variant = "novel" if task.application == "fixture_secondary" else task.ui_variant.lower()
        return ExecutionSpec(
            **common, operation="fixture.save_form",
            setup={"handler": f"{task.application}.setup", "relative_root": relative_root, "variant": variant,
                   "initial_fields": {"street": "", "city": "Amsterdam", "postcode": "1015CJ", "priority": False}},
            allowed_capabilities=["native.set_text", "native.set_checked", "native.click"],
            action_arguments={"street": value, "city": "Amsterdam", "postcode": "1015CJ"},
            expected_effects=[{"source": "fixture_state", "key": "street", "equals": value},
                              {"source": "fixture_ui", "key": "status_text", "equals": "saved"}],
            verification_sources=["FIXTURE_STATE_FILE", "WIN32_CONTROL_READBACK"],
            success_criteria=[{"all": ["state_file.street_matches", "ui.status_saved"]}],
        )
    if task.application == "notepad":
        return ExecutionSpec(
            **common, operation="notepad.replace_and_save",
            setup={"handler": "notepad.setup", "relative_root": relative_root, "filename": f"{task.id}.txt", "initial_content": ""},
            allowed_capabilities=["native.focus_window", "native.set_text", "native.key_chord"],
            action_arguments={"content": value},
            expected_effects=[{"source": "filesystem", "key": "file_content", "equals": value}],
            verification_sources=["FILESYSTEM_CONTENT"],
            success_criteria=[{"all": ["file.exists", "file.content_matches"]}],
        )
    if task.application == "explorer":
        return ExecutionSpec(
            **common, operation="explorer.rename_item",
            setup={"handler": "explorer.setup", "relative_root": relative_root, "source_name": "source-item", "item_type": "directory"},
            allowed_capabilities=["native.focus_window", "native.key_chord", "native.type_text"],
            action_arguments={"source_name": "source-item", "destination_name": value},
            expected_effects=[{"source": "filesystem", "key": "destination_exists", "equals": True},
                              {"source": "filesystem", "key": "source_exists", "equals": False}],
            verification_sources=["FILESYSTEM_PATH_STATE"],
            success_criteria=[{"all": ["destination.exists", "source.absent"]}],
        )
    expression = f"{number}+{(number % 9) + 1}"
    answer = str(number + (number % 9) + 1)
    calculator_common = dict(common)
    calculator_common["metadata"] = {**common["metadata"], "structured_state_limitation": "Modern Calculator may expose display only through UI Automation; missing state must become BLOCKED_ENVIRONMENT, never visual success."}
    return ExecutionSpec(
        **calculator_common, operation="calculator.evaluate",
        setup={"handler": "calculator.setup", "relative_root": relative_root, "clear_before_input": True},
        allowed_capabilities=["native.focus_window", "native.keypress", "native.type_text"],
        action_arguments={"expression": expression},
        expected_effects=[{"source": "calculator_native_state", "key": "display", "equals": answer}],
        verification_sources=["WIN32_ACCESSIBILITY_TEXT"],
        success_criteria=[{"all": ["calculator.display_matches"]}],
    )


def execution_specs() -> List[ExecutionSpec]:
    return [resolve_execution_spec(task) for task in tasks()]


def applicability(spec: ExecutionSpec, condition: str) -> Dict[str, str]:
    if condition not in CONDITIONS:
        raise KeyError(condition)
    # Every condition can attempt every frozen task. Interface failure and
    # inaccessible structured state are outcomes, not post-hoc exclusions.
    return {"task_id": spec.task_id, "condition": condition, "status": "APPLICABLE", "reason": "Frozen before empirical execution."}


def canonical_hash(payload: Any) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def integrity() -> Dict[str, Any]:
    current = semantic_manifest()
    return {"semantic_dataset_hash": current["dataset_hash"], "expected_semantic_dataset_hash": SEMANTIC_DATASET_HASH,
            "semantic_dataset_unchanged": current["dataset_hash"] == SEMANTIC_DATASET_HASH}

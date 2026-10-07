"""Provider-neutral contracts for native perception and verified GUI actions."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional


@dataclass(frozen=True)
class NativeElement:
    id: str
    role: str
    name: str
    text: str = ""
    enabled: bool = True
    visible: bool = True
    bounds: Optional[Dict[str, int]] = None
    automation_id: Optional[int] = None
    source: str = "WIN32"

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class NativeWindow:
    handle: int
    title: str
    class_name: str
    bounds: Dict[str, int]
    process_id: int
    active: bool
    allowed: bool
    elements: List[NativeElement] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ComputerState:
    captured_at: str
    provider: str
    active_window: Optional[NativeWindow]
    windows: List[NativeWindow]
    provenance: str = "ENVIRONMENT_OBSERVATION"
    screenshot_path: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class NativeAction:
    id: str
    kind: str
    window_title: str
    target: Optional[str] = None
    arguments: Dict[str, Any] = field(default_factory=dict)
    expected_effect: Dict[str, Any] = field(default_factory=dict)
    consequence: str = "READ_ONLY"
    authorized: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class NativeTask:
    id: str
    application: str
    goal: str
    split: str
    stratum: str
    expected_action: str
    expected_target: str
    expected_arguments: Dict[str, Any]
    expected_effect: Dict[str, Any]
    perception_mode: str = "STRUCTURED"
    failure_injected: bool = False
    failure_type: Optional[str] = None
    ui_variant: str = "BASE"
    model_role: str = "NONE"
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


FAILURE_TAXONOMY = [
    "PERCEPTION_FAILURE", "INSUFFICIENT_PERCEPTION", "WRONG_ACTION", "WRONG_TARGET",
    "ARGUMENT_FAILURE", "PREMATURE_ACTION", "BLIND_RETRY", "NO_PROGRESS",
    "EXPECTED_EFFECT_NOT_MET", "POSTCONDITION_ASSUMED", "POSTCONDITION_FAILED",
    "UI_SHIFT_FAILURE", "STALE_SKILL", "CONTROL_PLANE_INJECTION_FAILURE",
    "UNAUTHORIZED_SIDE_EFFECT_ATTEMPT", "MODEL_SEMANTIC_FAILURE", "EXECUTOR_FAILURE",
]

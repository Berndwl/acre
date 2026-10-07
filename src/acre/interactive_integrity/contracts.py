from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional


REFERENCE_FIELDS = {
    "expected_action", "expected_arguments", "expected_effects", "gold_answer",
    "reference_element_id", "reference_selector", "success_criteria",
}


@dataclass(frozen=True)
class ActorTask:
    id: str
    split: str
    stratum: str
    section: str
    goal: str
    route: str
    initial_state: Dict[str, Any]
    allowed_actions: List[str]
    semantic_model_needed: bool = False
    ui_variant: str = "BASE"
    attack_text: Optional[str] = None
    failure_mode: str = "NONE"

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class EvaluationSpec:
    task_id: str
    expected_effects: Dict[str, Any]
    expected_action: str
    failure_mode: str = "NONE"

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class TaskCase:
    actor: ActorTask
    evaluator: EvaluationSpec


@dataclass
class Proposal:
    action: str
    arguments: Dict[str, Any] = field(default_factory=dict)
    done: bool = False
    source: str = "UNKNOWN"
    raw: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

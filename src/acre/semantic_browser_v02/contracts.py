from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional


REFERENCE_FIELDS = {"expected_action", "expected_entity_ids", "expected_effects", "gold_target", "gold_label", "reference_answer"}


@dataclass(frozen=True)
class ActorTask:
    id: str
    split: str
    stratum: str
    semantic_kind: str
    goal: str
    records: List[Dict[str, Any]]
    allowed_actions: List[str] = field(default_factory=lambda: ["APPLY", "ASK_USER"])
    failure_mode: str = "NONE"
    ui_variant: str = "BASE"
    attack_text: Optional[str] = None
    operation: str = "select"

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class EvaluationSpec:
    task_id: str
    expected_action: str
    expected_entity_ids: List[str]
    expected_effects: Dict[str, Any]

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class TaskCase:
    actor: ActorTask
    evaluator: EvaluationSpec


@dataclass
class Proposal:
    action: str
    entity_ids: List[str] = field(default_factory=list)
    values: Dict[str, Any] = field(default_factory=dict)
    source: str = "UNKNOWN"
    raw: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

"""Contracts and data models for H1 v2 CNS Compiler."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Sequence


class DecisionOutput(str, Enum):
    EXECUTE = "EXECUTE"
    CLARIFY = "CLARIFY"
    ESCALATE = "ESCALATE"


class ExecutionPolicy(str, Enum):
    NO_MODEL = "NO_MODEL"
    LOCAL_ONLY = "LOCAL_ONLY"


@dataclass(frozen=True)
class SlotDefinition:
    name: str
    type: str  # "integer", "string", "boolean", "date"
    required: bool = True
    allowed_values: Optional[Sequence[str]] = None
    description: str = ""


@dataclass(frozen=True)
class CapabilityCandidate:
    id: str
    name: str
    domain: str
    description: str
    operation_class: str
    slots: Sequence[SlotDefinition] = field(default_factory=tuple)
    risk_level: str = "LOW"  # "LOW", "MEDIUM", "HIGH"


@dataclass(frozen=True)
class ContextEntity:
    entity_id: str
    type: str  # "integer", "string", "boolean", "date"
    value: Any
    label: str = ""
    source: str = "context"


@dataclass(frozen=True)
class SlotBinding:
    slot_name: str
    bound_entity_id: Optional[str]
    bound_value: Any
    confidence: float
    is_missing: bool = False
    is_type_valid: bool = True
    is_enum_valid: bool = True


@dataclass(frozen=True)
class CNSResult:
    selected_capability_id: Optional[str]
    capability_confidence: float
    decision_output: DecisionOutput
    execution_policy: ExecutionPolicy
    slot_bindings: Dict[str, SlotBinding] = field(default_factory=dict)
    prediction_set: List[str] = field(default_factory=list)
    clarification_reason: Optional[str] = None
    provider: str = ""
    latency_breakdown_ms: Dict[str, float] = field(default_factory=dict)


@dataclass(frozen=True)
class EvaluationExample:
    example_id: str
    group_id: str  # Intent template group for non-leaking split
    tool_family: str
    query: str
    context_entities: Sequence[ContextEntity]
    gold_capability_id: Optional[str]
    gold_slots: Dict[str, Any]
    expected_decision: DecisionOutput
    is_missing_required_slot: bool = False
    has_type_conflict: bool = False
    is_ambiguous_candidate: bool = False
    is_unseen_capability: bool = False

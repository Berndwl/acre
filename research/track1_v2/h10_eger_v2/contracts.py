"""Data contracts and schemas for H10 v2 Active Clarification."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Set, Tuple


class ResolutionStatus(str, Enum):
    RESOLVED = "RESOLVED"
    BUDGET_EXCEEDED = "BUDGET_EXCEEDED"
    ABSTAINED_INCONSISTENCY = "ABSTAINED_INCONSISTENCY"
    PREMATURE_EXECUTION = "PREMATURE_EXECUTION"
    ABSTAINED_REFUSAL = "ABSTAINED_REFUSAL"


@dataclass(frozen=True)
class FieldDefinition:
    id: str
    label: str
    description: str
    cost: float = 1.0  # Cognitive effort to answer
    possible_values: Tuple[str, ...] = ()
    required_in_schemas: Tuple[str, ...] = ()


@dataclass(frozen=True)
class SchemaDefinition:
    id: str
    label: str
    task: str
    required_fields: Tuple[str, ...]
    optional_fields: Tuple[str, ...] = ()


@dataclass
class CandidateConfiguration:
    """A concrete joint configuration of schema and attribute values."""
    id: str
    schema_id: str
    field_values: Dict[str, str]
    # Feature vector for probability calibration (e.g. span length, similarity score, frequency)
    features: Dict[str, float] = field(default_factory=dict)
    # Calibrated probability assigned by learned model or uniform (explicitly declared)
    probability: float = 1.0
    weight_origin: str = "uniform"  # "uniform", "learned_calibrated"
    conformal_admissible: bool = True

    def matches(self, known_facts: Dict[str, str]) -> bool:
        for k, v in known_facts.items():
            if k == "schema_id":
                if self.schema_id != v:
                    return False
            else:
                if self.field_values.get(k) != v:
                    return False
        return True


@dataclass
class ClarificationTask:
    id: str
    domain: str
    session_id: str
    schema_family: str
    template_id: str
    description: str
    true_configuration: CandidateConfiguration
    candidate_configurations: List[CandidateConfiguration]
    fields: Dict[str, FieldDefinition]
    schemas: Dict[str, SchemaDefinition]
    schema_dependencies: Dict[str, List[str]] = field(default_factory=dict)
    known_initial_facts: Dict[str, str] = field(default_factory=dict)
    is_real_review_session: bool = False
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class QuestionAction:
    field_id: str
    question_text: str
    valid_options: List[str]
    cost: float


@dataclass
class StepRecord:
    turn: int
    question: QuestionAction
    user_response: Optional[str]
    remaining_candidates_before: int
    remaining_candidates_after: int
    is_irrelevant_to_true_schema: bool
    is_redundant: bool


@dataclass
class SimulationResult:
    task_id: str
    selector_name: str
    status: ResolutionStatus
    turns: int
    total_cost: float
    irrelevant_questions: int
    redundant_questions: int
    final_selected_config: Optional[CandidateConfiguration]
    is_correct: bool
    steps: List[StepRecord] = field(default_factory=list)

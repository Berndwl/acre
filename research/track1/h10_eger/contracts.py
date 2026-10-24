"""Data contracts and schemas for H10 Active Clarification (EGER)."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Set, Tuple


class ResolutionStatus(str, Enum):
    RESOLVED = "RESOLVED"
    BUDGET_EXCEEDED = "BUDGET_EXCEEDED"
    ABSTAINED_INCONSISTENCY = "ABSTAINED_INCONSISTENCY"
    PREMATURE_EXECUTION = "PREMATURE_EXECUTION"


@dataclass(frozen=True)
class FieldDefinition:
    id: str
    label: str
    description: str
    cost: float = 1.0  # Cognitive burden / effort to answer (e.g. 1.0 for simple enum, 2.5 for complex code)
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
    unnormalized_weight: float = 1.0  # e.g. likelihood or unnormalized probability from model
    conformal_admissible: bool = True  # whether it is within conformal prediction set C_lambda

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
    description: str
    true_configuration: CandidateConfiguration
    candidate_configurations: List[CandidateConfiguration]
    fields: Dict[str, FieldDefinition]
    schemas: Dict[str, SchemaDefinition]
    schema_dependencies: Dict[str, List[str]] = field(default_factory=dict)
    known_initial_facts: Dict[str, str] = field(default_factory=dict)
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

"""Data contracts and schemas for H4: Distribution- and Structure-Aware Schema Matching (DBSA).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Set, Tuple


class ColumnDataType(str, Enum):
    INTEGER = "INTEGER"
    FLOAT = "FLOAT"
    STRING = "STRING"
    DATETIME = "DATETIME"
    BOOLEAN = "BOOLEAN"
    CATEGORICAL = "CATEGORICAL"
    IDENTIFIER = "IDENTIFIER"


class PerturbationType(str, Enum):
    CLEAN_SYNONYMS = "CLEAN_SYNONYMS"
    OPAQUE_STRIPPED = "OPAQUE_STRIPPED"
    NOISY_ABBREVIATIONS = "NOISY_ABBREVIATIONS"
    STRUCTURAL_VARIATION = "STRUCTURAL_VARIATION"


@dataclass
class ColumnProfile:
    """Statistical and linguistic profile of a single column."""
    name: str
    table_name: str
    data_type: ColumnDataType
    total_count: int
    null_count: int
    null_ratio: float
    unique_count: int
    unique_ratio: float
    # Numeric distributions
    min_val: Optional[float] = None
    max_val: Optional[float] = None
    mean_val: Optional[float] = None
    std_val: Optional[float] = None
    quantiles: List[float] = field(default_factory=list)  # p10, p25, p50, p75, p90
    # Textual distributions
    avg_str_length: Optional[float] = None
    max_str_length: Optional[int] = None
    regex_pattern_matches: Dict[str, float] = field(default_factory=dict)
    frequent_tokens: List[str] = field(default_factory=list)
    sample_values: List[str] = field(default_factory=list)

    def to_serialized_descriptor(self, include_name: bool = True) -> str:
        """Serialize column to text descriptor for frozen embedding encoding."""
        parts = []
        if include_name:
            parts.append(f"Column: {self.name} (Table: {self.table_name})")
        parts.append(f"Type: {self.data_type.value}")
        if self.sample_values:
            samples_str = ", ".join(str(s) for s in self.sample_values[:5])
            parts.append(f"Samples: [{samples_str}]")
        if self.frequent_tokens:
            tokens_str = ", ".join(self.frequent_tokens[:5])
            parts.append(f"Tokens: [{tokens_str}]")
        return " | ".join(parts)


@dataclass
class ForeignKeyRelation:
    source_table: str
    source_column: str
    target_table: str
    target_column: str


@dataclass
class TableSchema:
    name: str
    domain: str
    columns: Dict[str, ColumnProfile] = field(default_factory=dict)
    foreign_keys: List[ForeignKeyRelation] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

    @property
    def column_names(self) -> List[str]:
        return list(self.columns.keys())


@dataclass
class ColumnMatchGroundTruth:
    source_table: str
    source_column: str
    target_table: str
    target_column: Optional[str]  # None indicates source column is unmatched in target
    match_type: str = "1-to-1"  # "1-to-1", "many-to-one", "unmatched"
    transformation_notes: Optional[str] = None


@dataclass
class SchemaMatchingProblem:
    problem_id: str
    domain: str
    perturbation: PerturbationType
    source_table: TableSchema
    target_table: TableSchema
    ground_truth: List[ColumnMatchGroundTruth]
    split: str  # "train", "dev", "test_in_domain", "test_out_of_domain"


@dataclass
class MatchPrediction:
    source_column: str
    target_column: Optional[str]  # None if predicted as UNMATCHED
    score: float
    top2_margin: float  # Difference between top-1 score and runner-up score
    candidate_scores: Dict[str, float] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ProblemEvaluationResult:
    problem_id: str
    domain: str
    perturbation: str
    split: str
    matcher_name: str
    precision: float
    recall: float
    f1: float
    top1_accuracy: float
    top3_accuracy: float
    mrr: float
    mean_margin_correct: float
    mean_margin_incorrect: float
    latency_ms: float
    total_source_columns: int
    matched_predictions: int
    ground_truth_matches: int
    true_positives: int
    false_positives: int
    false_negatives: int
    true_negatives_unmatched: int

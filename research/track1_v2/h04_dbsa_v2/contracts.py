"""Data contracts and schemas for H4 v2: Distribution- and Structure-Aware Schema Matching.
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
    DISTRIBUTION_SHIFT = "DISTRIBUTION_SHIFT"
    CONFUSING_TWINS = "CONFUSING_TWINS"
    STRUCTURAL_UNMATCHED = "STRUCTURAL_UNMATCHED"
    MANY_TO_ONE = "MANY_TO_ONE"


@dataclass
class ColumnProfile:
    """Statistical and linguistic profile computed strictly from raw data sample."""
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
    # Textual / character distributions
    avg_str_length: Optional[float] = None
    max_str_length: Optional[int] = None
    entropy: Optional[float] = None
    regex_pattern_matches: Dict[str, float] = field(default_factory=dict)
    frequent_tokens: List[str] = field(default_factory=list)
    sample_values: List[str] = field(default_factory=list)

    def to_serialized_descriptor(self, include_name: bool = True) -> str:
        parts = []
        if include_name:
            parts.append(f"Column: {self.name} (Table: {self.table_name})")
        parts.append(f"Type: {self.data_type.value}")
        if self.sample_values:
            samples_str = ", ".join(str(s) for s in self.sample_values[:5])
            parts.append(f"Values: [{samples_str}]")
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
    target_column: Optional[str]  # None if source column has no match (unmatched)
    match_type: str = "1-to-1"  # "1-to-1", "many-to-one", "unmatched"
    is_relationally_ambiguous: bool = False  # Pre-flagged relationally ambiguous case
    notes: Optional[str] = None


@dataclass
class SchemaMatchingProblem:
    problem_id: str
    domain: str
    perturbation: PerturbationType
    source_table: TableSchema
    target_table: TableSchema
    ground_truth: List[ColumnMatchGroundTruth]
    split: str  # "train", "dev", "test_in_domain", "test_out_of_domain"
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class MatchPrediction:
    source_column: str
    target_column: Optional[str]  # None if predicted UNMATCHED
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
    full_mapping_exact_match: bool  # True if 100% of column matches are correct
    top1_accuracy: float
    top3_accuracy: float
    mrr: float
    unmatched_precision: Optional[float]
    unmatched_recall: Optional[float]
    mean_margin_correct: float
    mean_margin_incorrect: float
    latency_feature_ms: float
    latency_embedding_ms: float
    latency_scoring_ms: float
    latency_assignment_ms: float
    total_latency_ms: float
    total_source_columns: int
    true_positives: int
    false_positives: int
    false_negatives: int
    true_negatives_unmatched: int
    false_positives_unmatched: int
    relationally_ambiguous_correct: int
    relationally_ambiguous_total: int

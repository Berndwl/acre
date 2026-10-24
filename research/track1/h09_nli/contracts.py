"""Data models and contracts for H09 Graph-NLI research track."""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple


class ComparisonLabel(str, Enum):
    ENTAILS = "ENTAILS"
    CONTRADICTS = "CONTRADICTS"
    TEMPORAL_UPDATE = "TEMPORAL_UPDATE"
    COMPLEMENTARY_UNIT = "COMPLEMENTARY_UNIT"


class CategoryType(str, Enum):
    NEGATION = "negation"
    CURRENCY = "currency"
    VAT = "vat"
    PACKAGING_UNITS = "packaging_units"
    TEMPORAL_VALIDITY = "temporal_validity"
    CONFLICTING_IDENTITY = "conflicting_identity"
    PARAPHRASE = "paraphrase"


@dataclass
class SourceFragment:
    doc_id: str
    quote: str
    timestamp: Optional[str] = None
    url: Optional[str] = None
    span: Optional[Tuple[int, int]] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class ConflictTestCase:
    id: str
    category: str
    attribute: str
    attribute_description: str
    entity: str
    claim_a: SourceFragment
    claim_b: SourceFragment
    ground_truth: ComparisonLabel
    explanation: str
    split: str = "test"  # "train", "dev", "test"

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["ground_truth"] = self.ground_truth.value
        return d

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> ConflictTestCase:
        claim_a = SourceFragment(**data["claim_a"])
        claim_b = SourceFragment(**data["claim_b"])
        return cls(
            id=data["id"],
            category=data["category"],
            attribute=data["attribute"],
            attribute_description=data["attribute_description"],
            entity=data["entity"],
            claim_a=claim_a,
            claim_b=claim_b,
            ground_truth=ComparisonLabel(data["ground_truth"]),
            explanation=data["explanation"],
            split=data.get("split", "test"),
        )


@dataclass
class ComparatorPrediction:
    predicted_label: ComparisonLabel
    confidence: float
    is_conflict: bool
    rationale: str
    latency_ms: float
    raw_details: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "predicted_label": self.predicted_label.value,
            "confidence": self.confidence,
            "is_conflict": self.is_conflict,
            "rationale": self.rationale,
            "latency_ms": round(self.latency_ms, 3),
            "raw_details": self.raw_details,
        }


@dataclass
class EvaluationMetrics:
    total_samples: int
    true_conflicts: int
    true_non_conflicts: int
    detected_conflicts: int
    missed_conflicts: int  # False negatives for CONTRADICTS
    false_alarms: int      # False positives for CONTRADICTS
    missed_conflict_rate: float  # FNR on conflicts
    false_alarm_rate: float      # FPR on non-conflicts
    accuracy_4class: float
    macro_f1_4class: float
    latency_p50_ms: float
    latency_p95_ms: float
    per_class_f1: Dict[str, float] = field(default_factory=dict)
    confusion_matrix: Dict[str, Dict[str, int]] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

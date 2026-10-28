"""Contracts, data models, and adjudication schemas for Track 1 H9 v2."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple


class ComparisonLabel(str, Enum):
    ENTAILS = "ENTAILS"
    CONTRADICTS = "CONTRADICTS"
    TEMPORAL_UPDATE = "TEMPORAL_UPDATE"
    COMPLEMENTARY_UNIT = "COMPLEMENTARY_UNIT"
    UNKNOWN = "UNKNOWN"


class CategoryType(str, Enum):
    NEGATION = "negation"
    CURRENCY = "currency"
    VAT = "vat"
    PACKAGING_UNITS = "packaging_units"
    TEMPORAL_VALIDITY = "temporal_validity"
    CONFLICTING_IDENTITY = "conflicting_identity"
    PARAPHRASE = "paraphrase"
    MODALITY_AND_SCOPE = "modality_and_scope"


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
class ConflictTestCaseV2:
    id: str
    category: str
    attribute: str
    attribute_description: str
    entity: str
    claim_a: SourceFragment
    claim_b: SourceFragment
    ground_truth: ComparisonLabel
    explanation: str
    adjudication_rule: str
    split: str = "test"  # "train", "dev", "test"
    template_family: str = "default"

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["ground_truth"] = self.ground_truth.value
        return d

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> ConflictTestCaseV2:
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
            adjudication_rule=data.get("adjudication_rule", "formal_adjudication_v2"),
            split=data.get("split", "test"),
            template_family=data.get("template_family", "default"),
        )


@dataclass
class ComparatorPredictionV2:
    predicted_label: ComparisonLabel
    confidence: float
    is_conflict: bool
    rationale: str
    latency_ms: float
    raw_details: Dict[str, Any] = field(default_factory=dict)
    model_id: str = "rule_based"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "predicted_label": self.predicted_label.value,
            "confidence": round(self.confidence, 4),
            "is_conflict": self.is_conflict,
            "rationale": self.rationale,
            "latency_ms": round(self.latency_ms, 3),
            "model_id": self.model_id,
            "raw_details": self.raw_details,
        }


@dataclass
class EvaluationMetricsV2:
    total_samples: int
    true_conflicts: int
    true_non_conflicts: int
    detected_conflicts: int
    missed_conflicts: int  # False negatives on CONTRADICTS
    false_alarms: int      # False positives on CONTRADICTS
    missed_conflict_rate: float
    false_alarm_rate: float
    accuracy_5class: float
    macro_f1_5class: float
    unknown_coverage: float
    latency_p50_ms: float
    latency_p95_ms: float
    per_class_f1: Dict[str, float] = field(default_factory=dict)
    per_class_precision: Dict[str, float] = field(default_factory=dict)
    per_class_recall: Dict[str, float] = field(default_factory=dict)
    confusion_matrix: Dict[str, Dict[str, int]] = field(default_factory=dict)
    bootstrap_macro_f1_ci95: Tuple[float, float] = (0.0, 0.0)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

"""ACRE Adapters: Visual - Domain & Semantic Contracts.

Defines 2D geometry containers, visual element primitives,
universal data type contracts, and governance extraction results.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple

from src.acre.core.statuses import EpistemicStatus


class UniversalPrimitiveType(str, Enum):
    """Universal primitive types across visual documents and websites."""
    CURRENCY = "currency"
    AREA = "area"
    RATING_CODE = "rating_code"
    COUNT = "count"
    YEAR = "year"
    ADDRESS = "address"
    DATE = "date"
    PERCENTAGE = "percentage"
    PHONE = "phone"
    FREE_TEXT = "free_text"


class VisualPolicyAction(str, Enum):
    """ACRE Decision Actions for extracted fields."""
    EXECUTE = "EXECUTE"
    CLARIFY = "CLARIFY"
    ESCALATE = "ESCALATE"


@dataclass
class BoundingBox:
    """2D Spatial bounding box with layout geometry utilities."""
    x: float
    y: float
    width: float
    height: float

    @property
    def left(self) -> float:
        return self.x

    @property
    def right(self) -> float:
        return self.x + self.width

    @property
    def top(self) -> float:
        return self.y

    @property
    def bottom(self) -> float:
        return self.y + self.height

    @property
    def center_x(self) -> float:
        return self.x + self.width / 2.0

    @property
    def center_y(self) -> float:
        return self.y + self.height / 2.0

    @property
    def area(self) -> float:
        return max(0.0, self.width) * max(0.0, self.height)

    def intersects(self, other: BoundingBox) -> bool:
        """Determines if two bounding boxes overlap."""
        return not (
            self.right < other.left
            or self.left > other.right
            or self.bottom < other.top
            or self.top > other.bottom
        )

    def euclidean_distance(self, other: BoundingBox) -> float:
        """Euclidean distance between bounding box centers."""
        dx = self.center_x - other.center_x
        dy = self.center_y - other.center_y
        return math.hypot(dx, dy)

    def orthogonal_edge_gaps(self, other: BoundingBox) -> Tuple[float, float]:
        """Orthogonal edge distances (delta_x, delta_y) between bounding boxes.
        Returns 0.0 along an axis when projections along that axis overlap.
        """
        dx = max(0.0, max(self.left, other.left) - min(self.right, other.right))
        dy = max(0.0, max(self.top, other.top) - min(self.bottom, other.bottom))
        return dx, dy

    def edge_distance(self, other: BoundingBox) -> float:
        """Scale- and width-invariant Euclidean distance between bounding box edges."""
        dx, dy = self.orthogonal_edge_gaps(other)
        return math.hypot(dx, dy)

    def reading_order_distance(self, other: BoundingBox, horizontal_weight: float = 1.0, vertical_weight: float = 2.0) -> float:
        """Calculates distance weighted by Western reading flow (top-to-bottom, left-to-right).
        Elements on the same horizontal row or directly below get favorable distance penalty.
        """
        dx = abs(self.center_x - other.center_x)
        dy = other.center_y - self.center_y  # positive if 'other' is below 'self'

        if dy < 0:
            # 'other' is above 'self' - unnatural reading order penalty
            dy_cost = abs(dy) * (vertical_weight * 1.5)
        else:
            dy_cost = dy * vertical_weight

        return math.hypot(dx * horizontal_weight, dy_cost)

    def to_dict(self) -> Dict[str, float]:
        return {
            "x": round(self.x, 2),
            "y": round(self.y, 2),
            "width": round(self.width, 2),
            "height": round(self.height, 2),
        }


@dataclass
class VisualElement:
    """Represents an atomic visual element extracted from DOM, OCR, or PDF."""
    id: str
    tag: str
    text: str
    bbox: BoundingBox
    attributes: Dict[str, Any] = field(default_factory=dict)
    depth: int = 0

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> VisualElement:
        bbox_data = data.get("bbox")
        if isinstance(bbox_data, dict):
            bbox = BoundingBox(
                x=float(bbox_data.get("x", 0)),
                y=float(bbox_data.get("y", 0)),
                width=float(bbox_data.get("width", 0)),
                height=float(bbox_data.get("height", 0)),
            )
        else:
            bbox = BoundingBox(
                x=float(data.get("x", 0)),
                y=float(data.get("y", 0)),
                width=float(data.get("width", 0)),
                height=float(data.get("height", 0)),
            )
        return cls(
            id=str(data.get("id", "")),
            tag=str(data.get("tag", "div")),
            text=str(data.get("text", "")).strip(),
            bbox=bbox,
            attributes=data.get("attributes", {}),
            depth=int(data.get("depth", 0)),
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "tag": self.tag,
            "text": self.text,
            "bbox": self.bbox.to_dict(),
            "attributes": self.attributes,
            "depth": self.depth,
        }


@dataclass
class TargetFieldContract:
    """Universal schema target specification."""
    field_name: str
    primitive_type: UniversalPrimitiveType
    instruction_prompt: str
    label_hints: List[str] = field(default_factory=list)
    description: str = ""
    required: bool = True
    execute_threshold: float = 0.60
    ambiguity_margin: float = 0.08


@dataclass
class VisualExtractionDecision:
    """Result of extraction for a single target field with ACRE governance metadata."""
    field_name: str
    value: str
    candidate_element_id: Optional[str]
    bbox: Optional[BoundingBox]
    confidence: float
    margin: float
    policy_action: VisualPolicyAction
    primitive_type: UniversalPrimitiveType
    epistemic_status: EpistemicStatus
    explanation: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "field_name": self.field_name,
            "value": self.value,
            "found": bool(self.candidate_element_id),
            "element_id": self.candidate_element_id,
            "candidate_element_id": self.candidate_element_id,
            "bbox": self.bbox.to_dict() if self.bbox else None,
            "confidence": round(self.confidence, 4),
            "margin": round(self.margin, 4),
            "decision_margin": round(self.margin, 4),
            "policy_action": self.policy_action.value,
            "primitive_type": self.primitive_type.value,
            "epistemic_status": self.epistemic_status.value,
            "explanation": self.explanation,
        }


@dataclass
class VisualExtractionReport:
    """Document-level extraction report across all fields in the schema."""
    document_uri: str
    fields: Dict[str, VisualExtractionDecision]
    total_elements: int
    execute_count: int
    clarify_count: int
    escalate_count: int

    @property
    def execution_rate(self) -> float:
        total = len(self.fields)
        return self.execute_count / max(1, total)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "document_uri": self.document_uri,
            "total_elements": self.total_elements,
            "summary": {
                "total_fields": len(self.fields),
                "execute": self.execute_count,
                "clarify": self.clarify_count,
                "escalate": self.escalate_count,
                "execution_rate": round(self.execution_rate, 4),
            },
            "fields": {k: v.to_dict() for k, v in self.fields.items()},
        }

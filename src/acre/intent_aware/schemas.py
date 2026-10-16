"""Typed Schemas and Contracts for Intent-Aware Generative UI in ACRE (Phase 2).

Defines rigorous dataclasses and contracts for:
- User Intents & Action Modes (explicit vs unspecified, preview vs commit)
- Structured Entities with provenance, spans, and ambiguity flags
- Component Schema Contracts (required/optional props, datatypes, validation)
- Bound Props with provenance tracking and conflict detection
- Extraction Results and Resolution States
"""

from __future__ import annotations

import enum
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple


class ActionMode(str, enum.Enum):
    UNSPECIFIED = "unspecified"
    VIEW = "view"
    PREVIEW = "preview"
    DRAFT = "draft"
    COMMIT = "commit"
    EDIT = "edit"
    DELETE = "delete"


class IntentCategory(str, enum.Enum):
    CALENDAR = "calendar"
    PRODUCTIVITY = "productivity"
    FINANCE = "finance"
    UTILITY = "utility"
    WEATHER = "weather"
    ANALYTICS = "analytics"
    SOCIAL = "social"
    ADVERSARIAL = "adversarial"
    NO_UI = "no_ui"


@dataclass
class EntityValue:
    """An extracted entity with exact span, normalized value, and provenance."""
    name: str
    entity_type: str
    raw_value: str
    normalized_value: Any
    confidence: float = 1.0
    span: Tuple[int, int] = (0, 0)
    provenance: str = "EXPLICIT_PROMPT"  # "EXPLICIT_PROMPT", "TEMPORAL_RESOLVED", "CONTEXT_INFERRED", "DEFAULT"
    is_ambiguous: bool = False
    ambiguity_candidates: List[Any] = field(default_factory=list)
    is_inferred: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "entity_type": self.entity_type,
            "raw_value": self.raw_value,
            "normalized_value": self.normalized_value,
            "confidence": round(self.confidence, 4),
            "span": list(self.span),
            "provenance": self.provenance,
            "is_ambiguous": self.is_ambiguous,
            "ambiguity_candidates": self.ambiguity_candidates,
            "is_inferred": self.is_inferred,
        }


@dataclass
class ComponentPropContract:
    """Formal contract definition for a single prop of a UI component."""
    name: str
    expected_type: str  # "str", "int", "float", "date", "time", "datetime", "list", "dict", "bool"
    required: bool = False
    default: Any = None
    description: str = ""
    allowed_values: Optional[List[Any]] = None
    validation_regex: Optional[str] = None

    def validate_value(self, val: Any) -> Tuple[bool, Optional[str]]:
        if val is None:
            if self.required:
                return False, f"Prop '{self.name}' is required but was None"
            return True, None

        if self.expected_type == "int":
            if not isinstance(val, int) or isinstance(val, bool):
                try:
                    int(val)
                except (ValueError, TypeError):
                    return False, f"Prop '{self.name}' expected int, got {type(val).__name__}"
        elif self.expected_type == "float":
            if not isinstance(val, (int, float)) or isinstance(val, bool):
                try:
                    float(val)
                except (ValueError, TypeError):
                    return False, f"Prop '{self.name}' expected float, got {type(val).__name__}"
        elif self.expected_type == "str":
            if not isinstance(val, str):
                return False, f"Prop '{self.name}' expected str, got {type(val).__name__}"
        elif self.expected_type == "list":
            if not isinstance(val, (list, tuple)):
                return False, f"Prop '{self.name}' expected list, got {type(val).__name__}"

        if self.allowed_values is not None and val not in self.allowed_values:
            return False, f"Value '{val}' not in allowed values for '{self.name}'"

        return True, None


@dataclass
class ComponentSchema:
    """Rich schema definition for UI components including intents and contracts."""
    id: str
    title: str
    category: str
    semantic_description: str
    supported_intents: List[str]
    supported_actions: List[ActionMode] = field(default_factory=lambda: [ActionMode.PREVIEW, ActionMode.VIEW])
    props: Dict[str, ComponentPropContract] = field(default_factory=dict)
    supports_partial_data: bool = True
    data_dependencies: List[str] = field(default_factory=list)
    validation_constraints: List[str] = field(default_factory=list)
    default_props: Dict[str, Any] = field(default_factory=dict)

    def get_required_props(self) -> List[str]:
        return [k for k, v in self.props.items() if v.required]

    def get_optional_props(self) -> List[str]:
        return [k for k, v in self.props.items() if not v.required]


@dataclass
class BoundProp:
    """A concrete prop value bound to a component with validation and provenance."""
    prop_name: str
    value: Any
    expected_type: str
    is_bound: bool
    is_required: bool
    is_default: bool
    is_unresolved: bool
    provenance: str
    confidence: float
    error_message: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "prop_name": self.prop_name,
            "value": self.value,
            "expected_type": self.expected_type,
            "is_bound": self.is_bound,
            "is_required": self.is_required,
            "is_default": self.is_default,
            "is_unresolved": self.is_unresolved,
            "provenance": self.provenance,
            "confidence": round(self.confidence, 4),
            "error_message": self.error_message,
        }


@dataclass
class IntentExtractionResult:
    """Complete structured intent and entity extraction outcome."""
    query: str
    primary_intent: str
    action: ActionMode
    confidence: float
    entities: Dict[str, EntityValue]
    unresolved_fields: List[str] = field(default_factory=list)
    conflicting_fields: List[str] = field(default_factory=list)
    ambiguity_detected: bool = False
    ambiguity_reason: Optional[str] = None
    extraction_method: str = "rule_based"
    latency_ms: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "query": self.query,
            "primary_intent": self.primary_intent,
            "action": self.action.value,
            "confidence": round(self.confidence, 4),
            "entities": {k: v.to_dict() for k, v in self.entities.items()},
            "unresolved_fields": self.unresolved_fields,
            "conflicting_fields": self.conflicting_fields,
            "ambiguity_detected": self.ambiguity_detected,
            "ambiguity_reason": self.ambiguity_reason,
            "extraction_method": self.extraction_method,
            "latency_ms": round(self.latency_ms, 3),
        }

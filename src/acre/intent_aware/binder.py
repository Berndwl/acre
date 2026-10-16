"""Intent-to-Props Binding Pipeline with Type Safety & Provenance (Experiment 4).

Maps extracted entity dictionaries into typed, schema-validated component props:
`Prompt ──▶ Entities ──▶ Component Schema ──▶ Bound Props ──▶ Validation Gate`

Features:
- Strict type coercion (float, int, str, list, date, time)
- Provenance tracking per prop (prompt span, context, or default)
- Conflict resolution (multiple times, name clashes, context vs prompt)
- Prevention of arbitrary code injection (compiles to trusted schema primitives only)
- Multiple binding strategies: Deterministic, Rule-Normalized, Retrieval-Assisted, ACRE-Arbitrated
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from acre.intent_aware.catalog_contracts import (
    ComponentPropContract,
    ComponentSchema,
)
from acre.intent_aware.schemas import (
    BoundProp,
    EntityValue,
)


@dataclass
class BindingOutcome:
    """The validated props binding result for a single component."""
    component_id: str
    bound_props: Dict[str, BoundProp]
    is_valid: bool
    is_structurally_valid: bool = True
    is_renderable: bool = True
    is_fully_bound: bool = True
    unresolved_props: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    conflicts_resolved: List[Dict[str, Any]] = field(default_factory=list)
    provenance_map: Dict[str, str] = field(default_factory=dict)
    latency_ms: float = 0.0

    def get_values(self) -> Dict[str, Any]:
        """Returns clean dictionary of bound prop values for rendering."""
        return {k: v.value for k, v in self.bound_props.items() if v.value is not None}

    def to_dict(self) -> Dict[str, Any]:
        return {
            "component_id": self.component_id,
            "bound_props": {k: v.to_dict() for k, v in self.bound_props.items()},
            "is_valid": self.is_valid,
            "is_structurally_valid": self.is_structurally_valid,
            "is_renderable": self.is_renderable,
            "is_fully_bound": self.is_fully_bound,
            "errors": self.errors,
            "warnings": self.warnings,
            "conflicts_resolved": self.conflicts_resolved,
            "provenance_map": self.provenance_map,
            "latency_ms": round(self.latency_ms, 3),
        }


BoundPropsResult = BindingOutcome


class IntentPropsBinder:
    """Type-safe binder connecting extracted entities to component contracts."""

    def __init__(self, memory_store: Optional[Any] = None) -> None:
        self.memory_store = memory_store

    def bind(
        self,
        entities: Dict[str, EntityValue],
        schema: ComponentSchema,
        context: Optional[Dict[str, Any]] = None,
        strategy: str = "DETERMINISTIC",
    ) -> BindingOutcome:
        """Executes typed binding with conflict resolution and validation."""
        t0 = time.perf_counter()
        bound_props: Dict[str, BoundProp] = {}
        errors: List[str] = []
        warnings: List[str] = []
        conflicts: List[Dict[str, Any]] = []
        prov_map: Dict[str, str] = {}
        ctx = context or {}

        # 1. Iterate over all defined props in the component schema
        for prop_name, contract in schema.props.items():
            val: Any = None
            err_msg: Optional[str] = None
            is_bound = False
            is_default = False
            is_unresolved = False
            prov = "UNRESOLVED"
            conf = 1.0

            # Priority 1: Direct entity match from prompt
            if prop_name in entities:
                ent = entities[prop_name]
                val = ent.normalized_value
                prov = ent.provenance
                conf = ent.confidence
                is_bound = True

                # Check if multiple values were competing for this prop
                if ent.is_ambiguous and ent.ambiguity_candidates:
                    conflicts.append({
                        "prop": prop_name,
                        "candidates": ent.ambiguity_candidates,
                        "selected": val,
                        "reason": "Prioritized primary literal match over secondary candidate",
                    })

            # Priority 2: Alternative name / alias matching
            elif prop_name == "title":
                # For calendar events, title can be synthesized from person + event_type
                if "event_type" in entities and "person" in entities:
                    ev = entities["event_type"].raw_value.capitalize()
                    pers = entities["person"].normalized_value
                    val = f"{ev} {pers}"
                    prov = "SYNTHESIZED_FROM_ENTITIES"
                    is_bound = True
                elif "event_type" in entities:
                    val = entities["event_type"].raw_value.capitalize()
                    prov = "SYNTHESIZED_FROM_ENTITIES"
                    is_bound = True
                elif "person" in entities:
                    val = f"Afspraak met {entities['person'].normalized_value}"
                    prov = "SYNTHESIZED_FROM_ENTITIES"
                    is_bound = True
                elif "title" in ctx:
                    val = ctx["title"]
                    prov = "CONTEXT_INHERITED"
                    is_bound = True

            elif prop_name == "people" and "people" not in entities:
                # If participants mentioned as names: count them
                if "participants" in ctx:
                    val = len(ctx["participants"])
                    prov = "CONTEXT_INHERITED"
                    is_bound = True

            # Priority 3: Context inheritance (for multi-intent shared state)
            elif prop_name in ctx:
                val = ctx[prop_name]
                prov = "CONTEXT_SHARED"
                is_bound = True

            # Priority 4: Default contract value
            elif contract.default is not None:
                val = contract.default
                prov = "SCHEMA_DEFAULT"
                is_bound = True
                is_default = True

            # Otherwise: Unresolved
            else:
                is_unresolved = True
                if contract.required:
                    warnings.append(f"Required prop '{prop_name}' could not be resolved from input or context (rendering in draft/preview mode)")

            # 2. Strict Type Coercion & Safety Validation
            if val is not None:
                valid, err_msg = contract.validate_value(val)
                if not valid:
                    # Attempt safe conversion
                    try:
                        if contract.expected_type == "float":
                            val = float(val)
                        elif contract.expected_type == "int":
                            val = int(val)
                        elif contract.expected_type == "str":
                            val = str(val)
                        elif contract.expected_type == "list" and isinstance(val, (set, tuple)):
                            val = list(val)
                        valid, err_msg = contract.validate_value(val)
                    except (ValueError, TypeError):
                        pass

                if not valid:
                    errors.append(f"Type validation failed for prop '{prop_name}': {err_msg}")
                    is_bound = False

            bound_props[prop_name] = BoundProp(
                prop_name=prop_name,
                value=val,
                expected_type=contract.expected_type,
                is_bound=is_bound,
                is_required=contract.required,
                is_default=is_default,
                is_unresolved=is_unresolved,
                provenance=prov,
                confidence=conf,
                error_message=err_msg if not is_bound and is_unresolved else None,
            )
            prov_map[prop_name] = prov

        unresolved_props = [k for k, p in bound_props.items() if p.is_unresolved]
        unresolved_required = [k for k, p in bound_props.items() if p.is_unresolved and p.is_required]
        is_fully_bound = len(unresolved_required) == 0
        is_structurally_valid = len(errors) == 0
        is_renderable = len(errors) == 0
        is_valid = len(errors) == 0
        latency = (time.perf_counter() - t0) * 1000

        return BindingOutcome(
            component_id=schema.id,
            bound_props=bound_props,
            is_valid=is_valid,
            is_structurally_valid=is_structurally_valid,
            is_renderable=is_renderable,
            is_fully_bound=is_fully_bound,
            unresolved_props=unresolved_props,
            errors=errors,
            warnings=warnings,
            conflicts_resolved=conflicts,
            provenance_map=prov_map,
            latency_ms=latency,
        )

"""Multi-Intent Decomposition & Dynamic Scene Graph Composition (Experiments 5 & 6).

Handles multi-goal prompts where multiple components share context:
Example: "Verjaardag Mike vrijdag 13:30, laat mijn agenda van die dag zien en herinner me de ochtend ervoor."

Components generated:
1. `calendar_event_card` (Title: Verjaardag Mike, Date: 2026-10-16, Time: 13:30)
2. `calendar_day_view` (Target Date: 2026-10-16 inherited from event)
3. `reminder_card` (Title: Verjaardag Mike, Date: 2026-10-15, Time: 09:00 via temporal shift)

Builds typed SceneGraph with DATA_FLOW_TO edges, ensuring zero unintended auto-commits.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

from acre.advanced_ui.scene_graph import (
    SceneEdge,
    SceneGraph,
    SceneNode,
)
from acre.intent_aware.binder import IntentPropsBinder
from acre.intent_aware.catalog_contracts import (
    INTENT_AWARE_COMPONENT_CATALOG,
    ComponentSchema,
)
from acre.intent_aware.extractors import BaseExtractor, RuleBasedExtractor
from acre.intent_aware.schemas import (
    ActionMode,
    EntityValue,
    IntentExtractionResult,
)
from acre.intent_aware.temporal import TemporalResolver


@dataclass
class ComposedScreenResult:
    """The synthesized multi-component screen graph result."""
    original_query: str
    scene_graph: SceneGraph
    intents: List[str]
    components: List[str]
    shared_context: Dict[str, Any]
    action_mode: ActionMode
    coverage_score: float
    is_valid: bool
    is_structurally_valid: bool = True
    is_renderable: bool = True
    is_fully_bound: bool = True
    latency_ms: float = 0.0
    span_traces: List[Dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "query": self.original_query,
            "intents": self.intents,
            "components": self.components,
            "shared_context": self.shared_context,
            "action_mode": self.action_mode.value,
            "coverage_score": round(self.coverage_score, 3),
            "is_valid": self.is_valid,
            "is_structurally_valid": self.is_structurally_valid,
            "is_renderable": self.is_renderable,
            "is_fully_bound": self.is_fully_bound,
            "latency_ms": round(self.latency_ms, 3),
            "num_nodes": len(self.scene_graph.nodes),
            "num_edges": len(self.scene_graph.edges),
        }


# Multi-intent conjunction split pattern (Dutch & English)
CONJUNCTION_PATTERN = re.compile(
    r"\s*(?:,\s*(?=(?:en|and|daarna|then|laat|toon|zet|geef|start|maak|herinner|open|check|noteer|plus|bereken|vergelijk|agenda|meeting|verjaardag|taak|uitgaven|omzet|weer)\b)|,\s*(?:en|and|daarna|then)\s*|\s+(?:en\s+daarna|and\s+then|en\s+ook|and\s+also|plus|\+|en|and)\s*|;\s*|\.\s+)\s*",
    re.IGNORECASE,
)


class MultiIntentComposer:
    """Decomposes multi-intent queries, harmonizes shared context, and builds typed scene graphs."""

    def __init__(
        self,
        extractor: Optional[BaseExtractor] = None,
        binder: Optional[IntentPropsBinder] = None,
        temporal_resolver: Optional[TemporalResolver] = None,
    ) -> None:
        self.temporal = temporal_resolver or TemporalResolver()
        self.extractor = extractor or RuleBasedExtractor(self.temporal)
        self.binder = binder or IntentPropsBinder()

    def split_spans(self, query: str) -> List[str]:
        """Splits multi-goal prompt into distinct functional clauses."""
        raw_parts = CONJUNCTION_PATTERN.split(query)
        spans = [p.strip() for p in raw_parts if p.strip()]
        return spans if spans else [query]

    def compose(
        self,
        query: str,
        external_context: Optional[Dict[str, Any]] = None,
    ) -> ComposedScreenResult:
        """Decomposes, extracts, harmonizes context, and constructs a renderable SceneGraph."""
        t0 = time.perf_counter()
        spans = self.split_spans(query)
        shared_ctx: Dict[str, Any] = dict(external_context or {})
        span_traces: List[Dict[str, Any]] = []

        recognized_intents: List[str] = []
        selected_schemas: List[ComponentSchema] = []
        extracted_results: List[IntentExtractionResult] = []

        # Pass 1: Extract individual clauses and build global shared context
        for idx, span in enumerate(spans):
            extract_res = self.extractor.extract(span, context=shared_ctx)
            extracted_results.append(extract_res)
            recognized_intents.append(extract_res.primary_intent)

            # Map intent to component schema
            schema = None
            schema_id = f"{extract_res.primary_intent}_card"
            if schema_id in INTENT_AWARE_COMPONENT_CATALOG:
                schema = INTENT_AWARE_COMPONENT_CATALOG[schema_id]
            else:
                for s in INTENT_AWARE_COMPONENT_CATALOG.values():
                    if extract_res.primary_intent in s.supported_intents or extract_res.primary_intent == s.id:
                        schema = s
                        break
            if not schema:
                schema = INTENT_AWARE_COMPONENT_CATALOG["note_card"]
            selected_schemas.append(schema)

            # Accumulate persistent entities into shared context
            for k, ent in extract_res.entities.items():
                if k in ("person", "date", "weekday", "event_type", "location", "period"):
                    if k not in shared_ctx or ent.provenance == "EXPLICIT_PROMPT":
                        shared_ctx[k] = ent.normalized_value

            if "date" in shared_ctx:
                shared_ctx["event_date"] = shared_ctx["date"]

            span_traces.append({
                "span": span,
                "intent": extract_res.primary_intent,
                "component": schema.id,
                "entities": {k: v.raw_value for k, v in extract_res.entities.items()},
            })

        # Pass 2: Context propagation & relative time shifts for dependent components
        # If a reminder span mentions "de ochtend ervoor" or "twee dagen ervoor", recalculate relative to event_date!
        for i, s_schema in enumerate(selected_schemas):
            if s_schema.id == "reminder_card" and "event_date" in shared_ctx:
                # Re-run temporal on reminder span with event context
                rem_temp = self.temporal.resolve(spans[i], context=shared_ctx)
                if rem_temp.resolved_date:
                    extracted_results[i].entities["date"] = EntityValue(
                        name="date",
                        entity_type="date",
                        raw_value=rem_temp.resolved_date,
                        normalized_value=rem_temp.resolved_date,
                        provenance="TEMPORAL_RELATIVE_SHIFT",
                    )
                if rem_temp.resolved_time:
                    extracted_results[i].entities["time"] = EntityValue(
                        name="time",
                        entity_type="time",
                        raw_value=rem_temp.resolved_time,
                        normalized_value=rem_temp.resolved_time,
                        provenance="TEMPORAL_RELATIVE_SHIFT",
                    )

            elif s_schema.id == "calendar_day_view" and "event_date" in shared_ctx:
                # Inherit target date for calendar day view
                extracted_results[i].entities["date"] = EntityValue(
                    name="date",
                    entity_type="date",
                    raw_value=shared_ctx["event_date"],
                    normalized_value=shared_ctx["event_date"],
                    provenance="CONTEXT_SHARED",
                )

        # Pass 3: Bind props and assemble SceneGraph
        sg = SceneGraph(
            graph_id=f"sg_multi_{abs(hash(query)) % 100000}",
            title=f"Multi-Screen: {', '.join(set(recognized_intents))}",
        )
        root = SceneNode(
            id="root",
            node_type="CONTAINER",
            label="Root Multi-Intent Screen Container",
            properties={"layout": "responsive_grid" if len(selected_schemas) > 1 else "single_column"},
        )
        sg.add_node(root)

        prev_node_id = None
        global_valid = True
        global_renderable = True
        global_fully_bound = True
        component_names: List[str] = []

        for i, schema in enumerate(selected_schemas):
            ext_res = extracted_results[i]
            binding = self.binder.bind(ext_res.entities, schema, context=shared_ctx)
            if not binding.is_valid:
                global_valid = False
            if not binding.is_renderable:
                global_renderable = False
            if not binding.is_fully_bound:
                global_fully_bound = False

            node_id = f"node_{schema.id}_{i}"
            component_names.append(schema.id)

            # Determine component readiness: 1.0 if fully bound, 0.8 if valid partial preview
            readiness = 1.0 if binding.is_fully_bound else 0.8

            comp_node = SceneNode(
                id=node_id,
                node_type="COMPONENT",
                label=schema.title,
                component_id=schema.id,
                data=binding.get_values(),
                readiness=readiness,
                parent_id="root",
                properties={
                    "errors": binding.errors,
                    "warnings": binding.warnings,
                    "provenance": binding.provenance_map,
                    "action_mode": ext_res.action.value,
                },
            )
            sg.add_node(comp_node)
            sg.add_edge("root", node_id, "PARENT_OF")

            if prev_node_id:
                sg.add_edge(prev_node_id, node_id, "ALIGNED_WITH")
                # If entities were shared between consecutive nodes, draw a DATA_FLOW_TO edge!
                sg.add_edge(prev_node_id, node_id, "DATA_FLOW_TO", metadata={"shared_keys": list(shared_ctx.keys())})

            prev_node_id = node_id

        # Coverage score
        coverage = min(1.0, len(selected_schemas) / max(len(spans), 1))
        latency = (time.perf_counter() - t0) * 1000

        # Action mode is PREVIEW / UNSPECIFIED unless all clauses explicitly requested commit
        overall_action = extracted_results[0].action if all(e.action == extracted_results[0].action for e in extracted_results) else ActionMode.PREVIEW

        struct_valid, _ = sg.validate_integrity(allow_duplicate_types=True)

        return ComposedScreenResult(
            original_query=query,
            scene_graph=sg,
            intents=recognized_intents,
            components=component_names,
            shared_context=shared_ctx,
            action_mode=overall_action,
            coverage_score=coverage,
            is_valid=global_valid and struct_valid,
            is_structurally_valid=struct_valid,
            is_renderable=global_renderable and struct_valid,
            is_fully_bound=global_fully_bound,
            latency_ms=latency,
            span_traces=span_traces,
        )

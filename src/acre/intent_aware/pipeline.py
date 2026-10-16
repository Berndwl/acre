"""Adaptive Intent-Aware Pipeline Selection (Experiment 10).

Routes requests dynamically across:
1. Fast Path: retrieval + deterministic extraction + props binding (< 60 ms)
2. Intermediate Path: retrieval + multi-intent decomposition + component composition (< 120 ms)
3. Complex Path: ACRE planning + candidate search + repair (< 200 ms)
4. Fallback Path: generative/structured LLM extraction or fallback when structured parsing fails

Quantifies the percentage of queries processed completely without LLM calls (Zero-LLM Fast Path).
"""

from __future__ import annotations

import enum
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from acre.advanced_ui.scene_graph import SceneGraph, SceneNode
from acre.intent_aware.arbitration_repair import IntentAwareArbitrator, RepairResult
from acre.intent_aware.binder import BoundPropsResult, IntentPropsBinder
from acre.intent_aware.catalog_contracts import (
    INTENT_AWARE_COMPONENT_CATALOG,
    ComponentSchema,
    SchemaGuidedRetriever,
)
from acre.intent_aware.composition import ComposedScreenResult, MultiIntentComposer
from acre.intent_aware.extractors import (
    BaseExtractor,
    ConstrainedLlmExtractor,
    HybridAdaptiveExtractor,
    RuleBasedExtractor,
)
from acre.intent_aware.schemas import (
    ActionMode,
    EntityValue,
    IntentExtractionResult,
)
from acre.intent_aware.temporal import TemporalResolver
from acre.intent_aware.world_model import UIWorldModel


class PipelineRoute(str, enum.Enum):
    FAST = "fast_path"
    INTERMEDIATE = "intermediate_path"
    COMPLEX = "complex_path"
    FALLBACK = "fallback_path"


class RoutePolicy(str, enum.Enum):
    ADAPTIVE = "adaptive"
    ALWAYS_FAST = "always_fast"
    ALWAYS_INTERMEDIATE = "always_intermediate"
    ALWAYS_COMPLEX = "always_complex"
    ALWAYS_FALLBACK = "always_fallback"


@dataclass
class PipelineResult:
    """Unified result from the end-to-end intent-aware generative UI pipeline."""
    query: str
    route_taken: PipelineRoute
    scene_graph: SceneGraph
    primary_intent: str
    action_mode: ActionMode
    components: List[str]
    bound_props: Dict[str, Any]
    unresolved_fields: List[str]
    is_valid: bool
    is_structurally_valid: bool = True
    is_renderable: bool = True
    is_fully_bound: bool = True
    requires_user_clarification: bool = False
    clarification_prompt: Optional[str] = None
    llm_calls_count: int = 0
    latencies: Dict[str, float] = field(default_factory=dict)  # breakdown in ms
    total_latency_ms: float = 0.0
    audit_trail: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "query": self.query,
            "route_taken": self.route_taken.value,
            "primary_intent": self.primary_intent,
            "action_mode": self.action_mode.value,
            "components": self.components,
            "bound_props": self.bound_props,
            "unresolved_fields": self.unresolved_fields,
            "is_valid": self.is_valid,
            "is_structurally_valid": self.is_structurally_valid,
            "is_renderable": self.is_renderable,
            "is_fully_bound": self.is_fully_bound,
            "requires_user_clarification": self.requires_user_clarification,
            "clarification_prompt": self.clarification_prompt,
            "llm_calls_count": self.llm_calls_count,
            "latencies": {k: round(v, 3) for k, v in self.latencies.items()},
            "total_latency_ms": round(self.total_latency_ms, 3),
            "num_nodes": len(self.scene_graph.nodes),
            "audit_trail": self.audit_trail,
        }


class AdaptiveIntentPipeline:
    """End-to-end adaptive intent-aware generative UI pipeline orchestrator."""

    def __init__(
        self,
        temporal_resolver: Optional[TemporalResolver] = None,
        retriever: Optional[SchemaGuidedRetriever] = None,
        extractor: Optional[BaseExtractor] = None,
        binder: Optional[IntentPropsBinder] = None,
        composer: Optional[MultiIntentComposer] = None,
        arbitrator: Optional[IntentAwareArbitrator] = None,
        world_model: Optional[UIWorldModel] = None,
        llm_fallback: Optional[ConstrainedLlmExtractor] = None,
        route_policy: RoutePolicy = RoutePolicy.ADAPTIVE,
        fast_path_retrieval: str = "lexical",
    ) -> None:
        self.temporal = temporal_resolver or TemporalResolver()
        self.retriever = retriever or SchemaGuidedRetriever()
        self.extractor = extractor or RuleBasedExtractor(self.temporal)
        self.binder = binder or IntentPropsBinder()
        self.composer = composer or MultiIntentComposer(self.extractor, self.binder, self.temporal)
        self.arbitrator = arbitrator or IntentAwareArbitrator(self.retriever, self.binder)
        self.world_model = world_model or UIWorldModel()
        self.llm_fallback = llm_fallback or ConstrainedLlmExtractor()
        self.route_policy = route_policy
        self.fast_path_retrieval = fast_path_retrieval

    def determine_route(self, query: str, spans: List[str]) -> PipelineRoute:
        """Determines the processing route based on query characteristics and routing policy."""
        if self.route_policy == RoutePolicy.ALWAYS_FAST:
            return PipelineRoute.FAST
        if self.route_policy == RoutePolicy.ALWAYS_INTERMEDIATE:
            return PipelineRoute.INTERMEDIATE
        if self.route_policy == RoutePolicy.ALWAYS_COMPLEX:
            return PipelineRoute.COMPLEX
        if self.route_policy == RoutePolicy.ALWAYS_FALLBACK:
            return PipelineRoute.FALLBACK

        # Adaptive routing logic:
        # 1. Multi-intent conjunctions -> Intermediate or Complex
        if len(spans) > 1:
            return PipelineRoute.INTERMEDIATE

        # 2. Check for keywords suggesting ambiguity or complex analytics
        lower = query.lower()
        ambiguity_markers = ["misschien", "ofwel", "of anders", "misschien morgen", "conflicterend", "twijfel"]
        if any(m in lower for m in ambiguity_markers):
            return PipelineRoute.COMPLEX

        # 3. Check for OOD or conversational queries that might trigger fallback
        conversational_markers = ["wie ben je", "hallo", "bedankt", "vertel een mop", "how are you", "what is your name"]
        if any(lower.strip() == m or lower.startswith(m) for m in conversational_markers):
            return PipelineRoute.FALLBACK

        # Default to Fast Path
        return PipelineRoute.FAST

    def execute(
        self,
        query: str,
        context: Optional[Dict[str, Any]] = None,
        force_route: Optional[PipelineRoute] = None,
        force_neural_retrieval: bool = False,
    ) -> PipelineResult:
        """Processes a natural language prompt and returns a complete, typed UI result."""
        t_start = time.perf_counter()
        latencies: Dict[str, float] = {}
        audit: List[str] = []
        llm_calls = 0

        # Step 1: Decomposition check
        t0 = time.perf_counter()
        spans = self.composer.split_spans(query)
        latencies["decomposition_ms"] = (time.perf_counter() - t0) * 1000

        route = force_route or self.determine_route(query, spans)
        audit.append(f"Route selected: {route.value} (spans={len(spans)})")

        if route == PipelineRoute.FAST:
            # === FAST PATH ===
            # Retrieval + Deterministic Extraction + Props Binding
            t0 = time.perf_counter()
            ext_res = self.extractor.extract(query, context=context)
            latencies["extraction_ms"] = (time.perf_counter() - t0) * 1000
            audit.append(f"Fast extraction: intent={ext_res.primary_intent}, entities={list(ext_res.entities.keys())}")

            # Retrieve top component schema
            t0 = time.perf_counter()
            if self.fast_path_retrieval == "neural" or force_neural_retrieval:
                retrieval_res = self.retriever.retrieve(query, top_k=1)
                schema = retrieval_res[0][0] if retrieval_res else INTENT_AWARE_COMPONENT_CATALOG.get("note_card")
                latencies["vector_retrieval_ms"] = (time.perf_counter() - t0) * 1000
                latencies["retrieval_ms"] = latencies["vector_retrieval_ms"]
            else:
                schema_id = f"{ext_res.primary_intent}_card"
                schema = INTENT_AWARE_COMPONENT_CATALOG.get(schema_id)
                if not schema:
                    schema = INTENT_AWARE_COMPONENT_CATALOG.get(ext_res.primary_intent)
                if not schema:
                    # Fallback to note card
                    schema = INTENT_AWARE_COMPONENT_CATALOG.get("note_card")
                latencies["lexical_dispatch_ms"] = (time.perf_counter() - t0) * 1000
                latencies["retrieval_ms"] = latencies["lexical_dispatch_ms"]

            # Deterministic Props Binding
            t0 = time.perf_counter()
            binding = self.binder.bind(ext_res.entities, schema, context=context)
            latencies["binding_ms"] = (time.perf_counter() - t0) * 1000

            # Build single-node SceneGraph with root container
            sg = SceneGraph(
                graph_id=f"sg_fast_{abs(hash(query)) % 100000}",
                title=schema.title,
            )
            root_node = SceneNode(
                id="root",
                node_type="CONTAINER",
                label=f"Screen: {schema.title}",
            )
            sg.add_node(root_node)
            node = SceneNode(
                id=f"node_{schema.id}",
                node_type="COMPONENT",
                label=schema.title,
                component_id=schema.id,
                data=binding.get_values(),
                readiness=1.0 if binding.is_valid else 0.7,
                parent_id="root",
                properties={
                    "action_mode": ext_res.action.value,
                    "provenance": binding.provenance_map,
                    "errors": binding.errors,
                    "warnings": binding.warnings,
                },
            )
            sg.add_node(node)
            sg.add_edge("root", node.id, "PARENT_OF")

            total_lat = (time.perf_counter() - t_start) * 1000
            return PipelineResult(
                query=query,
                route_taken=route,
                scene_graph=sg,
                primary_intent=ext_res.primary_intent,
                action_mode=ext_res.action,
                components=[schema.id],
                bound_props=binding.get_values(),
                unresolved_fields=ext_res.unresolved_fields + binding.unresolved_props,
                is_valid=binding.is_valid,
                is_structurally_valid=binding.is_structurally_valid,
                is_renderable=binding.is_renderable,
                is_fully_bound=binding.is_fully_bound,
                requires_user_clarification=len(ext_res.conflicting_fields) > 0,
                clarification_prompt=None,
                llm_calls_count=0,
                latencies=latencies,
                total_latency_ms=total_lat,
                audit_trail=audit,
            )

        elif route == PipelineRoute.INTERMEDIATE:
            # === INTERMEDIATE PATH (< 120 ms) ===
            # Multi-intent decomposition + cross-component context sharing + scene graph composition
            t0 = time.perf_counter()
            comp_res = self.composer.compose(query, external_context=context)
            latencies["composition_ms"] = (time.perf_counter() - t0) * 1000
            audit.append(f"Intermediate composition: {len(comp_res.components)} components, intents={comp_res.intents}")

            # Check if any component requires arbitration
            needs_arbitration = not comp_res.is_valid or any("error" in n.properties for n in comp_res.scene_graph.nodes.values() if n.properties.get("errors"))
            if needs_arbitration:
                audit.append("Validation warning in intermediate composition; escalating to repair pass.")
                t0 = time.perf_counter()
                repaired = self.arbitrator.repair(comp_res.scene_graph)
                latencies["repair_ms"] = (time.perf_counter() - t0) * 1000
                final_sg = repaired.repaired_graph
                is_valid = repaired.is_valid
                is_struct = repaired.is_structurally_valid
                is_rend = repaired.is_renderable
                is_bound = repaired.is_fully_bound
            else:
                final_sg = comp_res.scene_graph
                is_valid = comp_res.is_valid
                is_struct = comp_res.is_structurally_valid
                is_rend = comp_res.is_renderable
                is_bound = comp_res.is_fully_bound

            total_lat = (time.perf_counter() - t_start) * 1000
            first_node_data = next((n.data for n in final_sg.nodes.values() if n.data), {})

            return PipelineResult(
                query=query,
                route_taken=route,
                scene_graph=final_sg,
                primary_intent=comp_res.intents[0] if comp_res.intents else "multi_intent",
                action_mode=comp_res.action_mode,
                components=comp_res.components,
                bound_props=first_node_data,
                unresolved_fields=[],
                is_valid=is_valid,
                is_structurally_valid=is_struct,
                is_renderable=is_rend,
                is_fully_bound=is_bound,
                requires_user_clarification=False,
                clarification_prompt=None,
                llm_calls_count=0,
                latencies=latencies,
                total_latency_ms=total_lat,
                audit_trail=audit,
            )

        elif route == PipelineRoute.COMPLEX:
            # === COMPLEX PATH (< 200 ms) ===
            # Multi-candidate retrieval + margin arbitration + repair + world model counterfactual check
            t0 = time.perf_counter()
            ext_res = self.extractor.extract(query, context=context)
            latencies["extraction_ms"] = (time.perf_counter() - t0) * 1000

            t0 = time.perf_counter()
            arb_res = self.arbitrator.arbitrate(query, ext_res)
            latencies["arbitration_ms"] = (time.perf_counter() - t0) * 1000
            audit.append(f"Complex arbitration: selected={arb_res.selected_component.id if arb_res.selected_component else 'None'}, margin={arb_res.margin}")

            if arb_res.requires_clarification:
                audit.append(f"Ambiguity threshold exceeded: {arb_res.clarification_question}")

            schema = arb_res.selected_component or INTENT_AWARE_COMPONENT_CATALOG["note_card"]
            binding = self.binder.bind(ext_res.entities, schema, context=context)

            # Build initial scene graph with root container
            sg = SceneGraph(
                graph_id=f"sg_complex_{abs(hash(query)) % 100000}",
                title=schema.title,
            )
            root_node = SceneNode(
                id="root",
                node_type="CONTAINER",
                label=f"Screen: {schema.title}",
            )
            sg.add_node(root_node)
            node = SceneNode(
                id=f"node_{schema.id}",
                node_type="COMPONENT",
                label=schema.title,
                component_id=schema.id,
                data=binding.get_values(),
                readiness=1.0 if binding.is_fully_bound else 0.7,
                parent_id="root",
                properties={"action_mode": ext_res.action.value},
            )
            sg.add_node(node)
            sg.add_edge("root", node.id, "PARENT_OF")

            # Run repair pass
            t0 = time.perf_counter()
            rep_res = self.arbitrator.repair(sg)
            latencies["repair_ms"] = (time.perf_counter() - t0) * 1000

            # World model counterfactual evaluation
            t0 = time.perf_counter()
            cand_branches = [
                {"branch_id": "b1_selected", "components": [schema.id], "intent_coverage": 1.0},
                {"branch_id": "b2_generic", "components": ["note_card"], "intent_coverage": 0.5},
            ]
            counterfactuals = self.world_model.evaluate_counterfactuals(
                query, cand_branches, unresolved_fields=ext_res.unresolved_fields
            )
            latencies["world_model_ms"] = (time.perf_counter() - t0) * 1000
            audit.append(f"World model evaluated {len(counterfactuals)} branches; top={counterfactuals[0].branch_id}")

            total_lat = (time.perf_counter() - t_start) * 1000
            return PipelineResult(
                query=query,
                route_taken=route,
                scene_graph=rep_res.repaired_graph,
                primary_intent=ext_res.primary_intent,
                action_mode=ext_res.action,
                components=[schema.id],
                bound_props=binding.get_values(),
                unresolved_fields=ext_res.unresolved_fields,
                is_valid=rep_res.is_valid,
                is_structurally_valid=rep_res.is_structurally_valid,
                is_renderable=rep_res.is_renderable,
                is_fully_bound=rep_res.is_fully_bound,
                requires_user_clarification=arb_res.requires_clarification or rep_res.requires_clarification,
                clarification_prompt=arb_res.clarification_question or rep_res.clarification_prompt,
                llm_calls_count=0,
                latencies=latencies,
                total_latency_ms=total_lat,
                audit_trail=audit,
            )

        else:
            # === FALLBACK PATH (LLM / Structured Generative) ===
            t0 = time.perf_counter()
            ext_res = self.llm_fallback.extract(query, context=context)
            llm_calls = 1
            latencies["llm_extraction_ms"] = (time.perf_counter() - t0) * 1000
            audit.append(f"Fallback LLM extraction: intent={ext_res.primary_intent}")

            schema = INTENT_AWARE_COMPONENT_CATALOG.get(f"{ext_res.primary_intent}_card")
            if not schema:
                schema = INTENT_AWARE_COMPONENT_CATALOG.get(ext_res.primary_intent)
            if not schema:
                schema = INTENT_AWARE_COMPONENT_CATALOG["note_card"]

            binding = self.binder.bind(ext_res.entities, schema, context=context)
            sg = SceneGraph(
                graph_id=f"sg_fallback_{abs(hash(query)) % 100000}",
                title=schema.title,
            )
            node = SceneNode(
                id=f"node_{schema.id}",
                node_type="COMPONENT",
                label=schema.title,
                component_id=schema.id,
                data=binding.get_values(),
                readiness=0.8,
                properties={"action_mode": ext_res.action.value},
            )
            sg.add_node(node)

            total_lat = (time.perf_counter() - t_start) * 1000
            return PipelineResult(
                query=query,
                route_taken=route,
                scene_graph=sg,
                primary_intent=ext_res.primary_intent,
                action_mode=ext_res.action,
                components=[schema.id],
                bound_props=binding.get_values(),
                unresolved_fields=ext_res.unresolved_fields,
                is_valid=binding.is_valid,
                is_structurally_valid=binding.is_structurally_valid,
                is_renderable=binding.is_renderable,
                is_fully_bound=binding.is_fully_bound,
                requires_user_clarification=ext_res.ambiguity_detected,
                clarification_prompt=ext_res.ambiguity_reason,
                llm_calls_count=llm_calls,
                latencies=latencies,
                total_latency_ms=total_lat,
                audit_trail=audit,
            )

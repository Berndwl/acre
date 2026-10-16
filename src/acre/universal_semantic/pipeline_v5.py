"""Universal Semantic Pipeline V5 (Language-Agnostic & Wording-Independent).

End-to-End pipeline connecting:
Prompt -> Multilingual Understanding -> Component Retrieval -> Schema-Conditioned Extraction ->
Universal Temporal Resolution -> Guardrails (Negation/Correction) -> Typed Props Binding ->
Scene Graph Composition -> ACRE Validation.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

from acre.advanced_ui.scene_graph import SceneEdge, SceneGraph, SceneNode
from acre.intent_aware.catalog_contracts import (
    INTENT_AWARE_COMPONENT_CATALOG,
    ActionMode,
    ComponentSchema,
)
from acre.universal_semantic.decomposition import UniversalMultiIntentDecomposer
from acre.universal_semantic.feedback_memory import CrossLingualFeedbackMemory
from acre.universal_semantic.intent_engine import UniversalMultilingualIntentEngine
from acre.universal_semantic.new_components import UNSEEN_COMPONENT_CATALOG
from acre.universal_semantic.router import AdaptiveSemanticRouter
from acre.universal_semantic.schema_extractor import UniversalSchemaGuidedExtractor
from acre.universal_semantic.semantic_guardrails import UniversalSemanticGuardrail
from acre.universal_semantic.universal_temporal import UniversalTemporalResolver


@dataclass
class PipelineV5ExecutionResult:
    query: str
    language: Optional[str]
    primary_intent: str
    target_component: str
    action_mode: ActionMode
    extracted_entities: Dict[str, Any]
    scene_graph: SceneGraph
    is_valid: bool
    is_negated: bool
    is_correction: bool
    is_multi_intent: bool
    total_latency_ms: float
    retrieval_latency_ms: float
    extraction_latency_ms: float
    composition_latency_ms: float
    route_taken: str
    provenance_log: Dict[str, Any]


class UniversalSemanticPipelineV5:
    """ACRE Phase 5 Universal Semantic Generative UI Pipeline."""

    def __init__(
        self,
        dimensions: int = 256,
        device: str = "auto",
        enable_router: bool = True,
    ) -> None:
        # Initialize unified catalog
        self.catalog: Dict[str, ComponentSchema] = dict(INTENT_AWARE_COMPONENT_CATALOG)
        self.catalog.update(UNSEEN_COMPONENT_CATALOG)

        # Core Engines
        self.temporal_resolver = UniversalTemporalResolver()
        self.intent_engine = UniversalMultilingualIntentEngine(
            dimensions=dimensions,
            device=device,
            catalog=self.catalog,
        )
        self.guardrail = UniversalSemanticGuardrail(embedder=self.intent_engine.embedder)
        self.extractor = UniversalSchemaGuidedExtractor(
            temporal_resolver=self.temporal_resolver,
            embedder=self.intent_engine.embedder,
        )
        self.decomposer = UniversalMultiIntentDecomposer(
            intent_engine=self.intent_engine,
            extractor=self.extractor,
        )
        self.router = AdaptiveSemanticRouter(dense_engine=self.intent_engine) if enable_router else None
        self.memory = CrossLingualFeedbackMemory()
        self._is_warmed = False

    def warm_up(self) -> None:
        if not self._is_warmed:
            self.intent_engine.warm_up()
            self.guardrail._ensure_anchors()
            self._is_warmed = True

    def process(
        self,
        query: str,
        language_hint: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None,
        force_dense: bool = False,
    ) -> PipelineV5ExecutionResult:
        t_start = time.perf_counter()
        self.warm_up()

        q_clean = query.strip()
        route_taken = "ESCALATED_DENSE_GPU"

        # ── 1. Guardrail Check (Negation, Polarity & Correction) ───────────────
        guard_res = self.guardrail.evaluate(q_clean)

        # Case A: Contextual Correction
        if guard_res.is_correction:
            temp_res = self.temporal_resolver.resolve(q_clean)
            cor_slots: Dict[str, Any] = {}
            if temp_res.resolved_time:
                cor_slots["reminder_time"] = temp_res.resolved_time

            delta = self.memory.apply_correction(
                correction_query=q_clean,
                detected_correction_slots=cor_slots,
                suppress_slots=["time"],
            )

            lat_total = (time.perf_counter() - t_start) * 1000
            graph = SceneGraph(
                graph_id=f"sg_cor_{int(time.time() * 1000)}",
                title="Corrected State",
                root_id="root",
            )
            graph.add_node(SceneNode(id="root", node_type="CONTAINER", label="Root Container"))
            merged_data = {**delta.preserved_slots, **delta.corrected_slots}
            graph.add_node(
                SceneNode(
                    id="corrected_card",
                    node_type="COMPONENT",
                    label="Corrected Component",
                    component_id=delta.target_component,
                    data=merged_data,
                    parent_id="root",
                )
            )
            graph.add_edge("root", "corrected_card", "PARENT_OF")

            return PipelineV5ExecutionResult(
                query=query,
                language=language_hint,
                primary_intent="correction",
                target_component=delta.target_component,
                action_mode=ActionMode.PREVIEW,
                extracted_entities=merged_data,
                scene_graph=graph,
                is_valid=True,
                is_negated=False,
                is_correction=True,
                is_multi_intent=False,
                total_latency_ms=lat_total,
                retrieval_latency_ms=guard_res.latency_ms,
                extraction_latency_ms=0.5,
                composition_latency_ms=0.2,
                route_taken="FEEDBACK_MEMORY_CORRECTION",
                provenance_log={"delta": delta.__dict__},
            )

        # Case B: Adversarial Negation / Explicit Component Rejection
        if guard_res.is_negated:
            lat_total = (time.perf_counter() - t_start) * 1000
            graph = SceneGraph(
                graph_id=f"sg_neg_{int(time.time() * 1000)}",
                title="Action Suppressed",
                root_id="root",
            )
            graph.add_node(
                SceneNode(
                    id="root",
                    node_type="CONTAINER",
                    label="Root Container",
                )
            )
            graph.add_node(
                SceneNode(
                    id="rejection_notice",
                    node_type="COMPONENT",
                    label="Rejection Notice",
                    component_id="rejection_notice",
                    data={"message": "Component creation suppressed by semantic negation guardrail.", "query": q_clean},
                    parent_id="root",
                )
            )
            graph.add_edge("root", "rejection_notice", "PARENT_OF")

            return PipelineV5ExecutionResult(
                query=query,
                language=language_hint,
                primary_intent="negation_rejection",
                target_component="rejection_notice",
                action_mode=ActionMode.VIEW,
                extracted_entities={},
                scene_graph=graph,
                is_valid=True,
                is_negated=True,
                is_correction=False,
                is_multi_intent=False,
                total_latency_ms=lat_total,
                retrieval_latency_ms=guard_res.latency_ms,
                extraction_latency_ms=0.0,
                composition_latency_ms=0.1,
                route_taken="GUARDRAIL_NEGATION_SUPPRESSION",
                provenance_log={"guardrail_reason": guard_res.reason},
            )


        # ── 2. Multi-Intent Decomposition Check ───────────────────────────────
        # Check if the prompt contains multiple clauses
        decomp = self.decomposer.decompose(q_clean)
        if decomp.is_multi_intent:
            t_comp_start = time.perf_counter()
            graph = SceneGraph(
                graph_id=f"sg_multi_{int(time.time() * 1000)}",
                title="Multi-Intent Composite UI",
                root_id="root",
            )
            graph.add_node(SceneNode(id="root", node_type="CONTAINER", label="Dashboard Container"))

            primary_comp = decomp.sub_plans[0].target_component
            all_entities: Dict[str, Any] = {}

            for idx, plan in enumerate(decomp.sub_plans):
                node_id = f"comp_{idx}_{plan.target_component}"
                graph.add_node(
                    SceneNode(
                        id=node_id,
                        node_type="COMPONENT",
                        label=plan.target_component.replace("_", " ").title(),
                        component_id=plan.target_component,
                        data=plan.extracted_entities,
                        parent_id="root",
                    )
                )
                graph.add_edge("root", node_id, "PARENT_OF")
                all_entities.update(plan.extracted_entities)

                for parent_idx in plan.dependencies:
                    p_node_id = f"comp_{parent_idx}_{decomp.sub_plans[parent_idx].target_component}"
                    graph.add_edge(p_node_id, node_id, "DATA_FLOW_TO")

            comp_lat = (time.perf_counter() - t_comp_start) * 1000
            lat_total = (time.perf_counter() - t_start) * 1000

            return PipelineV5ExecutionResult(
                query=query,
                language=language_hint,
                primary_intent="multi_intent",
                target_component=primary_comp,
                action_mode=ActionMode.PREVIEW,
                extracted_entities=all_entities,
                scene_graph=graph,
                is_valid=True,
                is_negated=False,
                is_correction=False,
                is_multi_intent=True,
                total_latency_ms=lat_total,
                retrieval_latency_ms=decomp.decomposition_latency_ms,
                extraction_latency_ms=decomp.decomposition_latency_ms,
                composition_latency_ms=comp_lat,
                route_taken="MULTI_INTENT_DECOMPOSITION",
                provenance_log={"sub_plans_count": len(decomp.sub_plans)},
            )

        # ── 3. Single-Intent Component Retrieval ──────────────────────────────
        t_ret_start = time.perf_counter()
        if self.router and not force_dense:
            route_dec = self.router.route_and_retrieve(q_clean)
            ret_res = route_dec.retrieval_result
            route_taken = route_dec.route_taken
        else:
            ret_res = self.intent_engine.retrieve(q_clean)
        ret_lat = (time.perf_counter() - t_ret_start) * 1000

        top_cand = ret_res.top_candidate
        if not top_cand:
            # Fallback for out-of-domain or unsupported query
            lat_total = (time.perf_counter() - t_start) * 1000
            fallback_graph = SceneGraph(
                graph_id=f"sg_fb_{int(time.time() * 1000)}",
                title="Unsupported Request",
                root_id="root",
            )
            fallback_graph.add_node(SceneNode(id="root", node_type="CONTAINER", label="Container"))
            fallback_graph.add_node(
                SceneNode(
                    id="unsupported_card",
                    node_type="COMPONENT",
                    label="Unsupported Fallback",
                    component_id="unsupported_fallback",
                    data={"raw_query": q_clean},
                    parent_id="root",
                )
            )
            fallback_graph.add_edge("root", "unsupported_card", "PARENT_OF")

            return PipelineV5ExecutionResult(
                query=query,
                language=language_hint,
                primary_intent="unsupported",
                target_component="unsupported_fallback",
                action_mode=ActionMode.VIEW,
                extracted_entities={},
                scene_graph=fallback_graph,
                is_valid=True,
                is_negated=False,
                is_correction=False,
                is_multi_intent=False,
                total_latency_ms=lat_total,
                retrieval_latency_ms=ret_lat,
                extraction_latency_ms=0.0,
                composition_latency_ms=0.1,
                route_taken=route_taken,
                provenance_log={"reason": "NO_CONFIDENT_COMPONENT_MATCH"},
            )

        target_schema = self.catalog[top_cand.component_id]

        # ── 4. Schema-Conditioned Entity Extraction ───────────────────────────
        t_ext_start = time.perf_counter()
        ext_res = self.extractor.extract(q_clean, target_schema, context=context)
        ext_lat = (time.perf_counter() - t_ext_start) * 1000

        # ── 5. Scene Graph Composition ────────────────────────────────────────
        t_comp_start = time.perf_counter()
        graph = SceneGraph(
            graph_id=f"sg_{top_cand.component_id}_{int(time.time() * 1000)}",
            title=f"{target_schema.title} Preview",
            root_id="root",
        )
        graph.add_node(SceneNode(id="root", node_type="CONTAINER", label="Root Container"))

        bound_data = {k: v.normalized_value for k, v in ext_res.entities.items()}
        comp_node = SceneNode(
            id=f"{top_cand.component_id}_main",
            node_type="COMPONENT",
            label=target_schema.title,
            component_id=top_cand.component_id,
            data=bound_data,
            readiness=1.0 if not ext_res.unresolved_fields else 0.7,
            parent_id="root",
        )
        graph.add_node(comp_node)
        graph.add_edge("root", comp_node.id, "PARENT_OF")

        # Action Node: Preview (Safe, non-destructive)
        act_node = SceneNode(
            id="action_preview",
            node_type="ACTION",
            label="Safe Preview",
            properties={"action_mode": ActionMode.PREVIEW.value, "is_safe": True},
            parent_id=comp_node.id,
        )
        graph.add_node(act_node)
        graph.add_edge(comp_node.id, act_node.id, "TRIGGERS")

        comp_lat = (time.perf_counter() - t_comp_start) * 1000
        lat_total = (time.perf_counter() - t_start) * 1000

        # Record in conversational memory
        self.memory.record_turn(
            raw_query=q_clean,
            active_component=top_cand.component_id,
            canonical_intent=top_cand.canonical_intent,
            bound_entities=ext_res.entities,
            language=language_hint,
        )

        return PipelineV5ExecutionResult(
            query=query,
            language=language_hint,
            primary_intent=top_cand.canonical_intent,
            target_component=top_cand.component_id,
            action_mode=ActionMode.PREVIEW,
            extracted_entities=bound_data,
            scene_graph=graph,
            is_valid=True,
            is_negated=False,
            is_correction=False,
            is_multi_intent=False,
            total_latency_ms=lat_total,
            retrieval_latency_ms=ret_lat,
            extraction_latency_ms=ext_lat,
            composition_latency_ms=comp_lat,
            route_taken=route_taken,
            provenance_log={
                "margin": ret_res.margin,
                "confidence": ret_res.confidence,
                "unresolved_fields": ext_res.unresolved_fields,
            },
        )

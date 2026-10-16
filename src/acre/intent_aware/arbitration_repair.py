"""ACRE Arbitration, Uncertainty Escalation & Local Graph Repair (Experiment 7).

Evaluates confidence margins, enforces schema contracts, detects unresolvable ambiguities,
and applies atomic graph repairs while distinguishing auto-repairable issues from missing user input.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from acre.advanced_ui.scene_graph import (
    SceneEdge,
    SceneGraph,
    SceneNode,
)
from acre.advanced_ui.search_repair import (
    RepairAction,
    SceneGraphRepairEngine,
    SceneGraphRepairOperators,
)
from acre.intent_aware.catalog_contracts import (
    INTENT_AWARE_COMPONENT_CATALOG,
    ComponentSchema,
    SchemaGuidedRetriever,
)
from acre.intent_aware.schemas import (
    ComponentPropContract,
    EntityValue,
    IntentExtractionResult,
)


@dataclass
class ArbitrationDecision:
    """Outcome of component-level confidence arbitration."""
    selected_component: Optional[ComponentSchema]
    margin: float
    confidence: float
    requires_clarification: bool = False
    clarification_question: Optional[str] = None
    candidate_ranking: List[Tuple[str, float]] = field(default_factory=list)
    latency_ms: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "selected_component": self.selected_component.id if self.selected_component else None,
            "margin": round(self.margin, 3),
            "confidence": round(self.confidence, 3),
            "requires_clarification": self.requires_clarification,
            "clarification_question": self.clarification_question,
            "candidate_ranking": [(cid, round(s, 3)) for cid, s in self.candidate_ranking],
            "latency_ms": round(self.latency_ms, 3),
        }


@dataclass
class RepairResult:
    """Outcome of local scene graph repair operations."""
    repaired_graph: SceneGraph
    is_valid: bool
    is_structurally_valid: bool = True
    is_renderable: bool = True
    is_fully_bound: bool = True
    applied_repairs: List[str] = field(default_factory=list)
    unresolved_slots: List[str] = field(default_factory=list)
    requires_clarification: bool = False
    clarification_prompt: Optional[str] = None
    latency_ms: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "is_valid": self.is_valid,
            "is_structurally_valid": self.is_structurally_valid,
            "is_renderable": self.is_renderable,
            "is_fully_bound": self.is_fully_bound,
            "applied_repairs": self.applied_repairs,
            "unresolved_slots": self.unresolved_slots,
            "requires_clarification": self.requires_clarification,
            "clarification_prompt": self.clarification_prompt,
            "latency_ms": round(self.latency_ms, 3),
            "num_nodes": len(self.repaired_graph.nodes),
            "num_edges": len(self.repaired_graph.edges),
        }


@dataclass
class ArbitrationRepairOutcome:
    """Combined outcome for arbitration and repair."""
    is_valid: bool
    needs_escalation: bool
    escalation_reason: Optional[str]
    repaired_scene_graph: SceneGraph
    is_structurally_valid: bool = True
    is_renderable: bool = True
    is_fully_bound: bool = True
    applied_repairs: List[str] = field(default_factory=list)
    clarification_prompt: Optional[str] = None
    is_auto_repaired: bool = False
    latency_ms: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "is_valid": self.is_valid,
            "is_structurally_valid": self.is_structurally_valid,
            "is_renderable": self.is_renderable,
            "is_fully_bound": self.is_fully_bound,
            "needs_escalation": self.needs_escalation,
            "escalation_reason": self.escalation_reason,
            "applied_repairs": self.applied_repairs,
            "clarification_prompt": self.clarification_prompt,
            "is_auto_repaired": self.is_auto_repaired,
            "latency_ms": round(self.latency_ms, 3),
        }


class IntentAwareArbitrator:
    """Formal verification gate and repair controller for intent-aware scene graphs."""

    def __init__(
        self,
        retriever: Optional[SchemaGuidedRetriever] = None,
        binder: Optional[Any] = None,
        confidence_margin_threshold: float = 0.12,
        commit_threshold: float = 0.65,
    ) -> None:
        self.retriever = retriever or SchemaGuidedRetriever()
        self.binder = binder
        self.confidence_margin_threshold = confidence_margin_threshold
        self.commit_threshold = commit_threshold
        self.repair_engine = SceneGraphRepairEngine()

    def arbitrate(
        self,
        query: str,
        extraction_result: IntentExtractionResult,
        top_k: int = 3,
    ) -> ArbitrationDecision:
        """Arbitrates between candidate components, enforcing confidence margins."""
        t0 = time.perf_counter()
        retrieval_candidates = self.retriever.retrieve(query, top_k=top_k)

        if not retrieval_candidates:
            fallback = INTENT_AWARE_COMPONENT_CATALOG.get("note_card")
            lat = (time.perf_counter() - t0) * 1000
            return ArbitrationDecision(
                selected_component=fallback,
                margin=1.0,
                confidence=0.5,
                requires_clarification=True,
                clarification_question="Geen passend component gevonden. Wil je een notitie maken?",
                latency_ms=lat,
            )

        top1_schema, top1_score = retrieval_candidates[0]
        margin = 1.0
        if len(retrieval_candidates) > 1:
            margin = top1_score - retrieval_candidates[1][1]

        requires_clar = False
        clar_q = None

        # Check margin conflict
        if len(retrieval_candidates) > 1 and margin < self.confidence_margin_threshold:
            cand1 = top1_schema.title
            cand2 = retrieval_candidates[1][0].title
            requires_clar = True
            clar_q = f"Bedoel je {cand1} of {cand2}?"

        # Check explicit extraction ambiguity
        if extraction_result.ambiguity_detected:
            requires_clar = True
            clar_q = extraction_result.ambiguity_reason or clar_q

        lat = (time.perf_counter() - t0) * 1000
        return ArbitrationDecision(
            selected_component=top1_schema,
            margin=margin,
            confidence=top1_score,
            requires_clarification=requires_clar,
            clarification_question=clar_q,
            candidate_ranking=[(c.id, s) for c, s in retrieval_candidates],
            latency_ms=lat,
        )

    def repair(self, scene_graph: SceneGraph) -> RepairResult:
        """Applies deterministic graph repair operators to heal missing slots or layout conflicts."""
        t0 = time.perf_counter()
        sg = scene_graph.clone()
        applied: List[str] = []
        unresolved: List[str] = []
        requires_clar = False
        clar_prompt = None

        # 0. Ensure root container node exists and orphan components are attached
        if sg.root_id not in sg.nodes:
            root_node = SceneNode(id=sg.root_id, node_type="CONTAINER", label="Root Container")
            sg.add_node(root_node)
            for c in sg.get_components():
                if not c.parent_id or c.parent_id not in sg.nodes:
                    c.parent_id = sg.root_id
                    sg.add_edge(sg.root_id, c.id, "PARENT_OF")
            applied.append(f"Synthesized missing root container '{sg.root_id}'")

        # 1. Remove duplicate component IDs
        comp_counts: Dict[str, List[str]] = {}
        for nid, node in list(sg.nodes.items()):
            if node.node_type == "COMPONENT" and node.component_id:
                comp_counts.setdefault(node.component_id, []).append(nid)

        for cid, nids in comp_counts.items():
            if len(nids) > 1:
                for dup_id in nids[1:]:
                    SceneGraphRepairOperators.remove_duplicate(sg, dup_id)
                    applied.append(f"Removed duplicate component '{cid}' (node {dup_id})")

        # 2. Check and repair missing required props
        for nid, node in list(sg.nodes.items()):
            if node.node_type == "COMPONENT" and node.component_id:
                schema = INTENT_AWARE_COMPONENT_CATALOG.get(node.component_id)
                if not schema:
                    continue

                for req_prop in schema.get_required_props():
                    val = node.data.get(req_prop)
                    if val is None or val == "":
                        if req_prop == "title" and "person" in node.data:
                            node.data["title"] = f"Afspraak met {node.data['person']}"
                            applied.append(f"Auto-synthesized missing title from person on {node.component_id}")
                        elif req_prop == "title" and "event_type" in node.data:
                            node.data["title"] = str(node.data["event_type"]).capitalize()
                            applied.append(f"Auto-synthesized missing title from event_type on {node.component_id}")
                        elif req_prop == "title":
                            node.data["title"] = f"Nieuwe {schema.title}"
                            node.readiness = 0.8
                            applied.append(f"Set placeholder title for {node.component_id}")
                        elif req_prop == "date" and "weekday" in node.data:
                            node.readiness = 0.8
                            applied.append(f"Marked {node.component_id} as partial date readiness")
                        else:
                            unresolved.append(f"{node.component_id}.{req_prop}")
                            requires_clar = True
                            if not clar_prompt:
                                clar_prompt = f"Vul het ontbrekende veld '{req_prop}' in voor {schema.title}."

        # 3. Ensure DATA_FLOW_TO edge if multiple components share context
        comps = sg.get_components()
        if len(comps) > 1:
            if "date" in comps[0].data and "date" in comps[1].data:
                existing_flows = [e for e in sg.edges if e.edge_type == "DATA_FLOW_TO"]
                if not existing_flows:
                    sg.add_edge(comps[0].id, comps[1].id, "DATA_FLOW_TO", metadata={"shared_field": "date"})
                    applied.append(f"Constructed missing DATA_FLOW_TO edge: {comps[0].id} -> {comps[1].id}")

        valid, _ = sg.validate_integrity()
        lat = (time.perf_counter() - t0) * 1000

        is_struct = valid
        is_rend = valid and len(sg.nodes) > 0
        is_bound = len(unresolved) == 0

        return RepairResult(
            repaired_graph=sg,
            is_valid=valid,
            is_structurally_valid=is_struct,
            is_renderable=is_rend,
            is_fully_bound=is_bound,
            applied_repairs=applied,
            unresolved_slots=unresolved,
            requires_clarification=requires_clar,
            clarification_prompt=clar_prompt,
            latency_ms=lat,
        )

    def arbitrate_and_repair(
        self,
        scene_graph: SceneGraph,
        retrieval_margin: float = 0.25,
        user_query: str = "",
    ) -> ArbitrationRepairOutcome:
        """Combined arbitration and repair check for backwards compatibility."""
        t0 = time.perf_counter()
        rep_res = self.repair(scene_graph)

        needs_escalation = rep_res.requires_clarification
        escalation_reason = rep_res.clarification_prompt

        if retrieval_margin < self.confidence_margin_threshold:
            needs_escalation = True
            escalation_reason = f"Retrieval margin ({retrieval_margin:.3f}) below certainty threshold ({self.confidence_margin_threshold})"

        lat = (time.perf_counter() - t0) * 1000

        return ArbitrationRepairOutcome(
            is_valid=rep_res.is_valid,
            needs_escalation=needs_escalation,
            escalation_reason=escalation_reason,
            repaired_scene_graph=rep_res.repaired_graph,
            is_structurally_valid=rep_res.is_structurally_valid,
            is_renderable=rep_res.is_renderable,
            is_fully_bound=rep_res.is_fully_bound,
            applied_repairs=rep_res.applied_repairs,
            clarification_prompt=rep_res.clarification_prompt,
            is_auto_repaired=len(rep_res.applied_repairs) > 0,
            latency_ms=lat,
        )

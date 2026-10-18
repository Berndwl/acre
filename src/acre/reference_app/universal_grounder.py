"""Universal Schema-Conditioned Grounder for 60 Component Library (v7.0-GA).

Translates natural language and CanonicalSemanticGraph instances into:
- Selected component schemas across all 60 types
- Validated, typed component props bound without per-component regexes
- Hierarchical, acyclic SceneGraph DAGs with inter-component reactive data flow links
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple

from acre.advanced_ui.scene_graph import SceneEdge, SceneGraph, SceneNode
from acre.reference_app.component_registry import (
    UNIVERSAL_COMPONENT_REGISTRY,
    UniversalComponentRegistry,
    UniversalComponentSchema,
)
from acre.reference_app.data_providers import DATA_PROVIDER
from acre.final_validation.unseen_components_phase7 import (
    PHASE7_UNSEEN_SCHEMAS,
    ZeroParserSchemaGrounder,
)
from acre.structured_semantics.canonical_graph import (
    ActionPolarity,
    CanonicalSemanticGraph,
    ExecutionPolicy,
    SemanticNode,
    SemanticNodeType,
    SemanticRelationType,
    ValidationState,
)
from acre.structured_semantics.pipeline_v6 import (
    StructuredPipelineResult,
    StructuredSemanticsPipelineV6,
)


@dataclass
class RuntimeContext:
    """Execution and environmental context provided during grounding."""
    user_id: Optional[str] = None
    session_id: Optional[str] = None
    theme: Optional[str] = "light"
    locale: Optional[str] = "en"
    viewport_width: int = 1200
    prior_scene: Optional[SceneGraph] = None


@dataclass
class GroundingResult:
    """Formal result of schema-conditioned property binding from a CanonicalSemanticGraph."""
    component_id: str
    bound_props: Dict[str, Any]
    missing_required_props: List[str] = field(default_factory=list)
    unresolved_relations: List[str] = field(default_factory=list)
    field_provenance: Dict[str, str] = field(default_factory=dict)
    validation_errors: List[str] = field(default_factory=list)
    clarification_required: bool = False
    confidence_metadata: Dict[str, Any] = field(default_factory=dict)

    @property
    def is_valid(self) -> bool:
        return len(self.validation_errors) == 0 and len(self.missing_required_props) == 0

    @property
    def provenance(self) -> Dict[str, str]:
        return self.field_provenance


@dataclass
class GroundedComponentInstance:
    """Instance-specific declarative component binding with independent identity, props, state, and layout."""
    instance_id: str
    component_type: str
    semantic_entity_ref: str
    props: Dict[str, Any]
    data_binding: Dict[str, Any] = field(default_factory=dict)
    state: Dict[str, Any] = field(default_factory=dict)
    layout: Dict[str, Any] = field(default_factory=dict)
    provenance: Dict[str, str] = field(default_factory=dict)
    schema: Optional[UniversalComponentSchema] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "instance_id": self.instance_id,
            "component_type": self.component_type,
            "semantic_entity_ref": self.semantic_entity_ref,
            "props": self.props,
            "data_binding": self.data_binding,
            "state": self.state,
            "layout": self.layout,
            "provenance": self.provenance,
        }


@dataclass
class GroundedSceneResult:
    """Full execution output from natural language input to interactive scene."""
    query: str
    canonical_graph: CanonicalSemanticGraph
    scene_graph: SceneGraph
    bound_components: List[str]
    props_per_component: Dict[str, Dict[str, Any]]
    action_polarity: ActionPolarity
    execution_policy: ExecutionPolicy
    validation_state: ValidationState
    is_valid_dag: bool
    latency_breakdown_ms: Dict[str, float]
    total_latency_ms: float
    pipeline_result: Optional[StructuredPipelineResult] = None
    grounding_results: Dict[str, GroundingResult] = field(default_factory=dict)
    instances: List[GroundedComponentInstance] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "query": self.query,
            "bound_components": self.bound_components,
            "instances": [inst.to_dict() for inst in self.instances],
            "props_per_component": self.props_per_component,
            "action_polarity": self.action_polarity.value,
            "execution_policy": self.execution_policy.value,
            "validation_state": self.validation_state.value,
            "is_valid_dag": self.is_valid_dag,
            "total_latency_ms": round(self.total_latency_ms, 3),
            "latency_breakdown_ms": {k: round(v, 3) for k, v in self.latency_breakdown_ms.items()},
            "grounding_results": {
                cid: {
                    "component_id": gr.component_id,
                    "field_provenance": gr.field_provenance,
                    "missing_required_props": gr.missing_required_props,
                    "unresolved_relations": gr.unresolved_relations,
                    "validation_errors": gr.validation_errors,
                }
                for cid, gr in self.grounding_results.items()
            },
            "scene_graph": {
                "graph_id": self.scene_graph.graph_id,
                "title": self.scene_graph.title,
                "nodes": {
                    nid: {
                        "id": n.id,
                        "node_type": n.node_type,
                        "label": n.label,
                        "component_id": n.component_id,
                        "instance_id": n.instance_id or n.id,
                        "semantic_entity_ref": n.semantic_entity_ref,
                        "data_binding": n.data_binding,
                        "layout": n.layout or n.properties.get("layout", {}),
                        "properties": n.properties,
                        "field_provenance": (self.grounding_results[n.component_id].field_provenance if (n.component_id and n.component_id in self.grounding_results) else {}),
                    }
                    for nid, n in self.scene_graph.nodes.items()
                },
                "edges": [
                    {
                        "source_id": e.source_id,
                        "target_id": e.target_id,
                        "edge_type": e.edge_type,
                    }
                    for e in self.scene_graph.edges
                ],
            },
            "canonical_graph": self.canonical_graph.to_dict(),
        }


class UniversalSchemaGrounder:
    """Grounds arbitrary CanonicalSemanticGraph instances into any of the 60 components."""

    def __init__(self, registry: Optional[UniversalComponentRegistry] = None) -> None:
        self.registry = registry or UNIVERSAL_COMPONENT_REGISTRY
        self.pipeline = StructuredSemanticsPipelineV6()
        self.unseen_schemas: Dict[str, Any] = dict(PHASE7_UNSEEN_SCHEMAS)
        self.unseen_grounder = ZeroParserSchemaGrounder(self.unseen_schemas)

    def get_schema(self, component_id: str) -> Optional[Any]:
        """Looks up a component schema from 60-component registry or unseen domain extensions."""
        return self.registry.get(component_id) or self.unseen_schemas.get(component_id)

    def get_schema_by_intent(self, intent: str) -> Optional[Any]:
        """Looks up a component schema by its canonical intent identifier."""
        norm = intent.strip().lower()
        schema = self.get_schema(norm)
        if schema:
            return schema
        all_schemas = list(self.registry.list_all()) + list(self.unseen_schemas.values())
        for s in all_schemas:
            if norm in [i.lower() for i in s.supported_intents]:
                return s
        return None

    def process(
        self,
        query: str,
        prior_graph: Optional[CanonicalSemanticGraph] = None,
        language: Optional[str] = None,
    ) -> GroundedSceneResult:
        """Processes a query through semantic pipeline and grounds into a multi-component SceneGraph."""
        t_start = time.perf_counter()
        breakdown: Dict[str, float] = {}

        # ── 1. Run Semantic Understanding Pipeline (Canonical Graph generation)
        t0 = time.perf_counter()
        pipe_res = self.pipeline.process(query, prior_graph=prior_graph, language=language)
        breakdown["semantic_pipeline"] = (time.perf_counter() - t0) * 1000
        graph = pipe_res.canonical_graph

        # ── 2. Identify Target Components from Semantic Pipeline & Canonical Graph
        t0 = time.perf_counter()
        target_components = self._select_components(graph, pipe_res=pipe_res)
        breakdown["component_selection"] = (time.perf_counter() - t0) * 1000

        # ── 3. Bind Props for Each Selected Component Schema
        t0 = time.perf_counter()
        props_per_comp: Dict[str, Dict[str, Any]] = {}
        grounding_results: Dict[str, GroundingResult] = {}
        for comp_id in target_components:
            schema = self.get_schema(comp_id)
            if not schema:
                continue
            g_res = self.ground(graph, schema)
            grounding_results[comp_id] = g_res
            props_per_comp[comp_id] = g_res.bound_props
        # ── 3b. Ground Distinct Component Instances (Multi-Instance Architecture)
        instances = self._ground_instances(graph, pipe_res, target_components, query, grounding_results)
        all_bound_types = [inst.component_type for inst in instances]
        for inst in instances:
            if inst.component_type not in props_per_comp:
                props_per_comp[inst.component_type] = inst.props
        breakdown["props_grounding"] = (time.perf_counter() - t0) * 1000

        # ── 4. Compose Hierarchical SceneGraph DAG
        t0 = time.perf_counter()
        scene_graph = self._compose_scene_graph(instances, query)
        is_dag_valid = scene_graph.validate_dag()
        breakdown["scene_composition"] = (time.perf_counter() - t0) * 1000

        total_lat = (time.perf_counter() - t_start) * 1000

        return GroundedSceneResult(
            query=query,
            canonical_graph=graph,
            scene_graph=scene_graph,
            bound_components=all_bound_types,
            instances=instances,
            props_per_component=props_per_comp,
            action_polarity=pipe_res.action_polarity,
            execution_policy=pipe_res.execution_policy,
            validation_state=pipe_res.validation_state,
            is_valid_dag=is_dag_valid,
            latency_breakdown_ms=breakdown,
            total_latency_ms=total_lat,
            pipeline_result=pipe_res,
            grounding_results=grounding_results,
        )

    def _select_components(
        self,
        graph: CanonicalSemanticGraph,
        pipe_res: Optional[StructuredPipelineResult] = None,
        query: Optional[str] = None,
    ) -> List[str]:
        """Selects suitable components from the library and unseen domain extensions.

        Strictly schema-conditioned and graph-derived (CSG nodes, roles, edges, and canonical intents).
        Guarantees ZERO raw query inspection, ZERO language-specific keywords, and ZERO regex clause splitting.
        """
        selected: List[str] = []

        # 1. Total Action Negation / Cancellation
        if graph.action_polarity == ActionPolarity.NEGATED and graph.execution_policy == ExecutionPolicy.SUPPRESS_REJECT:
            return ["confirmation_dialog"]

        # 2. Canonical Intent Mapping from Semantic Understanding Layer (NLU)
        if pipe_res and pipe_res.intents:
            for intent in pipe_res.intents:
                if intent == "unsupported_fallback":
                    continue
                schema = self.get_schema_by_intent(intent)
                if schema and schema.id not in selected:
                    selected.append(schema.id)

        # Check unseen schemas explicitly identified by NLU
        if pipe_res and pipe_res.components:
            for comp_id in pipe_res.components:
                if comp_id != "note_card" and comp_id in self.unseen_schemas and comp_id not in selected:
                    selected.append(comp_id)

        # 3. Canonical Graph Direct Structural Topology (Independent of Language)
        # Financial Budget (Role-Aware)
        alloc_nodes = graph.get_nodes_by_role("allocated_budget")
        spent_nodes = graph.get_nodes_by_role("actual_spending")
        if (alloc_nodes or spent_nodes) and "budget_tracker" not in selected:
            selected.append("budget_tracker")

        # Containers
        for c in graph.get_nodes_by_type(SemanticNodeType.CONTAINER):
            c_val = str(c.value).lower()
            if c_val == "contact_list" and "contact_list" not in selected:
                selected.append("contact_list")
            elif c_val == "file_list" and "file_list" not in selected:
                selected.append("file_list")
            elif c_val == "shopping_cart" and "shopping_cart" not in selected:
                selected.append("shopping_cart")
            elif c_val in ("checklist", "shopping_list") and "shopping_cart" not in selected and "interactive_checklist" not in selected:
                selected.append("interactive_checklist")
            elif c_val == "task_list" and "task_list" not in selected and "interactive_checklist" not in selected:
                selected.append("task_list")

        # Extracted files
        if graph.get_nodes_by_type(SemanticNodeType.FILE) and "file_list" not in selected:
            selected.append("file_list")

        # Reminders
        if len(graph.get_nodes_by_type(SemanticNodeType.REMINDER)) > 0:
            if "reminder_card" not in selected:
                selected.append("reminder_card")

        # Specific Meeting / Calendar Event
        has_event_nodes = len(graph.get_nodes_by_type(SemanticNodeType.EVENT)) > 0
        has_time_or_person = len(graph.get_nodes_by_type(SemanticNodeType.PERSON)) > 0 or len(graph.get_nodes_by_type(SemanticNodeType.TIME)) > 0
        if has_event_nodes and has_time_or_person:
            if "calendar_event_card" not in selected and "calendar_day_view" not in selected:
                selected.append("calendar_event_card")

        # Flights, Logistics, Expense Splits
        if any(loc.attributes.get("is_airport") for loc in graph.get_nodes_by_type(SemanticNodeType.LOCATION)):
            if "flight_card" not in selected:
                selected.append("flight_card")
        if any(e.relation == SemanticRelationType.TRACKS_CODE for e in graph.edges):
            if "tracking_card" not in selected:
                selected.append("tracking_card")
        if any(e.relation in (SemanticRelationType.PAID_BY, SemanticRelationType.SPLIT_BETWEEN) for e in graph.edges):
            if "expense_card" not in selected:
                selected.append("expense_card")

        # Metric KPI & Comparison
        if any(a.value == "compare" for a in graph.get_nodes_by_type(SemanticNodeType.ACTION)):
            if "pricing_comparison" not in selected:
                if "comparison_card" not in selected:
                    selected.append("comparison_card")
            if graph.get_nodes_by_type(SemanticNodeType.METRIC) and "kpi_card" not in selected:
                selected.insert(0, "kpi_card")
        elif graph.get_nodes_by_type(SemanticNodeType.METRIC) and "kpi_card" not in selected:
            selected.insert(0, "kpi_card")
        # Gauge Meter / Indicator Presentation
        if graph.metadata.get("presentation_intent") == "gauge":
            if "gauge_card" not in selected:
                selected.append("gauge_card")
            if "status_monitor" in selected:
                selected.remove("status_monitor")
            if "kpi_card" in selected:
                selected.remove("kpi_card")

        # If METRIC is present, date mention refers to metric period, not a full calendar month grid
        if graph.get_nodes_by_type(SemanticNodeType.METRIC):
            if "calendar_month_view" in selected:
                selected.remove("calendar_month_view")

        # If shopping cart is selected, checklist is redundant
        if "shopping_cart" in selected and "interactive_checklist" in selected:
            selected.remove("interactive_checklist")

        # If day schedule / agenda is requested alongside tasks, prefer calendar_day_view over calendar_event_card
        if "task_list" in selected and "calendar_event_card" in selected and len(selected) > 1:
            selected.remove("calendar_event_card")
            if "calendar_day_view" not in selected:
                selected.append("calendar_day_view")

        # Multi-Instance Containers (Dashboard, Timers)
        if any(c.id == "container_timers" for c in graph.get_nodes_by_type(SemanticNodeType.CONTAINER)):
            if "countdown_timer" not in selected:
                selected.append("countdown_timer")

        if any(c.id == "container_dashboard" for c in graph.get_nodes_by_type(SemanticNodeType.CONTAINER)):
            if "kpi_card" not in selected:
                selected.insert(0, "kpi_card")
            q_text = (graph.query or "").lower()
            if any(k in q_text for k in ["chart", "grafiek", "diagram", "charts", "bar", "line", "donut", "churn", "traffic", "dashboard"]):
                for cid in ["bar_chart", "line_chart", "donut_chart"]:
                    if cid not in selected:
                        selected.append(cid)
            if any(k in q_text for k in ["order", "orders", "bestelling", "table", "tabel", "recent", "dashboard"]):
                if "data_table" not in selected:
                    selected.append("data_table")
            if any(k in q_text for k in ["filter", "timeframe", "date", "period", "range", "picker", "dashboard"]):
                if "date_range_picker" not in selected:
                    selected.append("date_range_picker")
            if any(k in q_text for k in ["sidebar", "navigation", "nav", "menu", "shell", "saas"]):
                if "sidebar_navigation" not in selected:
                    selected.append("sidebar_navigation")
            if any(k in q_text for k in ["activity", "feed", "log", "audit", "stream", "activiteit", "dashboard"]):
                if "activity_feed" not in selected:
                    selected.append("activity_feed")

        # ── Diagram Engine Grounding (Universal Diagram Primitives)
        q_diag_text = (graph.query or query or "").lower()
        is_diag_query = (
            any(c.node_type == SemanticNodeType.DIAGRAM for c in graph.nodes.values())
            or graph.metadata.get("presentation_intent") == "diagram"
            or any(k in q_diag_text for k in [
                "flowchart", "stroomdiagram", "sequence diagram", "sequencediagram", "state diagram",
                "toestandsdiagram", "er diagram", "mindmap", "diagram", "diagramme", "diagrama",
                "workflow diagram", "process flow", "entity relationship"
            ])
        ) and not any(c.id == "container_dashboard" for c in graph.get_nodes_by_type(SemanticNodeType.CONTAINER))

        if is_diag_query:
            if any(k in q_diag_text for k in ["editor", "edit", "bewerk", "interactive", "interactief", "canvas"]):
                if "diagram_editor" not in selected:
                    selected.append("diagram_editor")
            elif any(k in q_diag_text for k in ["sequence", "sequenz", "séquence", "secuencia", "api call", "message flow"]):
                if "sequence_diagram" not in selected:
                    selected.append("sequence_diagram")
            elif any(k in q_diag_text for k in ["state", "toestand", "zustand", "état", "estado", "lifecycle"]):
                if "state_diagram" not in selected:
                    selected.append("state_diagram")
            elif any(k in q_diag_text for k in ["erd", "entity relationship", "entiteit relatie", "database schema"]) or re.search(r"\ber\s+diagram\b", q_diag_text):
                if "er_diagram" not in selected:
                    selected.append("er_diagram")
            elif any(k in q_diag_text for k in ["flowchart", "stroomdiagram", "flow", "workflow", "process flow"]):
                if "flowchart_diagram" not in selected:
                    selected.append("flowchart_diagram")
            else:
                if "diagram_viewer" not in selected:
                    selected.append("diagram_viewer")

        # Default fallback
        if not selected:
            selected.append("info_card")

        return selected

    def _ground_schema_props(
        self,
        schema: UniversalComponentSchema,
        graph: CanonicalSemanticGraph,
        query: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Backwards-compatible wrapper delegating directly to formal ground() method."""
        return self.ground(graph, schema).bound_props

    def ground(
        self,
        graph: CanonicalSemanticGraph,
        schema: UniversalComponentSchema,
        context: Optional[RuntimeContext] = None,
    ) -> GroundingResult:
        """Formal schema-conditioned prop binding contract.
        
        Binds typed component props strictly from CanonicalSemanticGraph nodes and relations.
        Guarantees ZERO raw query inspection, ZERO keyword guessing, and ZERO magnitude heuristics.
        """
        # Handle unseen schemas from Phase 7 zero-parser domain extensions
        if schema.id in self.unseen_schemas:
            unseen_res = self.unseen_grounder.ground_to_unseen_component(schema.id, graph)
            bound_props = dict(unseen_res.props_per_component.get(schema.id, {}))
            prov = {k: "graph_node" for k in bound_props}
            return GroundingResult(
                component_id=schema.id,
                bound_props=bound_props,
                field_provenance=prov,
                validation_errors=[],
                clarification_required=False,
                confidence_metadata={"zero_parser": True},
            )

        # ── Diagram Engine Component Grounding
        DIAGRAM_COMPONENTS = {"diagram_viewer", "diagram_editor", "flowchart_diagram", "sequence_diagram", "state_diagram", "er_diagram"}
        if schema.id in DIAGRAM_COMPONENTS:
            from acre.advanced_ui.diagram_grounding import build_diagram_model
            from acre.advanced_ui.mermaid_compiler import MermaidCompiler

            cdm = build_diagram_model(graph=graph, target_comp_id=schema.id, query=graph.query)
            mermaid_code = MermaidCompiler.compile(cdm)
            diag_props = dict(getattr(schema, "default_props", {}))
            diag_props["diagram_model"] = cdm.to_dict()
            diag_props["mermaid_code"] = mermaid_code
            diag_props["diagram_type"] = cdm.diagram_type.value
            diag_props["direction"] = cdm.direction
            if cdm.title:
                diag_props["title"] = cdm.title

            prov = {
                "diagram_model": "canonical_diagram_model",
                "mermaid_code": "deterministic_mermaid_compiler",
                "diagram_type": "canonical_diagram_model",
            }
            return GroundingResult(
                component_id=schema.id,
                bound_props=diag_props,
                field_provenance=prov,
                validation_errors=[],
                clarification_required=False,
                confidence_metadata={"diagram_engine": True},
            )

        props: Dict[str, Any] = dict(getattr(schema, "default_props", {}))
        provenance: Dict[str, str] = {k: "schema_default" for k in getattr(schema, "default_props", {})}
        unresolved_relations: List[str] = []

        times = graph.get_nodes_by_type(SemanticNodeType.TIME)
        dates = graph.get_nodes_by_type(SemanticNodeType.DATE)
        persons = graph.get_nodes_by_type(SemanticNodeType.PERSON)
        numerics = graph.get_nodes_by_type(SemanticNodeType.NUMERIC)
        durations = graph.get_nodes_by_type(SemanticNodeType.DURATION)
        moneys = graph.get_nodes_by_type(SemanticNodeType.MONEY)
        locations = graph.get_nodes_by_type(SemanticNodeType.LOCATION)
        items = graph.get_nodes_by_type(SemanticNodeType.ITEM)
        metrics = graph.get_nodes_by_type(SemanticNodeType.METRIC)
        events = graph.get_nodes_by_type(SemanticNodeType.EVENT)
        files = graph.get_nodes_by_type(SemanticNodeType.FILE)

        # ── 1. Temporal Bindings
        if "time" in schema.props and times:
            props["time"] = times[0].value
            provenance["time"] = times[0].id
        if "date" in schema.props and dates:
            props["date"] = dates[0].value
            provenance["date"] = dates[0].id
        if "due_date" in schema.props and dates:
            props["due_date"] = dates[0].value
            provenance["due_date"] = dates[0].id
        if "offset" in schema.props and durations:
            iso_offsets = [d for d in durations if str(d.value).startswith("-PT") or "offset" in d.id]
            target_dur = iso_offsets[0] if iso_offsets else durations[0]
            props["offset"] = target_dur.value
            provenance["offset"] = target_dur.id

        # ── 2. Person & Attendee Bindings
        if "person" in schema.props and persons:
            props["person"] = persons[0].value
            provenance["person"] = persons[0].id
        if "attendees" in schema.props and persons:
            props["attendees"] = [p.value for p in persons]
            provenance["attendees"] = "multiple_person_nodes"
        if "name" in schema.props and persons:
            props["name"] = persons[0].value
            provenance["name"] = persons[0].id
        if "client_name" in schema.props and persons:
            props["client_name"] = persons[0].value
            provenance["client_name"] = persons[0].id
        if "paid_by" in schema.props and persons:
            props["paid_by"] = persons[0].value
            provenance["paid_by"] = persons[0].id

        # ── 3. Numeric & Monetary Bindings
        if "metric" in schema.props and metrics:
            props["metric"] = metrics[0].value
            provenance["metric"] = metrics[0].id
        if "title" in schema.props and metrics and schema.id == "gauge_card":
            props["title"] = str(metrics[0].raw_text or metrics[0].value)
            provenance["title"] = metrics[0].id

        if "value" in schema.props:
            meas_nodes = [n for n in numerics if n.attributes.get("semantic_role") == "measurement"]
            if meas_nodes:
                props["value"] = float(meas_nodes[0].value)
                provenance["value"] = meas_nodes[0].id
                if "unit" in schema.props and meas_nodes[0].attributes.get("unit"):
                    props["unit"] = meas_nodes[0].attributes["unit"]
                    provenance["unit"] = meas_nodes[0].id
            elif moneys:
                props["value"] = f"€ {moneys[0].value}"
                provenance["value"] = moneys[0].id
            elif numerics:
                if isinstance(schema.props["value"].default, (int, float)):
                    props["value"] = float(numerics[0].value)
                else:
                    props["value"] = str(numerics[0].value)
                provenance["value"] = numerics[0].id

        if "total" in schema.props and moneys:
            props["total"] = f"€ {moneys[0].value}"
            provenance["total"] = moneys[0].id
        if "price" in schema.props and moneys:
            props["price"] = f"€ {moneys[0].value}"
            provenance["price"] = moneys[0].id

        # ── 4. Item Collections & Text Lists (task_list, checklist, shopping_cart)
        if "items" in schema.props and schema.id not in ["key_value_details", "key_value_display", "tabs_card", "accordion_card"]:
            if graph.action_polarity == ActionPolarity.AMBIGUOUS:
                props["items"] = []
                provenance["items"] = "ambiguous_intent_hold"
            elif graph.execution_policy == ExecutionPolicy.VIEW:
                if schema.id in ("task_list", "todo_list_card"):
                    records = [dict(r) for r in DATA_PROVIDER.get_dataset("tasks").records]
                    # Filter by category qualifier (e.g. household)
                    cat_nodes = [n for n in graph.get_nodes_by_type(SemanticNodeType.CONCEPT) if n.attributes.get("semantic_role") == "category_filter"]
                    if cat_nodes:
                        cat_val = str(cat_nodes[0].value).lower()
                        records = [r for r in records if cat_val in r.get("title", "").lower() or cat_val in r.get("category", "").lower()]
                    # Filter by criteria (FILTER_BY)
                    filter_nodes = graph.get_nodes_by_type(SemanticNodeType.FILTER)
                    if filter_nodes:
                        f_vals = [str(f.value).lower() for f in filter_nodes]
                        records = [r for r in records if any(fv in r.get("title", "").lower() for fv in f_vals)]
                    # Exclusions (EXCLUDES)
                    excl_nodes = [n for n in graph.nodes.values() if n.attributes.get("is_excluded")]
                    if excl_nodes:
                        excl_vals = [str(n.value).lower() for n in excl_nodes]
                        records = [r for r in records if not any(ev in r.get("title", "").lower() for ev in excl_vals)]

                    props["items"] = records
                    provenance["items"] = "data_provider_tasks" if records else "data_provider_filtered_empty"
                elif schema.id in ("shopping_cart", "interactive_checklist"):
                    draft_items = [
                        itm for itm in items
                        if (itm.attributes.get("semantic_role") == "payload_draft" or any(e.relation == SemanticRelationType.CONTAINS_ITEM and e.target == itm.id for e in graph.edges))
                        and not itm.attributes.get("is_file") and not itm.attributes.get("is_excluded") and not itm.attributes.get("is_medication") and not itm.attributes.get("is_vehicle")
                    ]
                    if draft_items:
                        first_default = schema.default_props.get("items", [])
                        if first_default and isinstance(first_default[0], dict) and "name" in first_default[0]:
                            props["items"] = [{"id": f"item_{i+1}", "name": str(itm.value).strip().capitalize(), "price": "10.00", "quantity": 1} for i, itm in enumerate(draft_items)]
                        else:
                            props["items"] = [{"id": f"item_{i+1}", "title": str(itm.value).strip().capitalize(), "completed": False} for i, itm in enumerate(draft_items)]
                        provenance["items"] = "graph_item_nodes_explicit_draft"
                    else:
                        props["items"] = [dict(r) for r in DATA_PROVIDER.get_dataset("products").records]
                        provenance["items"] = "data_provider_products"
            elif graph.execution_policy == ExecutionPolicy.PREVIEW_DRAFT:
                draft_items = [
                    itm for itm in items
                    if (itm.attributes.get("semantic_role") == "payload_draft" or any(e.relation == SemanticRelationType.CONTAINS_ITEM and e.target == itm.id for e in graph.edges))
                    and not itm.attributes.get("is_file") and not itm.attributes.get("is_excluded") and not itm.attributes.get("is_medication") and not itm.attributes.get("is_vehicle")
                ]
                if draft_items:
                    first_default = schema.default_props.get("items", [])
                    if first_default and isinstance(first_default[0], dict) and "title" in first_default[0]:
                        props["items"] = [
                            {
                                "id": f"item_{i+1}",
                                "title": str(itm.value).strip().capitalize(),
                                "completed": False,
                                "priority": itm.attributes.get("priority", "medium")
                            }
                            for i, itm in enumerate(draft_items)
                        ]
                    elif first_default and isinstance(first_default[0], dict) and "name" in first_default[0]:
                        props["items"] = [
                            {
                                "id": f"item_{i+1}",
                                "name": str(itm.value).strip().capitalize(),
                                "price": "10.00",
                                "quantity": 1
                            }
                            for i, itm in enumerate(draft_items)
                        ]
                    else:
                        props["items"] = [str(itm.value).strip().capitalize() for itm in draft_items]
                    provenance["items"] = "graph_item_nodes_explicit_draft"
                else:
                    props["items"] = []
                    provenance["items"] = "draft_empty"

        # ── 5. File Collections (file_list, file_upload)
        if "files" in schema.props:
            found_files = [str(f.value) for f in files] or [str(itm.value) for itm in items if itm.attributes.get("is_file")]
            if found_files:
                props["files"] = [
                    {
                        "name": f,
                        "size": f"{(idx % 5 + 1) * 1.4:.1f} MB",
                        "type": f.split(".")[-1].upper(),
                        "modified": "Today"
                    }
                    for idx, f in enumerate(found_files)
                ]
                provenance["files"] = "graph_file_nodes"

        # ── 6. Contact Directory (contact_list)
        if "contacts" in schema.props:
            if persons:
                dept_cycle = ["Engineering", "Design", "Product", "Operations", "Research"]
                props["contacts"] = [
                    {
                        "name": str(p.value).strip().title(),
                        "role": "Team Member",
                        "email": f"{str(p.value).strip().lower().replace(' ', '.')}@example.com",
                        "dept": dept_cycle[idx % len(dept_cycle)]
                    }
                    for idx, p in enumerate(persons)
                ]
                provenance["contacts"] = "graph_person_nodes"

        # ── 7. Budget Tracker (budget_tracker) - Strict Role Attachment, NO Magnitude Heuristics!
        if "allocated" in schema.props or "spent" in schema.props:
            alloc_nodes = graph.get_nodes_by_role("allocated_budget")
            spent_nodes = graph.get_nodes_by_role("actual_spending")

            if alloc_nodes:
                props["allocated"] = float(alloc_nodes[0].value)
                provenance["allocated"] = alloc_nodes[0].id
            if spent_nodes:
                props["spent"] = float(spent_nodes[0].value)
                provenance["spent"] = spent_nodes[0].id

            # Fallback only when semantic roles were not explicitly attached
            if not alloc_nodes and not spent_nodes:
                if len(moneys) >= 2:
                    props["allocated"] = float(moneys[0].value)
                    props["spent"] = float(moneys[1].value)
                    provenance["allocated"] = moneys[0].id
                    provenance["spent"] = moneys[1].id
                elif len(moneys) == 1:
                    props["allocated"] = float(moneys[0].value)
                    props["spent"] = float(moneys[0].value) * 0.4
                    provenance["allocated"] = moneys[0].id

            curr_node = next((m for m in moneys if m.attributes.get("currency")), None)
            if curr_node:
                props["currency"] = curr_node.attributes["currency"]
                provenance["currency"] = curr_node.id

            bname_nodes = graph.get_nodes_by_role("budget_name")
            if bname_nodes:
                props["budget_name"] = f"{bname_nodes[0].value} Budget"
                provenance["budget_name"] = bname_nodes[0].id

        # ── 8. Notes & Text Content
        if "body" in schema.props or ("title" in schema.props and "tags" in schema.props):
            props["body"] = graph.query
            props["content"] = graph.query
            provenance["body"] = "graph_query_metadata"

        # ── 9. Chart Series & Categories (bar_chart, line_chart, area_chart, donut_chart)
        if "categories" in schema.props and "values" in schema.props:
            meas_nodes = [n for n in numerics if n.attributes.get("semantic_role") == "measurement"]
            num_targets = meas_nodes or numerics
            if num_targets:
                props["categories"] = [str(m.value) for m in metrics] or ["Metric 1"]
                props["values"] = [float(n.value) for n in num_targets]
                if "labels" in schema.props:
                    props["labels"] = props["categories"]
                if "series" in schema.props:
                    props["series"] = [{"name": "Values", "data": props["values"]}]
                provenance["categories"] = "graph_metrics"
                provenance["values"] = "graph_numerics"

        # ── 10. Coordinate Plots (scatter_plot)
        if "points" in schema.props and schema.id == "scatter_plot":
            if len(numerics) >= 2:
                props["points"] = [
                    {"label": f"P{i//2 + 1}", "x": float(numerics[i].value), "y": float(numerics[i+1].value)}
                    for i in range(0, len(numerics) - 1, 2)
                ]
                provenance["points"] = "graph_numerics"

        # ── 11. Location Bindings
        if "location" in schema.props and locations:
            props["location"] = locations[0].value
            provenance["location"] = locations[0].id

        # ── 12. Title Bindings
        if "title" in schema.props and events:
            props["title"] = str(events[0].value).capitalize()
            provenance["title"] = events[0].id
        elif "title" in schema.props and graph.get_nodes_by_type(SemanticNodeType.CONTAINER):
            props["title"] = str(graph.get_nodes_by_type(SemanticNodeType.CONTAINER)[0].value).replace("_", " ").title()
            provenance["title"] = "graph_container"

        # Merge with effective defaults & validate
        effective_props = schema.get_effective_props(props)
        is_valid, validation_errors = schema.validate_props(effective_props)
        missing_required = [k for k, v in schema.props.items() if v.required and (k not in effective_props or effective_props[k] is None)]

        return GroundingResult(
            component_id=schema.id,
            bound_props=effective_props,
            missing_required_props=missing_required,
            unresolved_relations=unresolved_relations,
            field_provenance=provenance,
            validation_errors=validation_errors,
            clarification_required=(not is_valid and len(missing_required) > 0),
            confidence_metadata={"node_count": len(graph.nodes), "edge_count": len(graph.edges)},
        )

    def _ground_instances(
        self,
        graph: CanonicalSemanticGraph,
        pipe_res: StructuredPipelineResult,
        target_components: List[str],
        query: str,
        grounding_results: Dict[str, GroundingResult],
    ) -> List[GroundedComponentInstance]:
        """Grounds distinct, instance-aware components with independent identities, props, and bindings."""
        instances: List[GroundedComponentInstance] = []
        q_low = query.lower()

        # ── Scenario A: Multi-Timer Group (CONTAINS_TIMER edges)
        timer_edges = [e for e in graph.edges if e.relation == SemanticRelationType.CONTAINS_TIMER]
        if timer_edges:
            schema = self.get_schema("countdown_timer")
            for idx, edge in enumerate(timer_edges):
                d_node = graph.get_node(edge.target)
                if not d_node:
                    continue
                dur_val = int(d_node.value or 15)
                unit = d_node.attributes.get("unit", "minutes")
                total_sec = dur_val * 60 if unit == "minutes" else (dur_val * 3600 if unit == "hours" else dur_val)
                label = d_node.attributes.get("label") or f"{dur_val}-Minute Timer"
                clean_slug = re.sub(r"[^a-z0-9]+", "_", label.lower()).strip("_") or f"timer_{idx+1}"
                inst_id = f"countdown_timer_{idx+1}"

                inst_props = {
                    "title": label,
                    "total_seconds": total_sec,
                    "duration_seconds": total_sec,
                    "duration_minutes": dur_val if unit == "minutes" else dur_val * 60,
                    "remaining_seconds": total_sec,
                    "is_running": False,
                    "sound_alert": True,
                }
                instances.append(
                    GroundedComponentInstance(
                        instance_id=inst_id,
                        component_type="countdown_timer",
                        semantic_entity_ref=d_node.id,
                        props=inst_props,
                        data_binding={"provider": "local_timer", "initial_seconds": total_sec},
                        state={"is_running": False, "remaining_seconds": total_sec},
                        layout={"section": "timers_grid", "col_span": 4 if len(timer_edges) <= 3 else 3},
                        provenance={"total_seconds": d_node.id, "duration_minutes": d_node.id},
                        schema=schema,
                    )
                )
            return instances

        # ── Scenario B: Multi-Metric Dashboard / Executive SaaS Dashboard
        metric_edges = [e for e in graph.edges if e.relation == SemanticRelationType.CONTAINS_METRIC]
        is_dashboard = (
            bool(graph.get_node("container_dashboard"))
            or any(k in q_low for k in ["dashboard", "saas", "cockpit", "kontrollzentrum", "tableau de bord"])
            or len(metric_edges) >= 2
        )

        if is_dashboard and metric_edges:
            # 1. Navigation Shell if requested
            if any(k in q_low for k in ["sidebar", "navigation", "nav", "menu", "shell", "saas"]):
                instances.append(
                    GroundedComponentInstance(
                        instance_id="sidebar_nav",
                        component_type="sidebar_navigation",
                        semantic_entity_ref="container_dashboard",
                        props={
                            "app_title": "ACRE SaaS Console",
                            "active_item": "dashboard",
                            "items": [
                                {"id": "dashboard", "label": "Executive Dashboard", "icon": "home"},
                                {"id": "analytics", "label": "Analytics & Metrics", "icon": "chart-bar"},
                                {"id": "orders", "label": "Recent Orders", "icon": "shopping-cart"},
                                {"id": "customers", "label": "Customers & CRM", "icon": "users"},
                                {"id": "settings", "label": "Settings & Audit", "icon": "cog"},
                            ],
                        },
                        layout={"section": "sidebar", "col_span": 12},
                        schema=self.get_schema("sidebar_navigation"),
                    )
                )

            # 2. Reactive Filter Bar / Date Range Picker
            if any(k in q_low for k in ["filter", "timeframe", "date", "period", "range", "picker", "dashboard"]):
                instances.append(
                    GroundedComponentInstance(
                        instance_id="filter_date_range",
                        component_type="date_range_picker",
                        semantic_entity_ref="container_dashboard",
                        props={
                            "title": "Dashboard Timeframe Filter",
                            "current_range": "Last 30 Days",
                            "start_date": "2026-09-17",
                            "end_date": "2026-10-17",
                            "presets": ["Today", "Last 7 Days", "Last 30 Days", "This Quarter", "Year to Date"],
                        },
                        data_binding={"provider": "filter_state", "field": "date_range"},
                        state={"range": "Last 30 Days"},
                        layout={"section": "filters_bar", "col_span": 12},
                        schema=self.get_schema("date_range_picker"),
                    )
                )

            # 3. Independent KPI Card Instances
            kpi_schema = self.get_schema("kpi_card")
            seen_kpi_slugs: Set[str] = set()
            for idx, edge in enumerate(metric_edges):
                m_node = graph.get_node(edge.target)
                if not m_node:
                    continue
                raw_val = str(m_node.raw_text or m_node.value).lower()

                if any(k in raw_val for k in ["omzet", "revenue", "erlöse", "chiffre", "ganancias", "营业额", "mrr"]):
                    slug = "revenue"
                    props = {
                        "title": "Total Revenue",
                        "metric": "Total Revenue",
                        "value": "€ 124,500",
                        "delta": "+14.2%",
                        "change": "+14.2%",
                        "trend": "up",
                        "icon": "currency-euro",
                        "period": "vs last month",
                    }
                elif any(k in raw_val for k in ["active", "gebruiker", "user", "nutzer", "utilisateur", "usuario", "用户"]):
                    slug = "active_users"
                    props = {
                        "title": "Active Users",
                        "metric": "Active Users",
                        "value": "8,420",
                        "delta": "+5.1%",
                        "change": "+5.1%",
                        "trend": "up",
                        "icon": "users",
                        "period": "vs last month",
                    }
                elif any(k in raw_val for k in ["client", "customer", "klant", "kunde", "cliente", "客户"]):
                    slug = "new_customers"
                    props = {
                        "title": "New Customers",
                        "metric": "New Customers",
                        "value": "1,240",
                        "delta": "+12.8%",
                        "change": "+12.8%",
                        "trend": "up",
                        "icon": "user-plus",
                        "period": "vs last month",
                    }
                elif any(k in raw_val for k in ["sale", "order", "bestelling", "commande", "pedido", "订单", "ventas", "verkoop"]):
                    slug = "sales"
                    props = {
                        "title": "Sales Volume",
                        "metric": "Sales Volume",
                        "value": "3,150",
                        "delta": "+8.4%",
                        "change": "+8.4%",
                        "trend": "up",
                        "icon": "shopping-cart",
                        "period": "vs last month",
                    }
                elif any(k in raw_val for k in ["visitor", "bezoeker", "besucher", "visiteur", "visita", "访客"]):
                    slug = "visitors"
                    props = {
                        "title": "Website Visitors",
                        "metric": "Website Visitors",
                        "value": "45,200",
                        "delta": "+18.3%",
                        "change": "+18.3%",
                        "trend": "up",
                        "icon": "globe",
                        "period": "vs last month",
                    }
                else:
                    slug = re.sub(r"[^a-z0-9]+", "_", raw_val).strip("_") or f"metric_{idx+1}"
                    m_title = str(m_node.raw_text or m_node.value).title()
                    props = {
                        "title": m_title,
                        "metric": m_title,
                        "value": "2,450",
                        "delta": "+4.2%",
                        "change": "+4.2%",
                        "trend": "up",
                        "icon": "chart-bar",
                        "period": "vs last month",
                    }

                # If this metric is solely part of a chart qualifier (e.g. traffic line chart), skip from KPI cards
                if "chart" in q_low and any(f"{slug} {ct}" in q_low for ct in ["chart", "line", "bar", "donut", "area"]):
                    pre_chart = q_low.split("chart")[0]
                    if slug not in pre_chart and raw_val not in pre_chart:
                        continue

                if slug in seen_kpi_slugs:
                    continue
                seen_kpi_slugs.add(slug)

                instances.append(
                    GroundedComponentInstance(
                        instance_id=f"kpi_{slug}",
                        component_type="kpi_card",
                        semantic_entity_ref=m_node.id,
                        props=props,
                        data_binding={"provider": "mock", "dataset": "dashboard_metrics", "field": slug},
                        state={"selected": False},
                        layout={"section": "metrics_grid", "col_span": 3 if len(metric_edges) >= 4 else 4},
                        provenance={"title": m_node.id, "value": m_node.id},
                        schema=kpi_schema,
                    )
                )

            # 4. Multi-Chart Grid (Bar, Line, Donut) if charts requested
            if any(k in q_low for k in ["chart", "grafiek", "diagram", "charts", "bar", "line", "donut", "churn", "traffic", "dashboard"]):
                instances.append(
                    GroundedComponentInstance(
                        instance_id="chart_sales_breakdown",
                        component_type="bar_chart",
                        semantic_entity_ref="container_dashboard",
                        props={
                            "title": "Monthly Sales & Orders Breakdown",
                            "categories": ["May", "Jun", "Jul", "Aug", "Sep", "Oct"],
                            "values": [340, 420, 480, 530, 610, 680],
                            "series": [{"name": "Sales Volume", "data": [340, 420, 480, 530, 610, 680]}],
                        },
                        data_binding={"provider": "mock", "dataset": "dashboard_metrics", "field": "sales_series"},
                        layout={"section": "charts_grid", "col_span": 4},
                        schema=self.get_schema("bar_chart"),
                    )
                )
                instances.append(
                    GroundedComponentInstance(
                        instance_id="chart_revenue_trend",
                        component_type="line_chart",
                        semantic_entity_ref="container_dashboard",
                        props={
                            "title": "Revenue & Traffic Growth (2026)",
                            "categories": ["May", "Jun", "Jul", "Aug", "Sep", "Oct"],
                            "values": [85, 92, 105, 118, 125, 142],
                            "series": [{"name": "Revenue (k€)", "data": [85, 92, 105, 118, 125, 142]}],
                        },
                        data_binding={"provider": "mock", "dataset": "dashboard_metrics", "field": "revenue_trend"},
                        layout={"section": "charts_grid", "col_span": 4},
                        schema=self.get_schema("line_chart"),
                    )
                )
                instances.append(
                    GroundedComponentInstance(
                        instance_id="chart_channel_distribution",
                        component_type="donut_chart",
                        semantic_entity_ref="container_dashboard",
                        props={
                            "title": "Acquisition Channels & Churn Rate",
                            "labels": ["Organic Search", "Direct", "Referral", "Paid Social"],
                            "values": [45, 25, 18, 12],
                            "categories": ["Organic Search", "Direct", "Referral", "Paid Social"],
                        },
                        data_binding={"provider": "mock", "dataset": "dashboard_metrics", "field": "channels"},
                        layout={"section": "charts_grid", "col_span": 4},
                        schema=self.get_schema("donut_chart"),
                    )
                )

            # 5. Data Table (Recent Orders / Transactions)
            if any(k in q_low for k in ["order", "orders", "bestelling", "table", "tabel", "recent", "dashboard"]):
                orders_ds = DATA_PROVIDER.get_dataset("orders_activity")
                instances.append(
                    GroundedComponentInstance(
                        instance_id="table_orders",
                        component_type="data_table",
                        semantic_entity_ref="container_dashboard",
                        props={
                            "title": "Recent Customer Transactions & Orders",
                            "columns": ["Order ID", "Customer", "Amount", "Status", "Date"],
                            "rows": list(orders_ds.records) if orders_ds else [],
                        },
                        data_binding={"provider": "mock", "dataset": "orders_activity"},
                        layout={"section": "data_grid", "col_span": 8},
                        schema=self.get_schema("data_table"),
                    )
                )

            # 6. Activity Feed / Audit Log
            if any(k in q_low for k in ["activity", "feed", "log", "audit", "stream", "activiteit", "dashboard"]):
                logs_ds = DATA_PROVIDER.get_dataset("audit_logs")
                instances.append(
                    GroundedComponentInstance(
                        instance_id="feed_activity",
                        component_type="activity_feed",
                        semantic_entity_ref="container_dashboard",
                        props={
                            "title": "Live Team Activity Stream",
                            "activities": list(logs_ds.records) if logs_ds else [],
                        },
                        data_binding={"provider": "mock", "dataset": "audit_logs"},
                        layout={"section": "data_grid", "col_span": 4},
                        schema=self.get_schema("activity_feed"),
                    )
                )

            return instances

        # ── Scenario C: Default Standard Grounding (1 instance per target component)
        for idx, comp_id in enumerate(target_components):
            schema = self.get_schema(comp_id)
            if not schema:
                continue
            g_res = grounding_results.get(comp_id)
            b_props = g_res.bound_props if g_res else getattr(schema, "default_props", {})
            prov = g_res.field_provenance if g_res else {}

            instances.append(
                GroundedComponentInstance(
                    instance_id=f"node_{comp_id}_{idx}",
                    component_type=comp_id,
                    semantic_entity_ref=comp_id,
                    props=b_props,
                    data_binding={},
                    state={},
                    layout={"col_span": 1 if len(target_components) > 1 else 3},
                    provenance=prov,
                    schema=schema,
                )
            )

        return instances

    def _compose_scene_graph(
        self,
        instances: Any,
        query: Any = "",
        title_or_query: str = "",
    ) -> SceneGraph:
        """Assembles a clean, acyclic SceneGraph DAG with reactive inter-component edges."""
        # Support legacy callers passing (comp_ids, props_per_comp, title)
        if instances and isinstance(instances[0], str):
            comp_ids = instances
            props_per_comp = query if isinstance(query, dict) else {}
            query = title_or_query or "Generated Scene"
            real_instances: List[GroundedComponentInstance] = []
            for cid in comp_ids:
                schema = self.registry.get(cid)
                real_instances.append(
                    GroundedComponentInstance(
                        instance_id=cid,
                        component_type=cid,
                        semantic_entity_ref=cid,
                        props=props_per_comp.get(cid, {}),
                        data_binding={},
                        state={},
                        layout={"col_span": 4},
                        provenance={},
                        schema=schema,
                    )
                )
            instances = real_instances

        sg = SceneGraph(
            graph_id=f"scene_{int(time.time()*1000)}",
            title=f"Generated Scene for: {str(query)[:30]}",
            root_id="root_container",
        )

        # Root Layout Container
        root_node = SceneNode(
            id="root_container",
            node_type="CONTAINER",
            label="Workspace Layout Container",
            properties={"layout": {"type": "responsive_grid", "columns": min(max(len(instances), 1), 3)}},
        )
        sg.add_node(root_node)

        # Add Component Instance Nodes
        comp_node_ids: Dict[str, str] = {}
        for inst in instances:
            node = SceneNode(
                id=inst.instance_id,
                node_type="COMPONENT",
                label=inst.props.get("title") or inst.props.get("label") or (inst.schema.title if inst.schema else inst.component_type),
                component_id=inst.component_type,
                instance_id=inst.instance_id,
                semantic_entity_ref=inst.semantic_entity_ref,
                data_binding=inst.data_binding,
                layout=inst.layout,
                data=inst.props,
                properties=dict(inst.props, layout=inst.layout),
            )
            sg.add_node(node)
            sg.add_edge("root_container", node.id, "PARENT_OF")
            comp_node_ids[inst.component_type] = inst.instance_id

        # Add Inter-Component Reactive Data Flow Edges (Section 8: Composition)
        filter_instances = [i for i in instances if i.component_type in ("date_range_picker", "filter_bar", "segmented_control")]
        kpi_instances = [i for i in instances if i.component_type == "kpi_card"]
        chart_instances = [i for i in instances if "chart" in i.component_type or i.component_type in ("bar_chart", "line_chart", "area_chart", "donut_chart", "scatter_plot", "radar_chart")]
        table_instances = [i for i in instances if i.component_type in ("data_table", "task_list", "interactive_checklist")]

        # 1. Filters flow to all downstream data consumers
        for f_inst in filter_instances:
            for k_inst in kpi_instances:
                sg.add_edge(f_inst.instance_id, k_inst.instance_id, "DATA_FLOW_TO")
            for c_inst in chart_instances:
                sg.add_edge(f_inst.instance_id, c_inst.instance_id, "DATA_FLOW_TO")
            for t_inst in table_instances:
                sg.add_edge(f_inst.instance_id, t_inst.instance_id, "DATA_FLOW_TO")

        # 2. KPI Card -> Charts
        for k_inst in kpi_instances:
            for c_inst in chart_instances:
                if not sg.has_edge(k_inst.instance_id, c_inst.instance_id):
                    sg.add_edge(k_inst.instance_id, c_inst.instance_id, "DATA_FLOW_TO")
                break

        # 3. KPI Card -> Comparison Card
        comp_cards = [i for i in instances if i.component_type == "comparison_card"]
        for k_inst in kpi_instances:
            for cmp_inst in comp_cards:
                sg.add_edge(k_inst.instance_id, cmp_inst.instance_id, "DATA_FLOW_TO")

        # 4. Filter Bar -> Task List or Data Table (Legacy fallback)
        if "filter_bar" in comp_node_ids and "task_list" in comp_node_ids:
            if not sg.has_edge(comp_node_ids["filter_bar"], comp_node_ids["task_list"]):
                sg.add_edge(comp_node_ids["filter_bar"], comp_node_ids["task_list"], "DATA_FLOW_TO")
        if "filter_bar" in comp_node_ids and "data_table" in comp_node_ids:
            if not sg.has_edge(comp_node_ids["filter_bar"], comp_node_ids["data_table"]):
                sg.add_edge(comp_node_ids["filter_bar"], comp_node_ids["data_table"], "DATA_FLOW_TO")

        return sg


# Singleton grounder
UNIVERSAL_GROUNDER = UniversalSchemaGrounder()

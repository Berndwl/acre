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

    def to_dict(self) -> Dict[str, Any]:
        return {
            "query": self.query,
            "bound_components": self.bound_components,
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
        breakdown["props_grounding"] = (time.perf_counter() - t0) * 1000

        # ── 4. Compose Hierarchical SceneGraph DAG
        t0 = time.perf_counter()
        scene_graph = self._compose_scene_graph(target_components, props_per_comp, query)
        is_dag_valid = scene_graph.validate_dag()
        breakdown["scene_composition"] = (time.perf_counter() - t0) * 1000

        total_lat = (time.perf_counter() - t_start) * 1000

        return GroundedSceneResult(
            query=query,
            canonical_graph=graph,
            scene_graph=scene_graph,
            bound_components=target_components,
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
            props["offset"] = durations[0].value
            provenance["offset"] = durations[0].id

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

    def _compose_scene_graph(
        self,
        component_ids: List[str],
        props_per_comp: Dict[str, Dict[str, Any]],
        query: str,
    ) -> SceneGraph:
        """Assembles a clean, acyclic SceneGraph DAG with reactive inter-component edges."""
        sg = SceneGraph(
            graph_id=f"scene_{int(time.time()*1000)}",
            title=f"Generated Scene for: {query[:30]}",
            root_id="root_container",
        )

        # Root Layout Container
        root_node = SceneNode(
            id="root_container",
            node_type="CONTAINER",
            label="Workspace Layout Container",
            properties={"layout": {"type": "responsive_grid", "columns": min(len(component_ids), 3)}},
        )
        sg.add_node(root_node)

        comp_node_ids: Dict[str, str] = {}

        # Add Component Nodes
        for idx, comp_id in enumerate(component_ids):
            schema = self.get_schema(comp_id)
            if not schema:
                continue
            node_id = f"node_{comp_id}_{idx}"
            comp_node_ids[comp_id] = node_id
            default_p = getattr(schema, "default_props", {})
            title = getattr(schema, "title", comp_id)
            props = props_per_comp.get(comp_id, default_p)

            comp_node = SceneNode(
                id=node_id,
                node_type="COMPONENT",
                label=title,
                component_id=comp_id,
                data=props,
                properties=dict(props, layout={"col_span": 1 if len(component_ids) > 1 else 3}),
            )
            sg.add_node(comp_node)
            sg.add_edge("root_container", node_id, "PARENT_OF")

        # Add Inter-Component Reactive Data Flow Edges (Section 8: Composition)
        # KPI Card -> Comparison Card
        if "kpi_card" in comp_node_ids and "comparison_card" in comp_node_ids:
            sg.add_edge(comp_node_ids["kpi_card"], comp_node_ids["comparison_card"], "DATA_FLOW_TO")

        # Filter Bar -> Task List or Data Table
        if "filter_bar" in comp_node_ids and "task_list" in comp_node_ids:
            sg.add_edge(comp_node_ids["filter_bar"], comp_node_ids["task_list"], "DATA_FLOW_TO")
        if "filter_bar" in comp_node_ids and "data_table" in comp_node_ids:
            sg.add_edge(comp_node_ids["filter_bar"], comp_node_ids["data_table"], "DATA_FLOW_TO")

        # KPI Card -> Line Chart / Bar Chart
        if "kpi_card" in comp_node_ids and "line_chart" in comp_node_ids:
            sg.add_edge(comp_node_ids["kpi_card"], comp_node_ids["line_chart"], "DATA_FLOW_TO")
        if "kpi_card" in comp_node_ids and "bar_chart" in comp_node_ids:
            sg.add_edge(comp_node_ids["kpi_card"], comp_node_ids["bar_chart"], "DATA_FLOW_TO")

        return sg


# Singleton grounder
UNIVERSAL_GROUNDER = UniversalSchemaGrounder()

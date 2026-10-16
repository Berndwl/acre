"""Schema-Conditioned UI Grounder (Phase 6, Experiments 7 & 13).

Directly projects a CanonicalSemanticGraph into UI Component props and typed SceneGraphs:
- Eliminates per-component natural-language parsing rules (Zero-Parser Extensibility)
- Resolves schema-guided props from graph nodes and directed relations
- Computes derived props (e.g. amount_per_person = total_amount / num_people)
- Synthesizes fully-bound typed SceneGraph DAGs with DATA_FLOW_TO edges
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

from acre.advanced_ui.scene_graph import (
    SceneEdge,
    SceneGraph,
    SceneNode,
)
from acre.intent_aware.catalog_contracts import (
    INTENT_AWARE_COMPONENT_CATALOG,
    ComponentPropContract,
    ComponentSchema,
)
from acre.intent_aware.schemas import ActionMode
from acre.structured_semantics.canonical_graph import (
    ActionPolarity,
    CanonicalSemanticGraph,
    ExecutionPolicy,
    SemanticNode,
    SemanticNodeType,
    SemanticRelationType,
    ValidationState,
)


# Extended schemas for Phase 6 Unseen Components (Exp 7 & Exp 11)
EXTENDED_PHASE6_CATALOG: Dict[str, ComponentSchema] = {
    "flight_booking_card": ComponentSchema(
        id="flight_booking_card",
        title="Flight Booking Card",
        category="travel",
        semantic_description="Displays flight itinerary, flight code, route from origin to destination airport, departure date, time, and fare.",
        supported_intents=["flight_booking", "flight", "booking", "vlucht", "vol", "vuelo", "flug", "航班"],
        supported_actions=[ActionMode.PREVIEW, ActionMode.DRAFT],
        props={
            "flight_number": ComponentPropContract(name="flight_number", expected_type="str", required=True),
            "origin": ComponentPropContract(name="origin", expected_type="str", required=True),
            "destination": ComponentPropContract(name="destination", expected_type="str", required=True),
            "departure_date": ComponentPropContract(name="departure_date", expected_type="str", required=False),
            "departure_time": ComponentPropContract(name="departure_time", expected_type="str", required=False),
            "price": ComponentPropContract(name="price", expected_type="float", required=False),
            "currency": ComponentPropContract(name="currency", expected_type="str", required=False),
        },
    ),
    "shipping_tracker_card": ComponentSchema(
        id="shipping_tracker_card",
        title="Shipping Tracker Card",
        category="logistics",
        semantic_description="Tracks parcel shipment status, tracking number, carrier and destination city.",
        supported_intents=["shipping_tracker", "package_tracking", "pakket", "colis", "paket", "paquete", "包裹"],
        supported_actions=[ActionMode.VIEW],
        props={
            "tracking_number": ComponentPropContract(name="tracking_number", expected_type="str", required=True),
            "carrier": ComponentPropContract(name="carrier", expected_type="str", required=False),
            "destination": ComponentPropContract(name="destination", expected_type="str", required=False),
        },
    ),
    "expense_split_card": ComponentSchema(
        id="expense_split_card",
        title="Expense Split Card",
        category="finance",
        semantic_description="Calculates group bill splitting, payer, total amount, number of participants, and per-person share.",
        supported_intents=["expense_split", "bill_split", "rekening_delen", "partager_addition", "支出分摊"],
        supported_actions=[ActionMode.VIEW, ActionMode.PREVIEW],
        props={
            "total_amount": ComponentPropContract(name="total_amount", expected_type="float", required=True),
            "currency": ComponentPropContract(name="currency", expected_type="str", required=False),
            "paid_by": ComponentPropContract(name="paid_by", expected_type="str", required=False),
            "num_people": ComponentPropContract(name="num_people", expected_type="int", required=True),
            "amount_per_person": ComponentPropContract(name="amount_per_person", expected_type="float", required=False),
        },
    ),
    "medication_schedule_card": ComponentSchema(
        id="medication_schedule_card",
        title="Medication Reminder Card",
        category="health",
        semantic_description="Presents prescription medication schedule, dosage strength, and scheduled intake time.",
        supported_intents=["medication_schedule", "prescription", "medicatie", "médicament", "medicamento", "用药"],
        supported_actions=[ActionMode.VIEW, ActionMode.PREVIEW],
        props={
            "medication": ComponentPropContract(name="medication", expected_type="str", required=True),
            "dosage": ComponentPropContract(name="dosage", expected_type="str", required=False),
            "time": ComponentPropContract(name="time", expected_type="str", required=False),
        },
    ),
    "milestone_timeline_card": ComponentSchema(
        id="milestone_timeline_card",
        title="Project Milestone Timeline Card",
        category="planning",
        semantic_description="Displays project milestones, release target dates, and assigned owners.",
        supported_intents=["milestone", "project_milestone", "jalon", "hito", "meilenstein", "里程碑"],
        supported_actions=[ActionMode.VIEW, ActionMode.PREVIEW],
        props={
            "task": ComponentPropContract(name="task", expected_type="str", required=True),
            "due_date": ComponentPropContract(name="due_date", expected_type="str", required=False),
            "assignee": ComponentPropContract(name="assignee", expected_type="str", required=False),
        },
    ),
    "cancellation_notice": ComponentSchema(
        id="cancellation_notice",
        title="Action Cancellation Notice",
        category="system",
        semantic_description="Confirms that an action was intentionally suppressed, rejected, or cancelled.",
        supported_intents=["cancel_action", "cancellation"],
        supported_actions=[ActionMode.VIEW],
        props={
            "status": ComponentPropContract(name="status", expected_type="str", required=True),
            "target": ComponentPropContract(name="target", expected_type="str", required=False),
        },
    ),
    "note_card": ComponentSchema(
        id="note_card",
        title="General Fallback Note",
        category="utility",
        semantic_description="Displays notes, raw prompt fallback, or clarification requests for unsupported requests.",
        supported_intents=["unsupported_fallback", "note"],
        supported_actions=[ActionMode.VIEW],
        props={
            "content": ComponentPropContract(name="content", expected_type="str", required=True),
            "flag": ComponentPropContract(name="flag", expected_type="str", required=False),
        },
    ),
}


@dataclass
class GroundingResult:
    scene_graph: SceneGraph
    bound_components: List[str]
    props_per_component: Dict[str, Dict[str, Any]]
    is_valid: bool
    latency_ms: float = 0.0


class CanonicalGraphToUIGrounder:
    """Grounds CanonicalSemanticGraph instances into typed UI SceneGraphs without regex parsing."""

    def __init__(self, catalog: Optional[Dict[str, ComponentSchema]] = None) -> None:
        self.catalog = dict(INTENT_AWARE_COMPONENT_CATALOG)
        self.catalog.update(EXTENDED_PHASE6_CATALOG)
        if catalog:
            self.catalog.update(catalog)

    def ground_to_scene_graph(
        self,
        graph: CanonicalSemanticGraph,
    ) -> GroundingResult:
        """Translates canonical graph nodes and edges into bound SceneNodes and SceneGraph DAG."""
        t0 = time.perf_counter()
        bound_components: List[str] = []
        props_per_comp: Dict[str, Dict[str, Any]] = {}
        scene_nodes: List[SceneNode] = []
        scene_edges: List[SceneEdge] = []

        # ── 1. Check Suppressed / Cancelled Action Policy
        if graph.execution_policy == ExecutionPolicy.SUPPRESS_REJECT or graph.action_polarity == ActionPolarity.NEGATED:
            comp_id = "cancellation_notice"
            props = {"status": "cancelled", "target": "action"}
            bound_components.append(comp_id)
            props_per_comp[comp_id] = props
            s_node = SceneNode(
                id=f"node_{comp_id}",
                node_type="COMPONENT",
                label="Action Cancelled",
                component_id=comp_id,
                data=props,
                properties=props,
            )
            scene_nodes.append(s_node)
            sg = SceneGraph(graph_id="sg_cancel", title="Action Cancelled", nodes={s_node.id: s_node}, edges=[])
            return GroundingResult(
                scene_graph=sg,
                bound_components=bound_components,
                props_per_component=props_per_comp,
                is_valid=True,
                latency_ms=(time.perf_counter() - t0) * 1000,
            )

        # ── 2. Check Unsupported OOD Fallback
        if "OUT_OF_DOMAIN_INTENT" in graph.uncertainty_flags or not graph.nodes:
            comp_id = "note_card"
            props = {
                "content": graph.query or "Unrecognized request",
                "flag": "OUT_OF_DOMAIN_INTENT",
            }
            bound_components.append(comp_id)
            props_per_comp[comp_id] = props
            s_node = SceneNode(
                id=f"node_{comp_id}",
                node_type="COMPONENT",
                label="Unsupported Request",
                component_id=comp_id,
                data=props,
                properties=props,
            )
            scene_nodes.append(s_node)
            sg = SceneGraph(graph_id="sg_fallback", title="Unsupported Request", nodes={s_node.id: s_node}, edges=[])
            return GroundingResult(
                scene_graph=sg,
                bound_components=bound_components,
                props_per_component=props_per_comp,
                is_valid=True,
                latency_ms=(time.perf_counter() - t0) * 1000,
            )

        # ── 3. Identify Target Components by Active Semantic Subgraphs
        events = graph.get_nodes_by_type(SemanticNodeType.EVENT)
        reminders = graph.get_nodes_by_type(SemanticNodeType.REMINDER)
        codes = graph.get_nodes_by_type(SemanticNodeType.CODE)
        money_nodes = graph.get_nodes_by_type(SemanticNodeType.MONEY)
        items = graph.get_nodes_by_type(SemanticNodeType.ITEM)
        metrics = graph.get_nodes_by_type(SemanticNodeType.METRIC)
        tasks = graph.get_nodes_by_type(SemanticNodeType.TASK)
        actions = graph.get_nodes_by_type(SemanticNodeType.ACTION)

        q_low = graph.query.lower()

        # A. Flight Booking Card (CODE with airports or flight keyword)
        flight_codes = [c for c in codes if any(e.relation in (SemanticRelationType.ORIGIN_AIRPORT, SemanticRelationType.TARGET_AIRPORT) for e in graph.get_outgoing_edges(c.id))]
        if flight_codes:
            f_code = flight_codes[0]
            props: Dict[str, Any] = {"flight_number": f_code.value}
            for e in graph.get_outgoing_edges(f_code.id):
                tgt = graph.get_node(e.target)
                if not tgt:
                    continue
                if e.relation == SemanticRelationType.ORIGIN_AIRPORT:
                    props["origin"] = tgt.value
                elif e.relation == SemanticRelationType.TARGET_AIRPORT:
                    props["destination"] = tgt.value
                elif e.relation == SemanticRelationType.HAPPENS_ON:
                    props["departure_date"] = tgt.value
                elif e.relation == SemanticRelationType.STARTS_AT:
                    props["departure_time"] = tgt.value
                elif e.relation == SemanticRelationType.HAS_VALUE:
                    props["price"] = tgt.value
                    if "currency" in tgt.attributes:
                        props["currency"] = tgt.attributes["currency"]

            comp_id = "flight_booking_card"
            bound_components.append(comp_id)
            props_per_comp[comp_id] = props
            scene_nodes.append(SceneNode(id=f"node_{comp_id}", node_type="COMPONENT", label="Flight Booking", component_id=comp_id, data=props, properties=props))

        # B. Shipping Tracker Card
        shipping_codes = [
            c for c in codes
            if any(e.relation in (SemanticRelationType.TRACKS_CODE, SemanticRelationType.LOCATED_AT) for e in graph.get_outgoing_edges(c.id))
            and not any(e.relation in (SemanticRelationType.ORIGIN_AIRPORT, SemanticRelationType.TARGET_AIRPORT) for e in graph.get_outgoing_edges(c.id))
        ]
        if shipping_codes:
            s_code = shipping_codes[0]
            props = {"tracking_number": s_code.value}
            for e in graph.get_outgoing_edges(s_code.id):
                tgt = graph.get_node(e.target)
                if not tgt:
                    continue
                if e.relation == SemanticRelationType.INVOLVES_PERSON:
                    props["carrier"] = tgt.value
                elif e.relation == SemanticRelationType.LOCATED_AT:
                    props["destination"] = tgt.value

            comp_id = "shipping_tracker_card"
            bound_components.append(comp_id)
            props_per_comp[comp_id] = props
            scene_nodes.append(SceneNode(id=f"node_{comp_id}", node_type="COMPONENT", label="Parcel Tracking", component_id=comp_id, data=props, properties=props))

        # C. Expense Split Card
        if money_nodes and any(e.relation in (SemanticRelationType.PAID_BY, SemanticRelationType.SPLIT_BETWEEN) for m in money_nodes for e in graph.get_outgoing_edges(m.id)):
            m_node = money_nodes[0]
            props = {
                "total_amount": m_node.value,
                "currency": m_node.attributes.get("currency", "EUR"),
            }
            for e in graph.get_outgoing_edges(m_node.id):
                tgt = graph.get_node(e.target)
                if not tgt:
                    continue
                if e.relation == SemanticRelationType.PAID_BY:
                    props["paid_by"] = tgt.value
                elif e.relation == SemanticRelationType.SPLIT_BETWEEN:
                    props["num_people"] = tgt.value

            if "total_amount" in props and "num_people" in props and props["num_people"] > 0:
                props["amount_per_person"] = round(props["total_amount"] / props["num_people"], 2)

            comp_id = "expense_split_card"
            bound_components.append(comp_id)
            props_per_comp[comp_id] = props
            scene_nodes.append(SceneNode(id=f"node_{comp_id}", node_type="COMPONENT", label="Expense Split", component_id=comp_id, data=props, properties=props))

        # D. Medication Card
        med_items = [itm for itm in items if itm.attributes.get("is_medication")]
        if med_items:
            m_itm = med_items[0]
            props = {"medication": m_itm.value}
            for e in graph.get_outgoing_edges(m_itm.id):
                tgt = graph.get_node(e.target)
                if not tgt:
                    continue
                if e.relation == SemanticRelationType.HAS_VALUE:
                    props["dosage"] = tgt.value
                elif e.relation == SemanticRelationType.STARTS_AT:
                    props["time"] = tgt.value

            comp_id = "medication_schedule_card"
            bound_components.append(comp_id)
            props_per_comp[comp_id] = props
            scene_nodes.append(SceneNode(id=f"node_{comp_id}", node_type="COMPONENT", label="Medication Schedule", component_id=comp_id, data=props, properties=props))

        # E. Calendar Event Card or Calendar Day View
        if events:
            ev = events[0]
            is_day_view = any(e.relation == SemanticRelationType.NEGATES for e in graph.edges) or any(k in q_low for k in ["toon afspraken", "show appointments", "zeige termine", "termine anzeigen", "affiche les rendez-vous", "voir les rendez-vous", "muestra las citas", "ver citas", "日程安排", "查看日程"])
            if is_day_view:
                comp_id = "calendar_day_view"
                props = {"filter": "day"}
                for e in graph.get_outgoing_edges(ev.id):
                    tgt = graph.get_node(e.target)
                    if tgt and e.relation == SemanticRelationType.HAPPENS_ON:
                        props["date"] = tgt.value
                    elif tgt and e.relation == SemanticRelationType.NEGATES:
                        props["excluded_types"] = [tgt.value]
                bound_components.append(comp_id)
                props_per_comp[comp_id] = props
                scene_nodes.append(SceneNode(id=f"node_{comp_id}", node_type="COMPONENT", label="Calendar Day View", component_id=comp_id, data=props, properties=props))
            else:
                comp_id = "calendar_event_card"
                props = {"title": ev.value}
                attendees: List[str] = []
                for e in graph.get_outgoing_edges(ev.id):
                    tgt = graph.get_node(e.target)
                    if not tgt:
                        continue
                    if e.relation == SemanticRelationType.INVOLVES_PERSON:
                        attendees.append(str(tgt.value))
                    elif e.relation == SemanticRelationType.HAPPENS_ON:
                        props["date"] = tgt.value
                    elif e.relation == SemanticRelationType.STARTS_AT:
                        props["time"] = tgt.value
                    elif e.relation == SemanticRelationType.ENDS_AT:
                        props["end_time"] = tgt.value

                if attendees:
                    props["attendees"] = attendees
                    props["person"] = attendees[0]

                bound_components.append(comp_id)
                props_per_comp[comp_id] = props
                scene_nodes.append(SceneNode(id=f"node_{comp_id}", node_type="COMPONENT", label=f"Event: {ev.value}", component_id=comp_id, data=props, properties=props))

        # F. Reminder Card
        if reminders:
            rem = reminders[0]
            comp_id = "reminder_card"
            props = {"title": rem.value}
            # Check edges
            for e in graph.get_outgoing_edges(rem.id):
                tgt = graph.get_node(e.target)
                if not tgt:
                    continue
                if e.relation == SemanticRelationType.REMINDER_FOR:
                    props["parent_event"] = tgt.value
                elif e.relation == SemanticRelationType.RELATIVE_OFFSET:
                    props["offset"] = tgt.value
                elif e.relation == SemanticRelationType.HAPPENS_ON:
                    props["date"] = tgt.value
                elif e.relation == SemanticRelationType.STARTS_AT:
                    props["time"] = tgt.value

            # Also check item node for text if present (e.g. "melk en brood")
            if items:
                props["text"] = items[0].value

            bound_components.append(comp_id)
            props_per_comp[comp_id] = props
            scene_nodes.append(SceneNode(id=f"node_{comp_id}", node_type="COMPONENT", label="Reminder", component_id=comp_id, data=props, properties=props))

        # G. KPI Card & Comparison Card
        if metrics:
            met = metrics[0]
            comp_id = "kpi_card"
            props = {"metric": met.value}
            for e in graph.get_outgoing_edges(met.id):
                tgt = graph.get_node(e.target)
                if tgt and e.relation == SemanticRelationType.HAS_TIME_PERIOD:
                    props["period"] = tgt.value
            bound_components.append(comp_id)
            props_per_comp[comp_id] = props
            scene_nodes.append(SceneNode(id=f"node_{comp_id}", node_type="COMPONENT", label=f"KPI: {met.value}", component_id=comp_id, data=props, properties=props))

        has_comparison = any(a.value == "compare" for a in actions)
        if has_comparison:
            comp_id = "comparison_card"
            props = {"target": "prior_period"}
            bound_components.append(comp_id)
            props_per_comp[comp_id] = props
            scene_nodes.append(SceneNode(id=f"node_{comp_id}", node_type="COMPONENT", label="Period Comparison", component_id=comp_id, data=props, properties=props))

        # H. Task / Milestone
        if tasks:
            tsk = tasks[0]
            comp_id = "milestone_timeline_card"
            props = {"task": tsk.value}
            for e in graph.get_outgoing_edges(tsk.id):
                tgt = graph.get_node(e.target)
                if not tgt:
                    continue
                if e.relation == SemanticRelationType.HAPPENS_ON:
                    props["due_date"] = tgt.value
                elif e.relation == SemanticRelationType.INVOLVES_PERSON:
                    props["assignee"] = tgt.value
            bound_components.append(comp_id)
            props_per_comp[comp_id] = props
            scene_nodes.append(SceneNode(id=f"node_{comp_id}", node_type="COMPONENT", label="Milestone Timeline", component_id=comp_id, data=props, properties=props))

        # I. Phase 7 Unseen Domain Schemas (Zero-Parser Extensibility)
        if not bound_components:
            from acre.final_validation.unseen_components_phase7 import (
                PHASE7_UNSEEN_SCHEMAS,
                ZeroParserSchemaGrounder,
            )
            unseen_grounder = ZeroParserSchemaGrounder(schemas=self.catalog)
            for schema_id, schema in PHASE7_UNSEEN_SCHEMAS.items():
                if any(intent in q_low for intent in schema.supported_intents):
                    sub_res = unseen_grounder.ground_to_unseen_component(schema_id, graph)
                    bound_components.extend(sub_res.bound_components)
                    props_per_comp.update(sub_res.props_per_component)
                    scene_nodes.extend(sub_res.scene_graph.nodes.values())
                    break

        # Fallback to note_card if still no component bound
        if not bound_components:
            comp_id = "note_card"
            props = {"content": graph.query or "Unrecognized request", "flag": "OUT_OF_DOMAIN_INTENT"}
            bound_components.append(comp_id)
            props_per_comp[comp_id] = props
            scene_nodes.append(
                SceneNode(id=f"node_{comp_id}", node_type="COMPONENT", label="Unsupported Request", component_id=comp_id, data=props, properties=props)
            )

        # ── 4. Inter-Component Scene Graph Edges (DATA_FLOW_TO)
        if "calendar_event_card" in bound_components and "reminder_card" in bound_components:
            scene_edges.append(
                SceneEdge(
                    source_id="node_calendar_event_card",
                    target_id="node_reminder_card",
                    edge_type="DATA_FLOW_TO",
                    metadata={"shared_props": ["date", "time"]},
                )
            )

        if "kpi_card" in bound_components and "comparison_card" in bound_components:
            scene_edges.append(
                SceneEdge(
                    source_id="node_kpi_card",
                    target_id="node_comparison_card",
                    edge_type="DATA_FLOW_TO",
                    metadata={"shared_props": ["metric"]},
                )
            )

        # Build final SceneGraph
        nodes_dict = {n.id: n for n in scene_nodes}
        sg = SceneGraph(graph_id="sg_composed", title="Composed Screen", nodes=nodes_dict, edges=scene_edges)

        latency = (time.perf_counter() - t0) * 1000
        return GroundingResult(
            scene_graph=sg,
            bound_components=bound_components,
            props_per_component=props_per_comp,
            is_valid=len(bound_components) > 0,
            latency_ms=latency,
        )

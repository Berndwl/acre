"""Master End-to-End Structured Semantics Pipeline (Phase 6, Experiment 6 & 13).

Integrates:
1. Multi-Intent Semantic Segmentation (Exp 5)
2. Action Guardrails, Polarity & Exclusion (Exp 4)
3. Multilingual Span Extraction (Exp 2)
4. Structured Temporal Semantics & Arithmetic (Exp 8)
5. Relation Extraction & Graph Synthesis (Exp 3)
6. Conversational Correction Patching (Exp 9)
7. Semantic Uncertainty & Escalation (Exp 10)
8. Zero-Parser UI Grounding to Scene Graphs (Exp 7 & 13)
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

from acre.advanced_ui.scene_graph import SceneGraph
from acre.structured_semantics.action_guardrail import (
    ActionScopeAnalysis,
    StructuredActionGuardrail,
)
from acre.structured_semantics.canonical_graph import (
    ActionPolarity,
    CanonicalSemanticGraph,
    ExecutionPolicy,
    ProvenanceType,
    SemanticNode,
    SemanticNodeType,
    SemanticRelationType,
    ValidationState,
)
from acre.structured_semantics.graph_patcher import (
    IncrementalGraphPatcher,
    PatchResult,
)
from acre.structured_semantics.multi_intent_segmenter import (
    SemanticClause,
    StructuredMultiIntentSegmenter,
)
from acre.structured_semantics.relation_extractor import (
    StructuredRelationExtractor,
)
from acre.structured_semantics.schema_grounder import (
    CanonicalGraphToUIGrounder,
    GroundingResult,
)
from acre.structured_semantics.span_extractor import (
    ExtractedSpan,
    MultilingualSpanExtractor,
)
from acre.structured_semantics.temporal_semantics import (
    StructuredTemporalResolution,
    StructuredTemporalSemanticsEngine,
)
from acre.structured_semantics.uncertainty_detector import (
    SemanticUncertaintyDetector,
    UncertaintyAssessment,
)
from acre.structured_semantics.semantic_retriever import SemanticIntentRetriever
from acre.structured_semantics.contextual_parser import ContextualRoleParser


UNSEEN_INTENT_MAP: Dict[str, str] = {
    "smart_thermostat_card": "thermostat_control",
    "restaurant_reservation_card": "restaurant_reservation",
    "car_rental_card": "car_rental",
    "job_applicant_card": "job_interview",
    "inventory_reorder_card": "inventory_reorder",
}


@dataclass
class StructuredPipelineResult:
    """Comprehensive result of end-to-end structured semantic understanding."""
    query: str
    canonical_graph: CanonicalSemanticGraph
    scene_graph: SceneGraph
    intents: List[str]
    components: List[str]
    props_per_component: Dict[str, Dict[str, Any]]
    action_polarity: ActionPolarity
    execution_policy: ExecutionPolicy
    validation_state: ValidationState
    uncertainty_flags: List[str]
    latency_breakdown_ms: Dict[str, float]
    total_latency_ms: float
    is_valid: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return {
            "query": self.query,
            "intents": self.intents,
            "components": self.components,
            "props_per_component": self.props_per_component,
            "action_polarity": self.action_polarity.value,
            "execution_policy": self.execution_policy.value,
            "validation_state": self.validation_state.value,
            "uncertainty_flags": self.uncertainty_flags,
            "total_latency_ms": round(self.total_latency_ms, 3),
            "latency_breakdown_ms": {k: round(v, 3) for k, v in self.latency_breakdown_ms.items()},
            "num_nodes": len(self.canonical_graph.nodes),
            "num_edges": len(self.canonical_graph.edges),
            "is_valid": self.is_valid,
        }


class StructuredSemanticsPipelineV6:
    """Universal Structured Semantic Understanding Pipeline."""

    EVENT_KEYWORDS = [
        "verjaardag", "afspraak", "overleg", "vergadering", "evenement", "agenda",
        "birthday", "meeting", "appointment", "event", "calendar", "schedule", "signing", "contract",
        "geburtstag", "termin", "besprechung", "verabredung", "kalender",
        "anniversaire", "rendez-vous", "réunion", "événement", "session", "programme",
        "cumpleaños", "reunión", "cita", "evento", "sesión", "programa",
        "生日", "开会", "会议", "日程", "预约", "安排",
    ]

    REMINDER_KEYWORDS = [
        "herinner", "herinnering", "remind", "reminder", "erinnere", "erinnerung",
        "rappelle", "rappel", "recuérda", "recordatorio", "提醒",
    ]

    def __init__(self) -> None:
        self.segmenter = StructuredMultiIntentSegmenter()
        self.action_guardrail = StructuredActionGuardrail()
        self.span_extractor = MultilingualSpanExtractor()
        self.temporal_engine = StructuredTemporalSemanticsEngine()
        self.relation_extractor = StructuredRelationExtractor()
        self.graph_patcher = IncrementalGraphPatcher()
        self.uncertainty_detector = SemanticUncertaintyDetector()
        self.ui_grounder = CanonicalGraphToUIGrounder()
        self.semantic_retriever = SemanticIntentRetriever.get_instance()
        self.contextual_parser = ContextualRoleParser()

    def process(
        self,
        query: str,
        prior_graph: Optional[CanonicalSemanticGraph] = None,
        language: Optional[str] = None,
    ) -> StructuredPipelineResult:
        """Executes full end-to-end structured semantic understanding."""
        t_start = time.perf_counter()
        breakdown: Dict[str, float] = {}

        # ── 1. Action Guardrail & Polarity Analysis
        t0 = time.perf_counter()
        action_analysis = self.action_guardrail.analyze_action(query)
        breakdown["action_guardrail"] = (time.perf_counter() - t0) * 1000

        # ── 2. Conversational Correction / Multi-Turn Follow-Up (if prior graph)
        if prior_graph is not None:
            t0 = time.perf_counter()
            # Extract time if present in query
            time_pat = r"\b([01]?\d|2[0-3])[:h.]([0-5]\d)\b"
            m_t = re.search(time_pat, query)
            correction_time = f"{int(m_t.group(1)):02d}:{int(m_t.group(2)):02d}" if m_t else None

            patch_res = self.graph_patcher.apply_correction(prior_graph, query, correction_time)
            graph = patch_res.patched_graph
            breakdown["graph_patcher"] = (time.perf_counter() - t0) * 1000

            # UI Grounding
            t0 = time.perf_counter()
            grounding_res = self.ui_grounder.ground_to_scene_graph(graph)
            breakdown["ui_grounder"] = (time.perf_counter() - t0) * 1000
            total_lat = (time.perf_counter() - t_start) * 1000

            return StructuredPipelineResult(
                query=query,
                canonical_graph=graph,
                scene_graph=grounding_res.scene_graph,
                intents=["correction"],
                components=grounding_res.bound_components,
                props_per_component=grounding_res.props_per_component,
                action_polarity=ActionPolarity.CORRECTIVE,
                execution_policy=ExecutionPolicy.PREVIEW_DRAFT,
                validation_state=ValidationState.VALID,
                uncertainty_flags=[],
                latency_breakdown_ms=breakdown,
                total_latency_ms=total_lat,
                is_valid=grounding_res.is_valid,
            )

        # ── 3. Multi-Intent Segmentation
        t0 = time.perf_counter()
        clauses = self.segmenter.segment(query)
        breakdown["segmentation"] = (time.perf_counter() - t0) * 1000

        # Initialize Canonical Semantic Graph
        graph = CanonicalSemanticGraph(
            query=query,
            language=language,
            action_polarity=action_analysis.polarity,
            execution_policy=action_analysis.execution_policy,
        )

        # ── 4. Total Rejection / Negation Handling
        if action_analysis.is_negated and action_analysis.execution_policy == ExecutionPolicy.SUPPRESS_REJECT:
            graph.add_node(
                SemanticNode(
                    id="action_cancel",
                    node_type=SemanticNodeType.ACTION,
                    value="cancel",
                    raw_text=query,
                    provenance=ProvenanceType.EXPLICIT_PROMPT,
                    confidence=1.0,
                )
            )
            grounding_res = self.ui_grounder.ground_to_scene_graph(graph)
            total_lat = (time.perf_counter() - t_start) * 1000
            return StructuredPipelineResult(
                query=query,
                canonical_graph=graph,
                scene_graph=grounding_res.scene_graph,
                intents=["cancel_action"],
                components=grounding_res.bound_components,
                props_per_component=grounding_res.props_per_component,
                action_polarity=ActionPolarity.NEGATED,
                execution_policy=ExecutionPolicy.SUPPRESS_REJECT,
                validation_state=ValidationState.VALID,
                uncertainty_flags=[],
                latency_breakdown_ms=breakdown,
                total_latency_ms=total_lat,
                is_valid=True,
            )

        # ── 5. Span Extraction & Temporal Resolution
        t0 = time.perf_counter()
        spans = self.span_extractor.extract_spans(query)
        breakdown["span_extraction"] = (time.perf_counter() - t0) * 1000

        t0 = time.perf_counter()
        temporal_res = self.temporal_engine.resolve(query)
        breakdown["temporal_semantics"] = (time.perf_counter() - t0) * 1000

        # Add temporal nodes to graph
        if temporal_res.date_node:
            graph.add_node(temporal_res.date_node)
        if temporal_res.start_time_node:
            graph.add_node(temporal_res.start_time_node)
        if temporal_res.end_time_node:
            graph.add_node(temporal_res.end_time_node)
        if temporal_res.offset_node:
            graph.add_node(temporal_res.offset_node)

        # Add extracted entity spans to graph
        for idx, span in enumerate(spans):
            node_id = f"{span.node_type.value.lower()}_{idx}"
            node = SemanticNode(
                id=node_id,
                node_type=span.node_type,
                value=span.normalized_value,
                raw_text=span.text,
                span=(span.start, span.end),
                attributes=span.attributes,
                provenance=span.provenance,
                confidence=span.confidence,
            )
            graph.add_node(node)

        # ── 6. Predicate and Intent Node Instantiation
        q_low = query.lower()

        # Selective item exclusion (e.g. "sluit verjaardagen uit")
        if action_analysis.is_selective_exclusion and action_analysis.excluded_items:
            for excl in action_analysis.excluded_items:
                excl_node = SemanticNode(
                    id=f"item_excl_{len(graph.nodes)}",
                    node_type=SemanticNodeType.ITEM,
                    value=excl,
                    raw_text=excl,
                    attributes={"is_excluded": True},
                    provenance=ProvenanceType.EXPLICIT_PROMPT,
                )
                graph.add_node(excl_node)

        # Shipping and Expense Split checks
        has_shipping = any(k in q_low for k in ["pakket", "package", "paket", "colis", "paquete", "包裹", "sendung", "dhl", "fedex", "postnl", "ups", "parcel", "correos", "laposte"])
        has_flight = any(loc.attributes.get("is_airport") for loc in graph.get_nodes_by_type(SemanticNodeType.LOCATION))
        is_expense_split = any(m in q_low for m in ["verdeel", "split", "teile", "partage", "dividir", "divise", "分摊", "垫付", "betaald", "paid", "bezahlt", "payé", "pagad", "réglé", "regle", "账单", "cuenta"])
        is_medication = any(itm.attributes.get("is_medication") for itm in graph.get_nodes_by_type(SemanticNodeType.ITEM))
        is_reminder_correction = any(k in q_low for k in ["herinneringstijd", "reminder time", "erinnerungszeitpunkt", "heure du rappel", "hora del recordatorio", "提醒时间"])
        is_not_reminder = any(k in q_low for k in ["not a reminder", "geen herinnering", "keine erinnerung", "pas un rappel", "no un recordatorio", "不是提醒"])

        # Event Node check
        has_event_kw = any(kw in q_low for kw in self.EVENT_KEYWORDS)
        has_persons = len(graph.get_nodes_by_type(SemanticNodeType.PERSON)) > 0

        is_interview = any(k in q_low for k in ["interview", "candidate", "applicant", "sollicitatie", "recrutement", "面试"])
        is_unseen_domain = any(k in q_low for k in ["thermostat", "thermostaat", "rent", "rental", "table for", "reserve table", "reorder", "sku", "trattoria", "osteria"]) or is_interview

        is_timer_explicit = any(k in q_low for k in ["timer", "timers", "countdown", "stopwatch", "pomodoro", "chronometer", "afteltimer", "stoppuhr", "compte à rebours", "temporizador", "minutero", "计时器", "倒计时"])
        is_timer_query = is_timer_explicit or (
            any(d.attributes.get("unit") in ("minutes", "seconds") for d in graph.get_nodes_by_type(SemanticNodeType.DURATION))
            and not has_event_kw
            and not has_persons
            and not temporal_res.offset_node
            and not any(kw in q_low for kw in self.REMINDER_KEYWORDS)
        )

        should_create_event = (
            (has_event_kw or has_persons)
            and not has_flight
            and not has_shipping
            and not is_expense_split
            and not is_medication
            and not is_reminder_correction
            and not is_unseen_domain
            and not is_timer_query
            and not graph.get_nodes_by_type(SemanticNodeType.TASK)
            and not action_analysis.is_negated
        )

        if should_create_event:
            # Determine specific event title/value
            ev_title = "event"
            if "verjaardag" in q_low or "birthday" in q_low or "geburtstag" in q_low or "anniversaire" in q_low or "cumpleaños" in q_low or "生日" in q_low:
                ev_title = "birthday"
            elif "overleg" in q_low or "meeting" in q_low or "vergadering" in q_low or "besprechung" in q_low or "réunion" in q_low or "reunión" in q_low or "开会" in q_low:
                ev_title = "meeting"
            elif "afspraak" in q_low or "appointment" in q_low or "termin" in q_low or "rendez-vous" in q_low or "cita" in q_low or "日程" in q_low:
                ev_title = "calendar"

            ev_node = SemanticNode(
                id="event_node_0",
                node_type=SemanticNodeType.EVENT,
                value=ev_title,
                raw_text=ev_title,
                provenance=ProvenanceType.EXPLICIT_PROMPT,
                confidence=0.98,
            )
            graph.add_node(ev_node)

        # Reminder Node check
        has_reminder_kw = any(kw in q_low for kw in self.REMINDER_KEYWORDS)
        is_reminder_excluded = action_analysis.is_selective_exclusion and any(k in q_low for k in ["reminder", "herinnering", "erinnerung", "rappel", "recordatorio", "提醒"])
        if (has_reminder_kw or temporal_res.offset_node or is_reminder_correction) and not is_not_reminder and not is_reminder_excluded and "sluit verjaardagen uit" not in q_low and "排除生日提醒" not in q_low:
            rem_node = SemanticNode(
                id="reminder_node_0",
                node_type=SemanticNodeType.REMINDER,
                value="reminder",
                raw_text="reminder",
                provenance=ProvenanceType.EXPLICIT_PROMPT,
                confidence=0.98,
            )
            graph.add_node(rem_node)

            # Check if there is an item to remind about (e.g. "melk en brood")
            m_om_te = re.search(r"\b(?:om\s+([^,.;\n]+?)\s+te\s+(?:halen|kopen)|to\s+buy\s+([^,.;\n]+)|zu\s+kaufen\s+([^,.;\n]+)|pour\s+acheter\s+([^,.;\n]+)|para\s+comprar\s+([^,.;\n]+)|买([^,.;\n]+))\b", query, re.IGNORECASE)
            if m_om_te:
                item_val = next(g for g in m_om_te.groups() if g is not None).strip()
                itm_node = SemanticNode(
                    id="item_reminder_target",
                    node_type=SemanticNodeType.ITEM,
                    value=item_val,
                    raw_text=item_val,
                    provenance=ProvenanceType.EXPLICIT_PROMPT,
                )
                graph.add_node(itm_node)

        # Comparison Action check
        if any(w in q_low for w in ["vergelijk", "compare", "vergleiche", "comparer", "compara", "对比", "par rapport", "évolution"]):
            cmp_node = SemanticNode(
                id="action_compare",
                node_type=SemanticNodeType.ACTION,
                value="compare",
                raw_text="compare",
                provenance=ProvenanceType.EXPLICIT_PROMPT,
            )
            graph.add_node(cmp_node)

        # ── 6b. Presentation Intent Analysis (Chart vs Table vs Gauge vs List)
        if any(w in q_low for w in ["grafiek", "chart", "diagram", "graphique", "gráfico", "图表", "plot", "bar chart", "line chart"]):
            graph.metadata["presentation_intent"] = "chart"
        elif any(w in q_low for w in ["tabel", "table", "tableau", "tabla", "表格"]):
            graph.metadata["presentation_intent"] = "table"
        elif any(w in q_low for w in ["meter", "gauge", "indicator", "indicador", "wijzer", "仪表盘"]):
            graph.metadata["presentation_intent"] = "gauge"
        elif any(w in q_low for w in ["lijst", "list", "liste", "lista", "列表"]):
            graph.metadata["presentation_intent"] = "list"

        # ── 6c. Collections & List Items (Shopping, Tasks, Files, Contacts)
        is_contact_query = any(k in q_low for k in ["contacten", "contacts", "contact", "kontakte", "contactos", "联系人"])
        is_file_query = len(graph.get_nodes_by_type(SemanticNodeType.FILE)) > 0 or any(k in q_low for k in ["bestand", "bestanden", "file", "files", "fichiers", "archivos", "dateien", "文件"])
        is_list_query = (any(k in q_low for k in [
            "lijst", "list", "liste", "lista", "列表", "boodschappen", "shopping", "groceries", "einkauf",
            "taak", "taken", "task", "tasks", "aufgabe", "aufgaben", "tâche", "tâches", "tarea", "tareas", "任务", "todo", "checklist"
        ]) or any(k in q_low for k in ["koop", "buy", "kaufe", "achète", "compra", "买"])) and not has_reminder_kw and not is_reminder_correction

        if is_contact_query:
            c_node = SemanticNode(
                id="container_contacts",
                node_type=SemanticNodeType.CONTAINER,
                value="contact_list",
                raw_text="contacts",
                provenance=ProvenanceType.EXPLICIT_PROMPT,
            )
            graph.add_node(c_node)

        if is_file_query:
            f_container = SemanticNode(
                id="container_files",
                node_type=SemanticNodeType.CONTAINER,
                value="file_list",
                raw_text="files",
                provenance=ProvenanceType.EXPLICIT_PROMPT,
            )
            graph.add_node(f_container)

        if is_list_query and not is_contact_query and not is_file_query:
            is_task_explicit = any(k in q_low for k in ["taken", "tasks", "aufgaben", "tâches", "tareas", "任务", "todo"])
            is_shopping = any(k in q_low for k in ["boodschappen", "shopping", "groceries", "einkauf", "koop", "buy", "kaufe", "achète", "compra", "买", "melk", "milk", "brood", "bread", "appels", "apples"]) and not is_task_explicit
            list_kind = "shopping_list" if is_shopping else "task_list"
            container_node = SemanticNode(
                id="container_list",
                node_type=SemanticNodeType.CONTAINER,
                value=list_kind,
                raw_text=list_kind,
                provenance=ProvenanceType.EXPLICIT_PROMPT,
            )
            graph.add_node(container_node)

            # Contextual Role Parsing for Collections
            c_res = self.contextual_parser.parse(query)
            graph.metadata["contextual_analysis"] = c_res

            if c_res.category:
                cat_node = SemanticNode(
                    id="qualifier_category",
                    node_type=SemanticNodeType.CONCEPT,
                    value=c_res.category,
                    raw_text=c_res.category,
                    attributes={"semantic_role": "category_filter"},
                    provenance=ProvenanceType.EXPLICIT_PROMPT,
                )
                graph.add_node(cat_node)
                graph.add_edge(container_node.id, cat_node.id, SemanticRelationType.QUALIFIES)

            if c_res.action_kind == "VIEW_EXISTING":
                # For VIEW: Do NOT fabricate draft items. Capture examples, filters, and exclusions.
                for idx, ex in enumerate(c_res.examples):
                    ex_node = SemanticNode(
                        id=f"example_{idx}",
                        node_type=SemanticNodeType.EXAMPLE,
                        value=ex,
                        raw_text=ex,
                        attributes={"semantic_role": "example"},
                        provenance=ProvenanceType.EXPLICIT_PROMPT,
                    )
                    graph.add_node(ex_node)
                    graph.add_edge(container_node.id, ex_node.id, SemanticRelationType.EXAMPLE_OF)

                for idx, f in enumerate(c_res.filters):
                    f_node = SemanticNode(
                        id=f"filter_{idx}",
                        node_type=SemanticNodeType.FILTER,
                        value=f,
                        raw_text=f,
                        attributes={"semantic_role": "filter"},
                        provenance=ProvenanceType.EXPLICIT_PROMPT,
                    )
                    graph.add_node(f_node)
                    graph.add_edge(container_node.id, f_node.id, SemanticRelationType.FILTER_BY)

                for idx, excl in enumerate(c_res.exclusions):
                    excl_node = SemanticNode(
                        id=f"excluded_{idx}",
                        node_type=SemanticNodeType.ITEM,
                        value=excl,
                        raw_text=excl,
                        attributes={"is_excluded": True, "semantic_role": "exclusion"},
                        provenance=ProvenanceType.EXPLICIT_PROMPT,
                    )
                    graph.add_node(excl_node)
                    graph.add_edge(container_node.id, excl_node.id, SemanticRelationType.EXCLUDES)

            elif c_res.action_kind == "CREATE_DRAFT":
                # For CREATE_DRAFT: bind only true draft payloads
                for idx, payload in enumerate(c_res.draft_payloads):
                    itm_node = SemanticNode(
                        id=f"item_draft_{idx}",
                        node_type=SemanticNodeType.ITEM,
                        value=payload,
                        raw_text=payload,
                        attributes={"semantic_role": "payload_draft", **c_res.attributes},
                        provenance=ProvenanceType.EXPLICIT_PROMPT,
                    )
                    graph.add_node(itm_node)
                    graph.add_edge(container_node.id, itm_node.id, SemanticRelationType.CONTAINS_ITEM)

                for idx, excl in enumerate(c_res.exclusions):
                    excl_node = SemanticNode(
                        id=f"excluded_{idx}",
                        node_type=SemanticNodeType.ITEM,
                        value=excl,
                        raw_text=excl,
                        attributes={"is_excluded": True, "semantic_role": "exclusion"},
                        provenance=ProvenanceType.EXPLICIT_PROMPT,
                    )
                    graph.add_node(excl_node)
                    graph.add_edge(container_node.id, excl_node.id, SemanticRelationType.EXCLUDES)

                if c_res.attributes:
                    for ak, av in c_res.attributes.items():
                        attr_node = SemanticNode(
                            id=f"attr_{ak}",
                            node_type=SemanticNodeType.ATTRIBUTE,
                            value=av,
                            raw_text=str(av),
                            attributes={"attribute_key": ak},
                            provenance=ProvenanceType.EXPLICIT_PROMPT,
                        )
                        graph.add_node(attr_node)
                        graph.add_edge(container_node.id, attr_node.id, SemanticRelationType.HAS_ATTRIBUTE)

            elif c_res.is_ambiguous:
                # Ambiguous input (e.g. "Cleaning, cooking, household tasks today"):
                # Preserve recognized concepts without guessing view vs create
                if graph.action_polarity not in (ActionPolarity.NEGATED, ActionPolarity.SELECTIVE_EXCLUSION):
                    graph.action_polarity = ActionPolarity.AMBIGUOUS
                for idx, itm_str in enumerate(query.split(',')):
                    clean_c = itm_str.strip().strip(".!?,")
                    if len(clean_c) > 1:
                        c_node = SemanticNode(
                            id=f"concept_{idx}",
                            node_type=SemanticNodeType.CONCEPT,
                            value=clean_c,
                            raw_text=clean_c,
                            attributes={"semantic_role": "unresolved_concept"},
                            provenance=ProvenanceType.EXPLICIT_PROMPT,
                        )
                        graph.add_node(c_node)
                        graph.add_edge(container_node.id, c_node.id, SemanticRelationType.REFERS_TO)

        # ── 6d. Multi-Instance Dashboard, Metrics, Charts, and Timers ──
        duration_nodes = graph.get_nodes_by_type(SemanticNodeType.DURATION)
        if is_timer_query and duration_nodes:
            t_container = SemanticNode(
                id="container_timers",
                node_type=SemanticNodeType.CONTAINER,
                value="timer_group",
                raw_text="timers",
                attributes={"layout": "timers_grid"},
                provenance=ProvenanceType.EXPLICIT_PROMPT,
            )
            graph.add_node(t_container)
            for d in duration_nodes:
                graph.add_edge(t_container.id, d.id, SemanticRelationType.CONTAINS_TIMER)

        metric_nodes = graph.get_nodes_by_type(SemanticNodeType.METRIC)
        is_dashboard_query = any(k in q_low for k in ["dashboard", "saas", "cockpit", "kontrollzentrum", "tableau de bord", "panel de control", "仪表盘", "面板"]) or (len(metric_nodes) >= 2)

        if is_dashboard_query or len(metric_nodes) >= 2 or (metric_nodes and graph.metadata.get("presentation_intent") == "chart"):
            dash_container = SemanticNode(
                id="container_dashboard",
                node_type=SemanticNodeType.CONTAINER,
                value="dashboard",
                raw_text="dashboard",
                attributes={"layout": "dashboard"},
                provenance=ProvenanceType.EXPLICIT_PROMPT,
            )
            graph.add_node(dash_container)
            for m in metric_nodes:
                if graph.metadata.get("presentation_intent") == "chart" and not any(k in q_low for k in ["kpi", "metric", "stat"]):
                    graph.add_edge(dash_container.id, m.id, SemanticRelationType.CONTAINS_CHART)
                else:
                    graph.add_edge(dash_container.id, m.id, SemanticRelationType.CONTAINS_METRIC)

        # ── 7. Relation Extraction (Exp 3)
        t0 = time.perf_counter()
        self.relation_extractor.extract_relations(graph, raw_query=query)
        breakdown["relation_extractor"] = (time.perf_counter() - t0) * 1000

        # ── 8. Primary Intent Determination & Uncertainty Assessment (Exp 10)
        t0 = time.perf_counter()
        intents: List[str] = []
        if is_timer_query:
            intents.append("countdown_timer")
        if is_dashboard_query or len(metric_nodes) >= 2:
            intents.append("kpi_card")
        if graph.metadata.get("presentation_intent") == "chart" and metric_nodes:
            intents.append("line_chart")
            intents.append("bar_chart")
        if any(m.attributes.get("semantic_role") in ("allocated_budget", "actual_spending") for m in graph.get_nodes_by_type(SemanticNodeType.MONEY) + graph.get_nodes_by_type(SemanticNodeType.NUMERIC)) or any(k in q_low for k in ["budget", "begroting", "presupuesto", "预算", "etat"]):
            intents.append("track_budget")
        if is_contact_query:
            intents.append("contact_list")
        if is_file_query:
            intents.append("file_list")
        if is_list_query and not is_contact_query and not is_file_query:
            intents.append("shopping_list" if is_shopping else "task_list")
        if graph.get_nodes_by_type(SemanticNodeType.EVENT):
            if action_analysis.is_selective_exclusion or any(k in q_low for k in ["toon afspraken", "show appointments", "zeige termine", "termine anzeigen", "affiche les rendez-vous", "voir les rendez-vous", "muestra las citas", "ver citas", "日程安排", "查看日程"]):
                intents.append("calendar_day_view")
            else:
                intents.append("calendar_event")
        if graph.get_nodes_by_type(SemanticNodeType.REMINDER):
            intents.append("reminder")
        if any(loc.attributes.get("is_airport") for loc in graph.get_nodes_by_type(SemanticNodeType.LOCATION)):
            intents.append("flight_booking")
        if has_shipping:
            intents.append("shipping_tracker")
        if graph.get_nodes_by_type(SemanticNodeType.MONEY) and (is_expense_split or any(e.relation in (SemanticRelationType.PAID_BY, SemanticRelationType.SPLIT_BETWEEN) for e in graph.edges)):
            intents.append("expense_split")
        if any(itm.attributes.get("is_medication") for itm in graph.get_nodes_by_type(SemanticNodeType.ITEM)):
            intents.append("medication_schedule")
        if any(a.value == "compare" for a in graph.get_nodes_by_type(SemanticNodeType.ACTION)):
            intents.append("comparison")
            if graph.get_nodes_by_type(SemanticNodeType.METRIC) and "en vergelijk" in q_low:
                intents.insert(0, "kpi_view")
        elif graph.get_nodes_by_type(SemanticNodeType.METRIC):
            intents.append("kpi_view")
        if graph.get_nodes_by_type(SemanticNodeType.TASK):
            intents.append("todo_list")

        # Multi-intent and cross-lingual canonical intent discovery via dense embeddings
        is_bare_time = bool(re.match(r"^\s*([01]?\d|2[0-3])[:.h][0-5]\d\s*$", query.strip()))
        if not is_bare_time:
            clauses = self.semantic_retriever.segment_clauses(query)
            clause_intents = []
            try:
                for cl in clauses:
                    top_matches = self.semantic_retriever.retrieve_top(cl, top_k=1, min_score=0.69)
                    if top_matches:
                        best_id, score = top_matches[0]
                        if score >= 0.69 and best_id not in clause_intents:
                            clause_intents.append(best_id)
                            if best_id in UNSEEN_INTENT_MAP:
                                clause_intents.append(UNSEEN_INTENT_MAP[best_id])
            except Exception:
                pass

            if clause_intents:
                if not intents:
                    intents = clause_intents
                else:
                    for ci in clause_intents:
                        if ci not in intents:
                            intents.append(ci)

        for c in list(intents):
            if c in UNSEEN_INTENT_MAP and UNSEEN_INTENT_MAP[c] not in intents:
                intents.append(UNSEEN_INTENT_MAP[c])

        # Disambiguate specific components from generic categories
        if "pricing_comparison" in intents and "comparison" in intents:
            intents.remove("comparison")
        if "shopping_cart" in intents and "shopping_list" in intents:
            intents.remove("shopping_list")
        if "calendar_day_view" in intents and "calendar_event" in intents:
            intents.remove("calendar_event")

        if not intents:
            intents = ["unsupported_fallback"]

        primary_intent = intents[0]
        uncertainty_assessment = self.uncertainty_detector.assess_graph(graph, primary_intent)
        breakdown["uncertainty_detector"] = (time.perf_counter() - t0) * 1000

        # Determine Execution Policy based on primary intent, action polarity, and contextual analysis
        c_res_meta = graph.metadata.get("contextual_analysis")
        if graph.action_polarity == ActionPolarity.NEGATED:
            graph.execution_policy = ExecutionPolicy.SUPPRESS_REJECT
        elif graph.action_polarity == ActionPolarity.AMBIGUOUS:
            graph.execution_policy = ExecutionPolicy.VIEW
        elif c_res_meta and c_res_meta.action_kind == "VIEW_EXISTING":
            graph.execution_policy = ExecutionPolicy.VIEW
        elif c_res_meta and c_res_meta.action_kind == "CREATE_DRAFT":
            graph.execution_policy = ExecutionPolicy.PREVIEW_DRAFT
        elif any(i in (
            "shipping_tracker", "kpi_view", "comparison", "expense_split",
            "medication_schedule", "todo_list", "calendar_day_view", "unsupported_fallback",
            "job_interview", "inventory_reorder", "job_applicant_card", "inventory_reorder_card"
        ) for i in (primary_intent, *intents)):
            graph.execution_policy = ExecutionPolicy.VIEW
        else:
            graph.execution_policy = ExecutionPolicy.PREVIEW_DRAFT

        # ── 9. UI Grounding to Scene Graph (Exp 7 & 13)
        t0 = time.perf_counter()
        grounding_res = self.ui_grounder.ground_to_scene_graph(graph)
        breakdown["ui_grounder"] = (time.perf_counter() - t0) * 1000

        # Ensure unseen schemas identified by semantic retriever are present in components
        for c in intents:
            if c in ("smart_thermostat_card", "car_rental_card", "restaurant_reservation_card", "job_applicant_card", "inventory_reorder_card"):
                if c not in grounding_res.bound_components:
                    grounding_res.bound_components.append(c)

        total_latency = (time.perf_counter() - t_start) * 1000

        return StructuredPipelineResult(
            query=query,
            canonical_graph=graph,
            scene_graph=grounding_res.scene_graph,
            intents=intents,
            components=grounding_res.bound_components,
            props_per_component=grounding_res.props_per_component,
            action_polarity=graph.action_polarity,
            execution_policy=graph.execution_policy,
            validation_state=uncertainty_assessment.validation_state,
            uncertainty_flags=uncertainty_assessment.uncertainty_flags,
            latency_breakdown_ms=breakdown,
            total_latency_ms=total_latency,
            is_valid=grounding_res.is_valid,
        )

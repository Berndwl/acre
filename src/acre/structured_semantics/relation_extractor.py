"""Relation Extraction and Semantic Graph Synthesis (Phase 6, Experiment 3).

Connects extracted typed SemanticNode instances into a coherent CanonicalSemanticGraph
by predicting directed semantic relations:
- INVOLVES_PERSON: (Event/Task/Code) -> Person
- STARTS_AT / ENDS_AT: (Event/Reminder/Item/Code) -> Time
- HAPPENS_ON: (Event/Reminder/Task/Code) -> Date
- LOCATED_AT: (Event/Code) -> Location
- ORIGIN_AIRPORT / TARGET_AIRPORT: Code -> Location
- REMINDER_FOR: Reminder -> Event
- RELATIVE_OFFSET: Reminder -> Duration
- PAID_BY: Money -> Person
- SPLIT_BETWEEN: Money -> Numeric
- HAS_METRIC: Action -> Metric
- HAS_VALUE: Code -> Money, Item -> Numeric
- HAS_TIME_PERIOD: Metric -> Date
- TRACKS_CODE: Code -> Code
- NEGATES: Event -> Item
- CONDITIONAL_ON: Action/Event -> Condition
"""

from __future__ import annotations

import time
from typing import Any, Dict, List, Optional, Sequence, Tuple

from acre.structured_semantics.canonical_graph import (
    CanonicalSemanticGraph,
    SemanticEdge,
    SemanticNode,
    SemanticNodeType,
    SemanticRelationType,
)


class StructuredRelationExtractor:
    """Extracts directed semantic relations between typed nodes in a Canonical Semantic Graph."""

    def extract_relations(
        self,
        graph: CanonicalSemanticGraph,
        raw_query: Optional[str] = None,
    ) -> List[SemanticEdge]:
        """Infers and binds all directed relations among the graph's nodes."""
        t0 = time.perf_counter()
        q = (raw_query or graph.query or "").strip().lower()

        # Categorize existing nodes by type
        actions = graph.get_nodes_by_type(SemanticNodeType.ACTION)
        events = graph.get_nodes_by_type(SemanticNodeType.EVENT)
        reminders = graph.get_nodes_by_type(SemanticNodeType.REMINDER)
        tasks = graph.get_nodes_by_type(SemanticNodeType.TASK)
        items = graph.get_nodes_by_type(SemanticNodeType.ITEM)
        persons = graph.get_nodes_by_type(SemanticNodeType.PERSON)
        dates = graph.get_nodes_by_type(SemanticNodeType.DATE)
        times = graph.get_nodes_by_type(SemanticNodeType.TIME)
        durations = graph.get_nodes_by_type(SemanticNodeType.DURATION)
        locations = graph.get_nodes_by_type(SemanticNodeType.LOCATION)
        codes = graph.get_nodes_by_type(SemanticNodeType.CODE)
        money_nodes = graph.get_nodes_by_type(SemanticNodeType.MONEY)
        numerics = graph.get_nodes_by_type(SemanticNodeType.NUMERIC)
        metrics = graph.get_nodes_by_type(SemanticNodeType.METRIC)
        files = graph.get_nodes_by_type(SemanticNodeType.FILE)
        containers = graph.get_nodes_by_type(SemanticNodeType.CONTAINER)

        edges: List[SemanticEdge] = []

        # ── 1. Inter-Intent Relations: REMINDER_FOR & RELATIVE_OFFSET
        if reminders and events:
            for rem in reminders:
                for ev in events:
                    edges.append(
                        SemanticEdge(
                            source=rem.id,
                            relation=SemanticRelationType.REMINDER_FOR,
                            target=ev.id,
                            confidence=0.98,
                            provenance="RELATION_INFERENCE",
                        )
                    )
                for dur in durations:
                    edges.append(
                        SemanticEdge(
                            source=rem.id,
                            relation=SemanticRelationType.RELATIVE_OFFSET,
                            target=dur.id,
                            confidence=0.98,
                            provenance="RELATION_INFERENCE",
                        )
                    )

        # ── 2. EVENT Relations
        for ev in events:
            # INVOLVES_PERSON
            for p in persons:
                edges.append(
                    SemanticEdge(
                        source=ev.id,
                        relation=SemanticRelationType.INVOLVES_PERSON,
                        target=p.id,
                        confidence=0.97,
                        provenance="RELATION_INFERENCE",
                    )
                )

            # HAPPENS_ON
            for d in dates:
                edges.append(
                    SemanticEdge(
                        source=ev.id,
                        relation=SemanticRelationType.HAPPENS_ON,
                        target=d.id,
                        confidence=0.98,
                        provenance="RELATION_INFERENCE",
                    )
                )

            # STARTS_AT & ENDS_AT (Time intervals or single time)
            if len(times) == 2:
                # Interval: sort by span or attributes if available
                interval_start = next((t for t in times if t.attributes.get("is_interval_start")), times[0])
                interval_end = next((t for t in times if t.attributes.get("is_interval_end")), times[1])
                edges.append(
                    SemanticEdge(
                        source=ev.id,
                        relation=SemanticRelationType.STARTS_AT,
                        target=interval_start.id,
                        confidence=0.98,
                        provenance="RELATION_INFERENCE",
                    )
                )
                edges.append(
                    SemanticEdge(
                        source=ev.id,
                        relation=SemanticRelationType.ENDS_AT,
                        target=interval_end.id,
                        confidence=0.98,
                        provenance="RELATION_INFERENCE",
                    )
                )
            elif len(times) == 1:
                # Check if this time belongs to reminder in a multi-intent query
                is_correction_reminder_time = any(k in q for k in ["reminder time", "is de herinneringstijd", "erinnerungszeitpunkt", "heure du rappel", "hora del recordatorio", "提醒时间"])
                if not is_correction_reminder_time:
                    edges.append(
                        SemanticEdge(
                            source=ev.id,
                            relation=SemanticRelationType.STARTS_AT,
                            target=times[0].id,
                            confidence=0.97,
                            provenance="RELATION_INFERENCE",
                        )
                    )

            # NEGATES (Selective exclusion of item)
            for itm in items:
                if itm.attributes.get("is_excluded"):
                    edges.append(
                        SemanticEdge(
                            source=ev.id,
                            relation=SemanticRelationType.NEGATES,
                            target=itm.id,
                            confidence=0.96,
                            provenance="ACTION_GUARDRAIL",
                        )
                    )

        # ── 3. Standalone REMINDER Relations (when not linked to event)
        if reminders and not events:
            for rem in reminders:
                for d in dates:
                    edges.append(
                        SemanticEdge(
                            source=rem.id,
                            relation=SemanticRelationType.HAPPENS_ON,
                            target=d.id,
                            confidence=0.98,
                            provenance="RELATION_INFERENCE",
                        )
                    )
                for t_node in times:
                    edges.append(
                        SemanticEdge(
                            source=rem.id,
                            relation=SemanticRelationType.STARTS_AT,
                            target=t_node.id,
                            confidence=0.97,
                            provenance="RELATION_INFERENCE",
                        )
                    )

        # ── 4. Flight / Tracking CODE Relations
        for code in codes:
            # Check if this code represents a flight booking or package tracker
            airports = [loc for loc in locations if loc.attributes.get("is_airport")]
            general_locs = [loc for loc in locations if not loc.attributes.get("is_airport")]

            # Flight routes: ORIGIN_AIRPORT & TARGET_AIRPORT
            if len(airports) >= 2:
                # First airport is origin, second is destination
                edges.append(
                    SemanticEdge(
                        source=code.id,
                        relation=SemanticRelationType.ORIGIN_AIRPORT,
                        target=airports[0].id,
                        confidence=0.98,
                        provenance="RELATION_INFERENCE",
                    )
                )
                edges.append(
                    SemanticEdge(
                        source=code.id,
                        relation=SemanticRelationType.TARGET_AIRPORT,
                        target=airports[1].id,
                        confidence=0.98,
                        provenance="RELATION_INFERENCE",
                    )
                )
            elif locations:
                # Logistics destination
                edges.append(
                    SemanticEdge(
                        source=code.id,
                        relation=SemanticRelationType.LOCATED_AT,
                        target=locations[0].id,
                        confidence=0.96,
                        provenance="RELATION_INFERENCE",
                    )
                )

            # Package tracking self-link (when explicitly specified)
            if any(k in q for k in ["volg", "track", "colis", "paquete", "sendung", "追踪"]):
                edges.append(
                    SemanticEdge(
                        source=code.id,
                        relation=SemanticRelationType.TRACKS_CODE,
                        target=code.id,
                        confidence=0.99,
                        provenance="RELATION_INFERENCE",
                    )
                )

            # Carrier or Involved Person
            for p in persons:
                edges.append(
                    SemanticEdge(
                        source=code.id,
                        relation=SemanticRelationType.INVOLVES_PERSON,
                        target=p.id,
                        confidence=0.95,
                        provenance="RELATION_INFERENCE",
                    )
                )

            # Flight date and time
            for d in dates:
                edges.append(
                    SemanticEdge(
                        source=code.id,
                        relation=SemanticRelationType.HAPPENS_ON,
                        target=d.id,
                        confidence=0.97,
                        provenance="RELATION_INFERENCE",
                    )
                )
            for t_node in times:
                edges.append(
                    SemanticEdge(
                        source=code.id,
                        relation=SemanticRelationType.STARTS_AT,
                        target=t_node.id,
                        confidence=0.97,
                        provenance="RELATION_INFERENCE",
                    )
                )

            # Flight price / Value
            for m in money_nodes:
                edges.append(
                    SemanticEdge(
                        source=code.id,
                        relation=SemanticRelationType.HAS_VALUE,
                        target=m.id,
                        confidence=0.97,
                        provenance="RELATION_INFERENCE",
                    )
                )

        # ── 5. Expense Split Relations: PAID_BY & SPLIT_BETWEEN
        for m in money_nodes:
            # Check payer: PAID_BY Person
            for p in persons:
                edges.append(
                    SemanticEdge(
                        source=m.id,
                        relation=SemanticRelationType.PAID_BY,
                        target=p.id,
                        confidence=0.98,
                        provenance="RELATION_INFERENCE",
                    )
                )
            # Check participant count: SPLIT_BETWEEN Numeric
            for n in numerics:
                if n.attributes.get("semantic_role") == "count":
                    edges.append(
                        SemanticEdge(
                            source=m.id,
                            relation=SemanticRelationType.SPLIT_BETWEEN,
                            target=n.id,
                            confidence=0.98,
                            provenance="RELATION_INFERENCE",
                        )
                    )

        # ── 6. Analytics & KPI Relations: HAS_METRIC & HAS_TIME_PERIOD
        if metrics and (actions or any(w in q for w in ["vergelijk", "compare", "vergleiche", "comparer", "compara", "对比"])):
            target_actions = actions or [graph.get_node("action_compare")]
            for act in target_actions:
                if not act:
                    continue
                for met in metrics:
                    edges.append(
                        SemanticEdge(
                            source=act.id,
                            relation=SemanticRelationType.HAS_METRIC,
                            target=met.id,
                            confidence=0.97,
                            provenance="RELATION_INFERENCE",
                        )
                    )

        for met in metrics:
            for d in dates:
                edges.append(
                    SemanticEdge(
                        source=met.id,
                        relation=SemanticRelationType.HAS_TIME_PERIOD,
                        target=d.id,
                        confidence=0.96,
                        provenance="RELATION_INFERENCE",
                    )
                )

        # ── 7. Milestone & Task Relations: HAPPENS_ON & INVOLVES_PERSON
        for tsk in tasks:
            for d in dates:
                edges.append(
                    SemanticEdge(
                        source=tsk.id,
                        relation=SemanticRelationType.HAPPENS_ON,
                        target=d.id,
                        confidence=0.97,
                        provenance="RELATION_INFERENCE",
                    )
                )
            for p in persons:
                edges.append(
                    SemanticEdge(
                        source=tsk.id,
                        relation=SemanticRelationType.INVOLVES_PERSON,
                        target=p.id,
                        confidence=0.97,
                        provenance="RELATION_INFERENCE",
                    )
                )

        # ── 8. Medication / Prescription Relations: HAS_VALUE (Dosage) & STARTS_AT (Time)
        for itm in items:
            if itm.attributes.get("is_medication"):
                for num in numerics:
                    if num.attributes.get("semantic_role") == "dosage":
                        edges.append(
                            SemanticEdge(
                                source=itm.id,
                                relation=SemanticRelationType.HAS_VALUE,
                                target=num.id,
                                confidence=0.98,
                                provenance="RELATION_INFERENCE",
                            )
                        )
                for t_node in times:
                    edges.append(
                        SemanticEdge(
                            source=itm.id,
                            relation=SemanticRelationType.STARTS_AT,
                            target=t_node.id,
                            confidence=0.97,
                            provenance="RELATION_INFERENCE",
                        )
                    )

        # ── 9. Financial Roles: AMOUNT --HAS_ROLE--> ALLOCATED_BUDGET / ACTUAL_SPENDING
        for m_node in money_nodes + numerics:
            s_role = m_node.attributes.get("semantic_role")
            if s_role in ("allocated_budget", "actual_spending"):
                role_id = f"role_{s_role}"
                if not graph.get_node(role_id):
                    role_node = SemanticNode(
                        id=role_id,
                        node_type=SemanticNodeType.ROLE,
                        value=s_role,
                        raw_text=s_role,
                        confidence=1.0,
                    )
                    graph.add_node(role_node)
                edges.append(
                    SemanticEdge(
                        source=m_node.id,
                        relation=SemanticRelationType.HAS_ROLE,
                        target=role_id,
                        confidence=0.99,
                        provenance="SEMANTIC_SYNTACTIC_ATTACHMENT",
                    )
                )

        # ── 10. Measurement Relations: METRIC --MEASURES--> NUMERIC
        for met in metrics:
            for num in numerics:
                if num.attributes.get("semantic_role") == "measurement":
                    edges.append(
                        SemanticEdge(
                            source=met.id,
                            relation=SemanticRelationType.MEASURES,
                            target=num.id,
                            confidence=0.98,
                            provenance="RELATION_INFERENCE",
                        )
                    )

        # ── 11. Collection & Container Relations: CONTAINER --CONTAINS_*--> ITEM/FILE/PERSON
        for container in containers:
            for itm in items:
                is_already_related = any(
                    (e.target == itm.id or e.source == itm.id)
                    for e in graph.edges + edges
                )
                if not itm.attributes.get("is_excluded") and itm.attributes.get("semantic_role") != "example" and not is_already_related:
                    edges.append(
                        SemanticEdge(
                            source=container.id,
                            relation=SemanticRelationType.CONTAINS_ITEM,
                            target=itm.id,
                            confidence=0.98,
                            provenance="COLLECTION_BINDING",
                        )
                    )
            for f_node in files:
                edges.append(
                    SemanticEdge(
                        source=container.id,
                        relation=SemanticRelationType.CONTAINS_FILE,
                        target=f_node.id,
                        confidence=0.98,
                        provenance="COLLECTION_BINDING",
                    )
                )
            for p in persons:
                edges.append(
                    SemanticEdge(
                        source=container.id,
                        relation=SemanticRelationType.CONTAINS_PERSON,
                        target=p.id,
                        confidence=0.98,
                        provenance="COLLECTION_BINDING",
                    )
                )

        # Deduplicate edges by (source, relation, target)
        unique_edges: List[SemanticEdge] = []
        seen_triples = set()
        for edge in edges:
            triple = (edge.source, edge.relation.value, edge.target)
            if triple not in seen_triples:
                seen_triples.add(triple)
                unique_edges.append(edge)

        # Attach edges to graph
        for edge in unique_edges:
            graph.edges.append(edge)

        graph.metadata["relation_extraction_latency_ms"] = (time.perf_counter() - t0) * 1000
        return unique_edges

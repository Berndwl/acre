"""Incremental Graph Patcher for Multi-Turn Conversational Corrections (Phase 6, Experiment 9 & Phase 7 Workstream C).

Enables non-destructive conversational slot corrections, additions, and updates:
- Resolves correction targets: time, date, attendees, amounts, locations, codes, thresholds
- Detaches invalidated relations and binds corrected relations
- Preserves all unaffected context entities and relations from prior turns
- Supports partial cancellation (e.g. cancel reminder while preserving event)
- Tracks provenance as USER_CORRECTION and increments graph versioning (v6.0 -> v6.1 -> v6.2)
"""

from __future__ import annotations

import copy
import re
import time
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

from acre.structured_semantics.canonical_graph import (
    ActionPolarity,
    CanonicalSemanticGraph,
    ExecutionPolicy,
    ProvenanceType,
    SemanticEdge,
    SemanticNode,
    SemanticNodeType,
    SemanticRelationType,
)
from acre.structured_semantics.span_extractor import (
    MultilingualSpanExtractor,
)
from acre.structured_semantics.temporal_semantics import (
    StructuredTemporalSemanticsEngine,
)


@dataclass
class PatchResult:
    patched_graph: CanonicalSemanticGraph
    modified_nodes: List[str]
    removed_edges: List[Tuple[str, str, str]]
    added_edges: List[Tuple[str, str, str]]
    latency_ms: float = 0.0


class IncrementalGraphPatcher:
    """Applies structured non-destructive patches to a CanonicalSemanticGraph."""

    def __init__(self) -> None:
        self.span_extractor = MultilingualSpanExtractor()
        self.temporal_engine = StructuredTemporalSemanticsEngine()

    def apply_correction(
        self,
        base_graph: CanonicalSemanticGraph,
        correction_query: str,
        correction_time_val: Optional[str] = None,
    ) -> PatchResult:
        """Applies a conversational correction query to an existing CanonicalSemanticGraph."""
        t0 = time.perf_counter()
        graph = CanonicalSemanticGraph.from_dict(base_graph.to_dict())
        graph.action_polarity = ActionPolarity.CORRECTIVE
        graph.execution_policy = ExecutionPolicy.PREVIEW_DRAFT

        # Update version: e.g. v6.0 -> v6.1 -> v6.2
        try:
            parts = graph.version.replace("v", "").split(".")
            graph.version = f"v{parts[0]}.{int(parts[1]) + 1}"
        except Exception:
            graph.version = "v6.1"

        modified_nodes: List[str] = []
        removed_edges: List[Tuple[str, str, str]] = []
        added_edges: List[Tuple[str, str, str]] = []

        q_low = correction_query.lower()

        # ── 1. Check Partial Cancellation (e.g. remove reminder, keep event)
        is_cancel_reminder = any(
            re.search(pat, q_low)
            for pat in [
                r"\b(?:verwijder|cancel|remove|lösche|supprime|elimina|删除|取消)\s+(?:de\s+|the\s+|das?\s+|le\s+|el\s+)?(?:herinnering|reminder|rappel|erinnerung|recordatorio|提醒)\b",
                r"\bgeen\s*herinnering\b",
                r"\bnot\s*a\s*reminder\b",
                r"\bkeine\s*erinnerung\b",
            ]
        )
        if is_cancel_reminder:
            rem_nodes = graph.get_nodes_by_type(SemanticNodeType.REMINDER)
            for rem in rem_nodes:
                graph.nodes.pop(rem.id, None)
                modified_nodes.append(rem.id)
                # Remove connected edges
                graph.edges = [e for e in graph.edges if e.source != rem.id and e.target != rem.id]

        # ── 2. Extract Spans and Temporal Info from Correction Query
        extracted_spans = self.span_extractor.extract_spans(correction_query)
        temporal_res = self.temporal_engine.resolve(correction_query)

        # ── 3. Time Slot Update
        time_pat = r"\b([01]?\d|2[0-3])[:h.]([0-5]\d)\b"
        m_t = re.search(time_pat, correction_query)
        new_time = correction_time_val or (f"{int(m_t.group(1)):02d}:{int(m_t.group(2)):02d}" if m_t else None)

        if new_time:
            time_nodes = graph.get_nodes_by_type(SemanticNodeType.TIME)
            if time_nodes:
                # Update first time node
                t_node = time_nodes[0]
                t_node.value = new_time
                t_node.provenance = ProvenanceType.USER_CORRECTION
                modified_nodes.append(t_node.id)
            else:
                new_t_node = SemanticNode(
                    id=f"time_{len(graph.nodes)}",
                    node_type=SemanticNodeType.TIME,
                    value=new_time,
                    raw_text=new_time,
                    provenance=ProvenanceType.USER_CORRECTION,
                )
                graph.add_node(new_t_node)
                events = graph.get_nodes_by_type(SemanticNodeType.EVENT)
                if events:
                    graph.add_edge(events[0].id, SemanticRelationType.STARTS_AT, new_t_node.id)

        # Check reassigning time slot from event to reminder
        if any(k in q_low for k in ["herinneringstijd", "reminder time", "niet de begintijd", "not the start time", "not event time"]):
            events = graph.get_nodes_by_type(SemanticNodeType.EVENT)
            times = graph.get_nodes_by_type(SemanticNodeType.TIME)
            reminders = graph.get_nodes_by_type(SemanticNodeType.REMINDER)
            if events and times:
                ev_id = events[0].id
                t_id = times[0].id
                # Detach STARTS_AT edge from EVENT to TIME
                graph.edges = [e for e in graph.edges if not (e.source == ev_id and e.target == t_id and e.relation == SemanticRelationType.STARTS_AT)]
                removed_edges.append((ev_id, SemanticRelationType.STARTS_AT.value, t_id))
                # Add reminder node if missing
                if not reminders:
                    rem_node = SemanticNode(id=f"rem_{len(graph.nodes)}", node_type=SemanticNodeType.REMINDER, value="reminder", raw_text="reminder")
                    graph.add_node(rem_node)
                    graph.add_edge(rem_node.id, SemanticRelationType.REMINDER_FOR, ev_id)
                    rem_id = rem_node.id
                else:
                    rem_id = reminders[0].id
                # Bind reminder STARTS_AT time
                graph.add_edge(rem_id, SemanticRelationType.STARTS_AT, t_id)
                added_edges.append((rem_id, SemanticRelationType.STARTS_AT.value, t_id))

        # ── 4. Offset Update (Reminder offset change e.g. 30 minutes before)
        if temporal_res.offset_node:
            offset_nodes = graph.get_nodes_by_type(SemanticNodeType.OFFSET) or [
                n for n in graph.get_nodes_by_type(SemanticNodeType.DURATION)
                if any(e.relation == SemanticRelationType.RELATIVE_OFFSET for e in graph.edges if e.target == n.id)
                or (isinstance(n.value, str) and n.value.startswith("-PT"))
            ]
            if offset_nodes:
                for off_node in offset_nodes:
                    off_node.value = temporal_res.offset_node.value
                    off_node.provenance = ProvenanceType.USER_CORRECTION
                    modified_nodes.append(off_node.id)
            else:
                graph.add_node(temporal_res.offset_node)

        # ── 5. Date Slot Update
        if temporal_res.date_node:
            date_nodes = graph.get_nodes_by_type(SemanticNodeType.DATE)
            if date_nodes:
                d_node = date_nodes[0]
                d_node.value = temporal_res.date_node.value
                d_node.provenance = ProvenanceType.USER_CORRECTION
                modified_nodes.append(d_node.id)
            else:
                graph.add_node(temporal_res.date_node)

        # ── 6. Person / Attendee Swap or Addition
        query_persons = [s.normalized_value for s in extracted_spans if s.node_type == SemanticNodeType.PERSON]
        if query_persons:
            is_addition = any(k in q_low for k in ["add", "füge", "voeg", "ajoute", "agrega", "添加"])
            existing_persons = graph.get_nodes_by_type(SemanticNodeType.PERSON)

            if is_addition:
                for p_name in query_persons:
                    p_node = SemanticNode(
                        id=f"person_{len(graph.nodes)}",
                        node_type=SemanticNodeType.PERSON,
                        value=p_name,
                        raw_text=p_name,
                        provenance=ProvenanceType.USER_CORRECTION,
                    )
                    graph.add_node(p_node)
                    events = graph.get_nodes_by_type(SemanticNodeType.EVENT)
                    if events:
                        graph.add_edge(events[0].id, SemanticRelationType.INVOLVES_PERSON, p_node.id)
                    modified_nodes.append(p_node.id)
            else:
                # Replacement (swap)
                m_from_to = re.search(r"\b(?:from|van|von|de|从)\s+([A-Za-z\u4e00-\u9fa5]+)\s+(?:to|naar|auf|zu|à|a|到)\s+([A-Za-z\u4e00-\u9fa5]+)\b", correction_query, re.IGNORECASE)
                m_instead = re.search(r"([A-Za-z\u4e00-\u9fa5]+)\s+(?:instead\s+of|in\s+plaats\s+van|en\s+lugar\s+de|au\s+lieu\s+de)\s+([A-Za-z\u4e00-\u9fa5]+)", correction_query, re.IGNORECASE)
                if m_from_to:
                    new_person_name = m_from_to.group(2).capitalize()
                elif m_instead:
                    cand = m_instead.group(1).capitalize()
                    replaced = m_instead.group(2).lower()
                    # Filter out non-person words or prioritize genuine extracted persons
                    valid_candidates = [p for p in query_persons if p.lower() != replaced]
                    if valid_candidates:
                        new_person_name = valid_candidates[0]
                    else:
                        new_person_name = cand
                else:
                    new_person_name = query_persons[0]

                if existing_persons:
                    # If this is specifically reassigning interviewer or payer
                    if "interviewer" in q_low and len(existing_persons) > 1:
                        p_node = existing_persons[1]
                    else:
                        p_node = existing_persons[0]
                    p_node.value = new_person_name
                    p_node.provenance = ProvenanceType.USER_CORRECTION
                    modified_nodes.append(p_node.id)
                else:
                    p_node = SemanticNode(
                        id=f"person_{len(graph.nodes)}",
                        node_type=SemanticNodeType.PERSON,
                        value=new_person_name,
                        raw_text=new_person_name,
                        provenance=ProvenanceType.USER_CORRECTION,
                    )
                    graph.add_node(p_node)

        # ── 7. Numerics & Counts (Party size, people, degrees, units)
        query_numerics = [s for s in extracted_spans if s.node_type == SemanticNodeType.NUMERIC]
        if query_numerics:
            new_num = query_numerics[0].normalized_value
            existing_numerics = graph.get_nodes_by_type(SemanticNodeType.NUMERIC)
            if existing_numerics:
                num_node = existing_numerics[0]
                num_node.value = new_num
                num_node.provenance = ProvenanceType.USER_CORRECTION
                modified_nodes.append(num_node.id)
            else:
                num_node = SemanticNode(
                    id=f"numeric_{len(graph.nodes)}",
                    node_type=SemanticNodeType.NUMERIC,
                    value=new_num,
                    raw_text=str(new_num),
                    provenance=ProvenanceType.USER_CORRECTION,
                )
                graph.add_node(num_node)

        # ── 7b. Durations (Rental days, stay length, appointment length)
        query_durations = [s for s in extracted_spans if s.node_type == SemanticNodeType.DURATION]
        if query_durations:
            new_dur = query_durations[0].normalized_value
            if not (isinstance(new_dur, str) and new_dur.startswith("-PT")):
                dur_nodes = [
                    d for d in graph.get_nodes_by_type(SemanticNodeType.DURATION)
                    if not (isinstance(d.value, str) and str(d.value).startswith("-PT"))
                ]
                if dur_nodes:
                    d_node = dur_nodes[0]
                    d_node.value = new_dur
                    d_node.provenance = ProvenanceType.USER_CORRECTION
                    modified_nodes.append(d_node.id)
                else:
                    d_node = SemanticNode(
                        id=f"duration_{len(graph.nodes)}",
                        node_type=SemanticNodeType.DURATION,
                        value=new_dur,
                        raw_text=str(new_dur),
                        provenance=ProvenanceType.USER_CORRECTION,
                    )
                    graph.add_node(d_node)
                    modified_nodes.append(d_node.id)
                if "rental" in q_low or "rent" in q_low or "rental_days" in graph.metadata:
                    try:
                        graph.metadata["rental_days"] = int(new_dur)
                    except (ValueError, TypeError):
                        pass

        # ── 8. Money Amount (Expense total update)
        query_money = [s for s in extracted_spans if s.node_type == SemanticNodeType.MONEY]
        if query_money:
            new_amt = query_money[0].normalized_value
            money_nodes = graph.get_nodes_by_type(SemanticNodeType.MONEY)
            if money_nodes:
                m_node = money_nodes[0]
                m_node.value = new_amt
                m_node.provenance = ProvenanceType.USER_CORRECTION
                modified_nodes.append(m_node.id)

        # ── 9. Locations (Pickup, Return, Destination)
        query_locs = [s for s in extracted_spans if s.node_type == SemanticNodeType.LOCATION]
        if query_locs:
            existing_locs = graph.get_nodes_by_type(SemanticNodeType.LOCATION)
            m_loc_instead = re.search(r"([A-Za-z]{3}|[A-Za-z]+)\s+(?:instead\s+of|in\s+plaats\s+van|en\s+lugar\s+de)\s+([A-Za-z]{3}|[A-Za-z]+)", correction_query, re.IGNORECASE)
            if m_loc_instead:
                target_loc = m_loc_instead.group(1).upper() if len(m_loc_instead.group(1)) == 3 else m_loc_instead.group(1).capitalize()
                if len(existing_locs) >= 2:
                    existing_locs[1].value = target_loc
                elif existing_locs:
                    existing_locs[0].value = target_loc
            elif any(k in q_low for k in ["return", "destination", "bestemming", "nach", "hacia"]):
                target_loc = query_locs[-1].normalized_value
                if len(existing_locs) >= 2:
                    existing_locs[1].value = target_loc
                elif existing_locs:
                    existing_locs[0].value = target_loc
                else:
                    graph.add_node(SemanticNode(id=f"loc_{len(graph.nodes)}", node_type=SemanticNodeType.LOCATION, value=target_loc, raw_text=target_loc))
            elif existing_locs:
                existing_locs[0].value = query_locs[0].normalized_value

        # ── 10. Codes (Flight code, SKU, Carrier, Dosage)
        query_codes = [s for s in extracted_spans if s.node_type == SemanticNodeType.CODE]
        if query_codes:
            new_code = query_codes[0].normalized_value
            code_nodes = graph.get_nodes_by_type(SemanticNodeType.CODE)
            if code_nodes:
                code_nodes[0].value = new_code
                modified_nodes.append(code_nodes[0].id)
            else:
                graph.add_node(SemanticNode(id=f"code_{len(graph.nodes)}", node_type=SemanticNodeType.CODE, value=new_code, raw_text=new_code))

        # Carrier updates (DHL, PostNL, FedEx)
        m_carr = re.search(r"\b(dhl|postnl|fedex|ups)\b(?:\s+(?:in\s+plaats\s+van|instead\s+of)\s+(dhl|postnl|fedex|ups))?", q_low)
        if m_carr:
            carr_val = m_carr.group(1)
            target_carrier = carr_val.upper() if carr_val in ["dhl", "ups"] else (carr_val.capitalize() if carr_val == "postnl" else "FedEx")
            for p in graph.get_nodes_by_type(SemanticNodeType.PERSON):
                if p.value.lower() in ["postnl", "dhl", "fedex", "ups"]:
                    p.value = target_carrier
                    modified_nodes.append(p.id)

        # ── 11. Domain Attribute Updates (Mode, Seating, Insurance, Period)
        # Thermostat mode
        for mode in ["eco", "heat", "cool"]:
            if mode in q_low:
                graph.metadata["mode"] = mode

        # Seating area
        for seat in ["terrace", "terras", "terraza", "outdoor", "indoor", "patio"]:
            if seat in q_low:
                graph.metadata["seating_area"] = "terrace" if seat in ["terras", "terraza", "patio"] else seat

        # Insurance
        if any(k in q_low for k in ["insurance", "verzekering", "assurance", "seguro"]):
            graph.metadata["insurance_included"] = True

        # Fiscal Period
        m_q = re.search(r"\b(Q[1-4])\b", correction_query, re.IGNORECASE)
        if m_q:
            new_q = m_q.group(1).upper()
            dates = [d for d in graph.get_nodes_by_type(SemanticNodeType.DATE) if d.value.startswith("Q")]
            if dates:
                dates[0].value = new_q
            else:
                graph.add_node(SemanticNode(id=f"period_{len(graph.nodes)}", node_type=SemanticNodeType.DATE, value=new_q, raw_text=new_q))

        # Comparison Action
        if any(k in q_low for k in ["compare", "vergelijk", "vergleiche", "comparer", "compara", "对比"]):
            if not any(a.value == "compare" for a in graph.get_nodes_by_type(SemanticNodeType.ACTION)):
                graph.add_node(SemanticNode(id="action_compare", node_type=SemanticNodeType.ACTION, value="compare", raw_text="compare"))

        latency = (time.perf_counter() - t0) * 1000
        return PatchResult(
            patched_graph=graph,
            modified_nodes=modified_nodes,
            removed_edges=removed_edges,
            added_edges=added_edges,
            latency_ms=latency,
        )

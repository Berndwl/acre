"""Unit and Regression Test Suite for ACRE Phase 6: Universal Structured Semantic Understanding.

Verifies:
- Canonical Semantic Graph schema, serialization, and Mermaid rendering (Exp 1)
- Multilingual span-based entity extraction and CJK boundary handling (Exp 2)
- Directed relation extraction and graph connectivity (Exp 3)
- Action guardrails, polarity, scope, and selective exclusions (Exp 4)
- Multi-intent clause segmentation and false-conjunction avoidance (Exp 5)
- Zero-parser schema-conditioned UI grounding (Exp 7 & 13)
- Temporal interval and relative offset semantics (Exp 8)
- Multi-turn conversational slot corrections and context preservation (Exp 9)
- Semantic uncertainty and out-of-distribution escalation (Exp 10)
- End-to-end pipeline consistency across all 6 languages (Exp 11)
"""

from __future__ import annotations

import pytest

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
from acre.structured_semantics.graph_patcher import IncrementalGraphPatcher
from acre.structured_semantics.multi_intent_segmenter import (
    StructuredMultiIntentSegmenter,
)
from acre.structured_semantics.pipeline_v6 import StructuredSemanticsPipelineV6
from acre.structured_semantics.relation_extractor import (
    StructuredRelationExtractor,
)
from acre.structured_semantics.schema_grounder import (
    CanonicalGraphToUIGrounder,
)
from acre.structured_semantics.span_extractor import (
    MultilingualSpanExtractor,
)
from acre.structured_semantics.temporal_semantics import (
    StructuredTemporalSemanticsEngine,
)
from acre.structured_semantics.uncertainty_detector import (
    SemanticUncertaintyDetector,
)


@pytest.fixture
def pipeline():
    return StructuredSemanticsPipelineV6()


def test_canonical_graph_schema_and_roundtrip():
    graph = CanonicalSemanticGraph(query="Meeting with Lisa on Friday at 10:00")
    ev = SemanticNode(id="ev_0", node_type=SemanticNodeType.EVENT, value="meeting")
    person = SemanticNode(id="p_0", node_type=SemanticNodeType.PERSON, value="Lisa")
    date_node = SemanticNode(id="d_0", node_type=SemanticNodeType.DATE, value="2026-10-16")
    time_node = SemanticNode(id="t_0", node_type=SemanticNodeType.TIME, value="10:00")

    graph.add_node(ev)
    graph.add_node(person)
    graph.add_node(date_node)
    graph.add_node(time_node)

    graph.add_edge(ev.id, SemanticRelationType.INVOLVES_PERSON, person.id)
    graph.add_edge(ev.id, SemanticRelationType.HAPPENS_ON, date_node.id)
    graph.add_edge(ev.id, SemanticRelationType.STARTS_AT, time_node.id)

    # Test dictionary serialization and roundtrip
    d = graph.to_dict()
    restored = CanonicalSemanticGraph.from_dict(d)
    assert len(restored.nodes) == 4
    assert len(restored.edges) == 3
    assert restored.get_node("ev_0").value == "meeting"

    # Test Mermaid representation
    mermaid = graph.to_mermaid()
    assert "flowchart TD" in mermaid
    assert "INVOLVES_PERSON" in mermaid
    assert "STARTS_AT" in mermaid


def test_span_extractor_multilingual():
    extractor = MultilingualSpanExtractor()

    # Codes and locations
    spans_en = extractor.extract_spans("Book flight KL1021 from AMS to LHR for 195 EUR")
    types_en = [s.node_type for s in spans_en]
    assert SemanticNodeType.CODE in types_en
    assert SemanticNodeType.LOCATION in types_en
    assert SemanticNodeType.MONEY in types_en

    # Chinese CJK boundary handling
    spans_zh = extractor.extract_spans("周五13:30和李娜开会，提前一小时提醒我")
    vals_zh = [s.normalized_value for s in spans_zh]
    assert "李娜" in vals_zh
    assert "-PT1H" in vals_zh

    # Currency and numeric dosage
    spans_med = extractor.extract_spans("Take Ibuprofen 400 mg twice daily at 09:00")
    assert any(s.node_type == SemanticNodeType.ITEM and s.normalized_value == "Ibuprofen" for s in spans_med)
    assert any(s.node_type == SemanticNodeType.NUMERIC and s.normalized_value == "400 mg" for s in spans_med)


def test_temporal_intervals_and_offsets():
    temporal = StructuredTemporalSemanticsEngine()

    # Time interval extraction: from 14:00 to 16:30
    res_int = temporal.resolve("Vergadering over twee dagen van 14:00 tot 16:30")
    assert res_int.date_node is not None
    assert res_int.date_node.value == "2026-10-18"
    assert res_int.start_time_node is not None
    assert res_int.start_time_node.value == "14:00"
    assert res_int.end_time_node is not None
    assert res_int.end_time_node.value == "16:30"

    # Relative reminder offset
    res_off = temporal.resolve("Meeting tomorrow at 14:30, remind me one hour before")
    assert res_off.offset_node is not None
    assert res_off.offset_node.value == "-PT1H"


def test_action_guardrail_polarity_and_scope():
    guardrail = StructuredActionGuardrail()

    # Total Rejection / Cancellation
    a_rej = guardrail.analyze_action("Niet doen, annuleer de afspraak onmiddellijk")
    assert a_rej.polarity == ActionPolarity.NEGATED
    assert a_rej.execution_policy == ExecutionPolicy.SUPPRESS_REJECT

    # German separable verb cancellation
    a_de_rej = guardrail.analyze_action("Nein, brich diesen Vorgang sofort ab")
    assert a_de_rej.polarity == ActionPolarity.NEGATED
    assert a_de_rej.execution_policy == ExecutionPolicy.SUPPRESS_REJECT

    # Selective Exclusion
    a_excl = guardrail.analyze_action("Toon afspraken van vrijdag maar sluit verjaardagen uit")
    assert a_excl.is_selective_exclusion is True
    assert "verjaardagen" in a_excl.excluded_items
    assert a_excl.polarity in (ActionPolarity.POSITIVE, ActionPolarity.SELECTIVE_EXCLUSION)

    # Conditional Action
    a_cond = guardrail.analyze_action("Als Lisa akkoord gaat, plan dan het overleg op maandag")
    assert a_cond.polarity == ActionPolarity.CONDITIONAL
    assert a_cond.is_conditional is True
    assert "Lisa akkoord gaat" in a_cond.condition_text


def test_multi_intent_segmenter():
    segmenter = StructuredMultiIntentSegmenter()

    # True multi-intent query
    clauses = segmenter.segment("Verjaardag Mike vrijdag om 13:30, maar herinner me een uur van tevoren")
    assert len(clauses) == 2
    assert clauses[0].is_primary is True
    assert clauses[1].is_dependent is True
    assert clauses[1].intent_hint == "reminder"

    # False-conjunction avoidance on noun lists (melk en brood)
    clauses_false = segmenter.segment("Herinner me morgenochtend om melk en biologisch brood te halen")
    assert len(clauses_false) == 1

    # False-conjunction avoidance on attendee list (Lisa and Mike)
    clauses_attendees = segmenter.segment("Meeting with Lisa and Mike tomorrow at 14:30")
    assert len(clauses_attendees) == 1


def test_relation_extractor():
    graph = CanonicalSemanticGraph(query="Verjaardag Mike vrijdag om 13:30, maar herinner me een uur van tevoren")
    ev = SemanticNode(id="ev_0", node_type=SemanticNodeType.EVENT, value="birthday")
    person = SemanticNode(id="p_0", node_type=SemanticNodeType.PERSON, value="Mike")
    date_node = SemanticNode(id="d_0", node_type=SemanticNodeType.DATE, value="2026-10-16")
    time_node = SemanticNode(id="t_0", node_type=SemanticNodeType.TIME, value="13:30")
    rem_node = SemanticNode(id="rem_0", node_type=SemanticNodeType.REMINDER, value="reminder")
    dur_node = SemanticNode(id="dur_0", node_type=SemanticNodeType.DURATION, value="-PT1H")

    for n in [ev, person, date_node, time_node, rem_node, dur_node]:
        graph.add_node(n)

    extractor = StructuredRelationExtractor()
    edges = extractor.extract_relations(graph)

    edge_tuples = [(e.source, e.relation.value, e.target) for e in edges]
    assert ("ev_0", "INVOLVES_PERSON", "p_0") in edge_tuples
    assert ("ev_0", "HAPPENS_ON", "d_0") in edge_tuples
    assert ("ev_0", "STARTS_AT", "t_0") in edge_tuples
    assert ("rem_0", "REMINDER_FOR", "ev_0") in edge_tuples
    assert ("rem_0", "RELATIVE_OFFSET", "dur_0") in edge_tuples


def test_multiturn_conversational_correction(pipeline):
    # Turn 1
    res1 = pipeline.process("Overleg met Lisa morgen om 13:30")
    assert "calendar_event_card" in res1.components
    t1_edges = [(res1.canonical_graph.get_node(e.source).node_type.value, e.relation.value, res1.canonical_graph.get_node(e.target).node_type.value) for e in res1.canonical_graph.edges]
    assert ("EVENT", "STARTS_AT", "TIME") in t1_edges

    # Turn 2: User correction
    res2 = pipeline.process(
        "Nee, 13:30 is de herinneringstijd, niet de begintijd van het overleg",
        prior_graph=res1.canonical_graph,
    )
    assert res2.action_polarity == ActionPolarity.CORRECTIVE
    t2_edges = [(res2.canonical_graph.get_node(e.source).node_type.value, e.relation.value, res2.canonical_graph.get_node(e.target).node_type.value) for e in res2.canonical_graph.edges]
    # Verify old event start time was detached and reminder time was bound
    assert ("EVENT", "STARTS_AT", "TIME") not in t2_edges
    assert ("REMINDER", "STARTS_AT", "TIME") in t2_edges
    # Verify context entities (attendee and date) were preserved
    assert ("EVENT", "INVOLVES_PERSON", "PERSON") in t2_edges
    assert ("EVENT", "HAPPENS_ON", "DATE") in t2_edges
    assert res2.canonical_graph.version == "v6.1"


def test_semantic_uncertainty_and_ood(pipeline):
    # OOD query
    res = pipeline.process("Onbekende actie: synchroniseer quantum velden met fotonen")
    assert "note_card" in res.components
    assert "OUT_OF_DOMAIN_INTENT" in res.uncertainty_flags
    assert res.validation_state == ValidationState.UNSUPPORTED


def test_zero_parser_unseen_components(pipeline):
    # 1. Flight booking
    res_flight = pipeline.process("Boek vlucht KL1021 van AMS naar LHR vertrek 2026-11-05 om 08:30 voor 195 EUR")
    assert "flight_booking_card" in res_flight.components
    props_f = res_flight.props_per_component["flight_booking_card"]
    assert props_f["flight_number"] == "KL1021"
    assert props_f["origin"] == "AMS"
    assert props_f["destination"] == "LHR"
    assert props_f["price"] == 195.0

    # 2. Shipping tracker
    res_ship = pipeline.process("Volg pakket 3S12345678 via PostNL naar Amsterdam")
    assert "shipping_tracker_card" in res_ship.components
    props_s = res_ship.props_per_component["shipping_tracker_card"]
    assert props_s["tracking_number"] == "3S12345678"
    assert props_s["carrier"] == "Postnl"

    # 3. Expense split
    res_exp = pipeline.process("Verdeel etentje van 120 euro over 4 personen betaald door Sarah")
    assert "expense_split_card" in res_exp.components
    props_e = res_exp.props_per_component["expense_split_card"]
    assert props_e["total_amount"] == 120.0
    assert props_e["num_people"] == 4
    assert props_e["amount_per_person"] == 30.0
    assert props_e["paid_by"] == "Sarah"

    # 4. Medication schedule
    res_med = pipeline.process("Take Ibuprofen 400 mg twice daily at 09:00 with food")
    assert "medication_schedule_card" in res_med.components
    props_m = res_med.props_per_component["medication_schedule_card"]
    assert props_m["medication"] == "Ibuprofen"
    assert props_m["dosage"] == "400 mg"
    assert props_m["time"] == "09:00"


def test_multilingual_pipeline_generalization(pipeline):
    # Dutch
    res_nl = pipeline.process("Verjaardag Mike vrijdag om 13:30, maar herinner me een uur van tevoren")
    assert set(res_nl.components) == {"calendar_event_card", "reminder_card"}

    # English
    res_en = pipeline.process("Meeting with Lisa and Mike tomorrow at 14:30, remind me one hour before")
    assert set(res_en.components) == {"calendar_event_card", "reminder_card"}

    # German
    res_de = pipeline.process("Termin mit Markus morgen um 11:00, aber erinnere mich 30 Minuten vorher")
    assert set(res_de.components) == {"calendar_event_card", "reminder_card"}

    # French
    res_fr = pipeline.process("Rendez-vous avec Pierre demain à 15:00, mais rappelle-moi une heure avant")
    assert set(res_fr.components) == {"calendar_event_card", "reminder_card"}

    # Spanish
    res_es = pipeline.process("Reunión con Carlos mañana a las 11:00, pero recuérdame una hora antes")
    assert set(res_es.components) == {"calendar_event_card", "reminder_card"}

    # Chinese
    res_zh = pipeline.process("周五13:30和李娜开会，但提前一小时提醒我")
    assert set(res_zh.components) == {"calendar_event_card", "reminder_card"}

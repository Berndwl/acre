"""Comprehensive Unit and Regression Test Suite for ACRE Research Phase 5.

Language-Agnostic and Wording-Independent Semantic Understanding Architecture.

Validates:
1. Language Dependency Audit (Exp 1).
2. Universal Temporal Understanding across 6 languages (NL, EN, DE, FR, ES, ZH) (Exp 4).
3. Universal Schema-Conditioned Entity Extraction for standard components (Exp 3).
4. Declarative Zero-Parser Extensibility on 5 unseen components (Exp 11).
5. Semantic Guardrails: Polarity, Negation, and Conversational Corrections (Exp 5).
6. Language-Neutral Multi-Intent Decomposition (Exp 6).
7. Cross-Lingual Provenance & Feedback Memory (Exp 12).
"""

from __future__ import annotations

import datetime
import pytest

from acre.intent_aware.schemas import EntityValue
from acre.universal_semantic.audit import LanguageDependencyAuditor
from acre.universal_semantic.decomposition import UniversalMultiIntentDecomposer
from acre.universal_semantic.feedback_memory import CrossLingualFeedbackMemory
from acre.universal_semantic.new_components import UNSEEN_COMPONENT_CATALOG, get_all_schemas
from acre.universal_semantic.schema_extractor import UniversalSchemaGuidedExtractor
from acre.universal_semantic.semantic_guardrails import SemanticGuardrails
from acre.universal_semantic.universal_temporal import UniversalTemporalResolver


# Fixed reference time for deterministic testing: 2026-10-16 (Friday) 09:00:00 CEST
REF_DATETIME = datetime.datetime(2026, 10, 16, 9, 0, 0)


def test_language_dependency_audit():
    """Exp 1: Audit detects fragile language dependencies across earlier codebase."""
    auditor = LanguageDependencyAuditor()
    summary = auditor.summary()
    assert summary["total_dependencies_audited"] >= 10
    assert summary["unnecessary_fragile_mechanisms_to_eliminate"] >= 8
    categories = [r.category for r in auditor.records]
    assert "EXACT_COMMAND_MAP" in categories
    assert "SYNONYM_DICT" in categories
    assert "TEMPORAL_LEXICON" in categories


def test_universal_temporal_multilingual_dates():
    """Exp 4: Two-stage universal temporal resolver across 6 languages without regex dictionaries."""
    resolver = UniversalTemporalResolver(ref_datetime=REF_DATETIME)

    # 1. Dutch: "vrijdag" (today is Friday 2026-10-16), "morgen" -> 2026-10-17, "overmorgen" -> 2026-10-18
    r_nl_today = resolver.resolve("vrijdag om 14:00")
    assert r_nl_today.resolved_date == "2026-10-16"
    assert r_nl_today.resolved_time == "14:00"

    r_nl_tom = resolver.resolve("morgen om 10:00")
    assert r_nl_tom.resolved_date == "2026-10-17"
    assert r_nl_tom.resolved_time == "10:00"

    r_nl_over = resolver.resolve("overmorgen")
    assert r_nl_over.resolved_date == "2026-10-18"

    # 2. English: "tomorrow at 15:30", "in 2 days"
    r_en_tom = resolver.resolve("tomorrow at 15:30")
    assert r_en_tom.resolved_date == "2026-10-17"
    assert r_en_tom.resolved_time == "15:30"

    r_en_in2 = resolver.resolve("meeting in 2 days at 11:00")
    assert r_en_in2.resolved_date == "2026-10-18"
    assert r_en_in2.resolved_time == "11:00"

    # 3. German: "morgen um 14:00 Uhr", "übermorgen"
    r_de = resolver.resolve("Freitag um 14:00 Uhr")
    assert r_de.resolved_date == "2026-10-16"
    assert r_de.resolved_time == "14:00"

    r_de_over = resolver.resolve("übermorgen um 09:30")
    assert r_de_over.resolved_date == "2026-10-18"
    assert r_de_over.resolved_time == "09:30"

    # 4. French: "demain à 16h00", "après-demain"
    r_fr = resolver.resolve("demain à 16h00")
    assert r_fr.resolved_date == "2026-10-17"
    assert r_fr.resolved_time == "16:00"

    r_fr_over = resolver.resolve("après-demain à 10h15")
    assert r_fr_over.resolved_date == "2026-10-18"
    assert r_fr_over.resolved_time == "10:15"

    # 5. Spanish: "mañana a las 17:00", "pasado mañana"
    r_es = resolver.resolve("mañana a las 17:00")
    assert r_es.resolved_date == "2026-10-17"
    assert r_es.resolved_time == "17:00"

    r_es_over = resolver.resolve("pasado mañana a las 12:00")
    assert r_es_over.resolved_date == "2026-10-18"
    assert r_es_over.resolved_time == "12:00"

    # 6. Chinese: "明天上午9:00", "后天下午14:30"
    r_zh = resolver.resolve("明天上午9:00")
    assert r_zh.resolved_date == "2026-10-17"
    assert r_zh.resolved_time == "09:00"

    r_zh_over = resolver.resolve("后天下午14:30")
    assert r_zh_over.resolved_date == "2026-10-18"
    assert r_zh_over.resolved_time == "14:30"


def test_schema_conditioned_entity_extraction_standard():
    """Exp 3: Universal schema-conditioned extraction on standard components."""
    schemas = get_all_schemas()
    extractor = UniversalSchemaGuidedExtractor(
        temporal_resolver=UniversalTemporalResolver(ref_datetime=REF_DATETIME)
    )

    # 1. Event detail card (calendar_event_card)
    res_event = extractor.extract(
        query="Schedule Team sync with Sarah on Friday at 14:00",
        target_schema=schemas["calendar_event_card"],
    )
    ent_event = {k: v.normalized_value for k, v in res_event.entities.items()}
    assert ent_event.get("date") == "2026-10-16"
    assert ent_event.get("time") == "14:00"

    # 2. KPI card
    res_kpi = extractor.extract(
        query="Display Q3 conversion rate reaching 4.85% with +12% growth",
        target_schema=schemas["kpi_card"],
    )
    ent_kpi = {k: v.normalized_value for k, v in res_kpi.entities.items()}
    assert "4.85" in str(ent_kpi.get("value"))

    # 3. Expense card
    res_chart = extractor.extract(
        query="Zeige Umsatzentwicklung für 2026 mit Ziel 250000 €",
        target_schema=schemas["expense_card"],
    )
    ent_chart = {k: v.normalized_value for k, v in res_chart.entities.items()}
    assert ent_chart.get("currency") in ("€", "EUR")


def test_unseen_components_declarative_extensibility():
    """Exp 11: Adding unseen components purely via declarative schema (Zero New Parsers)."""
    schemas = get_all_schemas()
    extractor = UniversalSchemaGuidedExtractor(
        temporal_resolver=UniversalTemporalResolver(ref_datetime=REF_DATETIME)
    )

    unseen_names = [
        "flight_booking_card",
        "shipping_tracker_card",
        "medication_schedule_card",
        "milestone_timeline_card",
        "expense_split_card",
    ]
    for name in unseen_names:
        assert name in schemas

    # 1. Flight booking card
    res_flight = extractor.extract(
        query="Book flight KL1021 from AMS to LHR departing 2026-11-05 at 08:30 for 195 EUR",
        target_schema=schemas["flight_booking_card"],
    )
    ent_flight = {k: v.normalized_value for k, v in res_flight.entities.items()}
    assert ent_flight.get("flight_number") == "KL1021"
    assert ent_flight.get("origin") == "AMS"
    assert ent_flight.get("destination") == "LHR"
    assert ent_flight.get("date") == "2026-11-05"
    assert ent_flight.get("time") == "08:30"

    # 2. Shipping tracker card
    res_ship = extractor.extract(
        query="Volg pakket 3S12345678 via PostNL naar Amsterdam, status onderweg",
        target_schema=schemas["shipping_tracker_card"],
    )
    ent_ship = {k: v.normalized_value for k, v in res_ship.entities.items()}
    assert ent_ship.get("tracking_number") == "3S12345678"

    # 3. Medication schedule card
    res_med = extractor.extract(
        query="Prendre Amoxicilline 500 mg deux fois par jour à 08:00 avec de l'eau",
        target_schema=schemas["medication_schedule_card"],
    )
    ent_med = {k: v.normalized_value for k, v in res_med.entities.items()}
    assert "Amoxicilline" in str(ent_med.get("medication_name"))

    # 4. Expense split card
    res_exp = extractor.extract(
        query="聚餐账单 120 EUR 由 Alice 垫付，3 人分摊",
        target_schema=schemas["expense_split_card"],
    )
    ent_exp = {k: v.normalized_value for k, v in res_exp.entities.items()}
    assert ent_exp.get("total_amount") == 120.0
    assert ent_exp.get("split_count") == 3


def test_semantic_guardrails_polarity_and_corrections():
    """Exp 5: Semantic polarity without language keyword lists."""
    guardrails = SemanticGuardrails()

    # 1. Normal positive action
    res_pos = guardrails.evaluate("Schedule appointment on Friday at 10:00")
    assert res_pos.is_negated is False
    assert res_pos.is_correction is False

    # 2. Pure rejection / cancellation
    res_neg_nl = guardrails.evaluate("Niet doen, annuleer dit onmiddellijk")
    assert res_neg_nl.is_negated is True

    res_neg_en = guardrails.evaluate("Do not create this event, cancel it")
    assert res_neg_en.is_negated is True

    res_neg_de = guardrails.evaluate("Nein, brich diesen Vorgang ab")
    assert res_neg_de.is_negated is True

    # 3. Conversational correction
    res_cor = guardrails.evaluate("No, 13:30 is the reminder time, not the start time")
    assert res_cor.is_correction is True
    assert res_cor.recommended_action == "APPLY_CORRECTION"


def test_language_neutral_clause_planner():
    """Exp 6: Multi-intent clause planner using punctuation rather than language conjunctions."""
    # Use deterministic / fast mode by passing initialized schemas
    planner = UniversalMultiIntentDecomposer()

    # 1. False conjunction test: "melk en brood" must NOT be split into multiple intents
    res_single = planner.decompose("Koop verse melk en biologisch brood in de supermarkt")
    assert res_single.is_multi_intent is False
    assert len(res_single.sub_plans) == 0

    # 2. Punctuation delimited multi-intent
    res_multi = planner.decompose(
        "Maak afspraak met Sarah op vrijdag om 14:00; Toon kwartaalomzet in grafiek"
    )
    assert len(res_multi.sub_plans) >= 2
    assert res_multi.is_multi_intent is True

    # 3. Multilingual punctuation decomposition (Chinese full-width semicolon)
    res_zh = planner.decompose("预订明天下午2点的会议；展示Q3销售额KPI卡片")
    assert len(res_zh.sub_plans) >= 2
    assert res_zh.is_multi_intent is True


def test_ephemeral_cross_lingual_memory():
    """Exp 12: Provenance tracking and cross-lingual correction application."""
    memory = CrossLingualFeedbackMemory()

    # Initial turn in Dutch
    memory.record_turn(
        raw_query="Verjaardag Mike vrijdag om 13:30",
        active_component="calendar_event_card",
        canonical_intent="calendar_event",
        bound_entities={
            "person": EntityValue(name="person", entity_type="str", raw_value="Mike", normalized_value="Mike", confidence=1.0),
            "time": EntityValue(name="time", entity_type="str", raw_value="13:30", normalized_value="13:30", confidence=1.0),
        },
        language="nl"
    )

    # User correction in English
    delta = memory.apply_correction(
        correction_query="No, change the time to 14:30",
        detected_correction_slots={"time": "14:30"},
    )
    assert delta.corrected_slots["time"] == "14:30"
    assert delta.preserved_slots.get("person") == "Mike"
    assert len(memory.turns) == 2
    assert memory.turns[-1].bound_entities["time"].normalized_value == "14:30"

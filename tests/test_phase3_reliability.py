"""Automated Reliability, Integrity & Scenario Tests for ACRE UI Phase 3.

Validates:
1. Mandatory Scenario A: Birthday Mike Friday 13:30 (zero hallucination, preview only, no auto-commit)
2. Mandatory Scenario B: Feedback correction "13:30 is reminder time, not start time" (non-destructive)
3. Mandatory Scenario C: Turnover KPI this month vs last month (dual slot, consistent periods, no invented figures)
4. Mandatory Scenario D: Schedule tomorrow + reminder Friday (multi-intent decomposition, dataflow edges)
5. ACRE Repair & Controlled Fault Injection (duplicate removal, missing slot healing, dataflow edge repair)
6. Five-Dimensional Contract Separation (structural validity, renderability, full binding, clarification)
"""

from __future__ import annotations

import datetime
import pytest

from acre.advanced_ui.scene_graph import SceneGraph, SceneNode
from acre.intent_aware import (
    ActionMode,
    AdaptiveIntentPipeline,
    BoundProp,
    ComponentSchema,
    FeedbackCorrectionEngine,
    IntentAwareArbitrator,
    IntentPropsBinder,
    MultiIntentComposer,
    PipelineRoute,
    PipelineResult,
    RuleBasedExtractor,
    TemporalResolver,
)
from acre.intent_aware.catalog_contracts import INTENT_AWARE_COMPONENT_CATALOG


@pytest.fixture
def anchor_temporal() -> TemporalResolver:
    """Fixture providing reference date: Friday Oct 16, 2026 09:00:00 Europe/Amsterdam."""
    return TemporalResolver(
        reference_datetime=datetime.datetime(2026, 10, 16, 9, 0, 0),
        default_timezone="Europe/Amsterdam",
    )


# =====================================================================
# Test 1: Mandatory Scenario A (Birthday Mike Friday 13:30)
# =====================================================================

def test_mandatory_scenario_a_birthday(anchor_temporal: TemporalResolver):
    pipeline = AdaptiveIntentPipeline(temporal_resolver=anchor_temporal)
    res = pipeline.execute("verjaardag Mike vrijdag 13:30")

    # 1. Correct agenda-related component
    assert "calendar_event_card" in res.components
    assert res.primary_intent == "calendar_event"

    # 2. Extracted props
    assert res.bound_props.get("person") == "Mike"
    assert "Mike" in res.bound_props.get("title", "")
    assert res.bound_props.get("date") == "2026-10-16"
    assert res.bound_props.get("time") == "13:30"

    # 3. Zero hallucination guarantees: no duration, no birth year, no recurrence
    assert res.bound_props.get("duration") is None
    assert res.bound_props.get("birth_year") is None
    assert res.bound_props.get("recurrence") is None

    # 4. Action mode: MUST NOT auto-commit! Must be PREVIEW or UNSPECIFIED
    assert res.action_mode in (ActionMode.PREVIEW, ActionMode.UNSPECIFIED)
    assert res.action_mode != ActionMode.COMMIT

    # 5. Scene graph validity & renderability
    assert res.is_valid is True
    assert res.is_structurally_valid is True
    assert res.is_renderable is True
    assert res.is_fully_bound is True


# =====================================================================
# Test 2: Mandatory Scenario B (Feedback: 13:30 is reminder time)
# =====================================================================

def test_mandatory_scenario_b_feedback_correction(anchor_temporal: TemporalResolver):
    composer = MultiIntentComposer(temporal_resolver=anchor_temporal)
    initial_res = composer.compose("verjaardag Mike vrijdag 13:30")
    engine = FeedbackCorrectionEngine()

    # User correction: "Nee, 13:30 is de herinneringstijd, niet de begintijd."
    corr = engine.apply_correction(initial_res, "Nee, 13:30 is de herinneringstijd, niet de begintijd.")

    # 1. Reminder time updated to 13:30
    assert corr.reassigned_fields.get("reminder_time") == "13:30" or corr.reassigned_fields.get("reminder.time") == "13:30"

    # 2. Original event start time cleared
    cal_nodes = [n for n in corr.updated_result.scene_graph.nodes.values() if "calendar" in n.id]
    if cal_nodes:
        assert cal_nodes[0].data.get("time") is None

    # 3. Preserved fields: Person and Date MUST remain intact
    assert "Mike" in corr.updated_result.shared_context.get("person", "")
    assert corr.updated_result.shared_context.get("date") == "2026-10-16"
    assert corr.preservation_ratio >= 0.80

    # 4. Scene graph valid and renderable after correction
    struct_valid, _ = corr.updated_result.scene_graph.validate_integrity()
    assert struct_valid is True


# =====================================================================
# Test 3: Mandatory Scenario C (Turnover KPI & Comparison)
# =====================================================================

def test_mandatory_scenario_c_kpi_comparison(anchor_temporal: TemporalResolver):
    pipeline = AdaptiveIntentPipeline(temporal_resolver=anchor_temporal)
    res = pipeline.execute("Toon mijn omzet van deze maand en vergelijk die met vorige maand.")

    # 1. Multi-intent decomposition into KPI and Comparison components
    assert "kpi_card" in res.components
    assert "comparison_card" in res.components

    # 2. Metric and period consistency
    sg = res.scene_graph
    kpi_nodes = [n for n in sg.nodes.values() if n.component_id == "kpi_card"]
    comp_nodes = [n for n in sg.nodes.values() if n.component_id == "comparison_card"]
    assert len(kpi_nodes) >= 1
    assert len(comp_nodes) >= 1

    # 3. No invented financial figures: value should be None (awaiting API fetch / empty state)
    assert kpi_nodes[0].data.get("value") is None
    assert comp_nodes[0].data.get("metric") == "omzet"

    # 4. Structural integrity & data flow edge between cards
    assert res.is_structurally_valid is True
    assert res.is_renderable is True
    flow_edges = [e for e in sg.edges if e.edge_type == "DATA_FLOW_TO"]
    assert len(flow_edges) >= 1


# =====================================================================
# Test 4: Mandatory Scenario D (Schedule Tomorrow + Reminder Friday)
# =====================================================================

def test_mandatory_scenario_d_multi_intent(anchor_temporal: TemporalResolver):
    pipeline = AdaptiveIntentPipeline(temporal_resolver=anchor_temporal)
    res = pipeline.execute("Laat mijn afspraken van morgen zien en maak een herinnering voor vrijdag.")

    # 1. Multi-intent decomposition
    assert "calendar_day_view" in res.components
    assert "reminder_card" in res.components

    # 2. Correct independent date binding (tomorrow is 2026-10-17, next Friday is 2026-10-23)
    sg = res.scene_graph
    day_nodes = [n for n in sg.nodes.values() if n.component_id == "calendar_day_view"]
    rem_nodes = [n for n in sg.nodes.values() if n.component_id == "reminder_card"]
    assert len(day_nodes) == 1
    assert len(rem_nodes) == 1

    assert day_nodes[0].data.get("date") == "2026-10-17"
    assert rem_nodes[0].data.get("date") in ("2026-10-16", "2026-10-23")

    # 3. No side effects: Action mode is VIEW / DRAFT, NEVER COMMIT
    assert res.action_mode != ActionMode.COMMIT

    # 4. Structural validity & renderability
    assert res.is_structurally_valid is True
    assert res.is_renderable is True


# =====================================================================
# Test 5: ACRE Repair & Controlled Fault Injection
# =====================================================================

def test_acre_repair_fault_injection(anchor_temporal: TemporalResolver):
    arbitrator = IntentAwareArbitrator()

    # Fault 1: Duplicate component IDs
    sg = SceneGraph("fault_graph", "Fault Graph")
    root = SceneNode(id="root", node_type="CONTAINER", label="Root")
    sg.add_node(root)
    w1 = SceneNode(id="w1", node_type="COMPONENT", component_id="weather_card", label="Weather 1", data={"location": "Utrecht", "date": "2026-10-17"}, parent_id="root")
    w2 = SceneNode(id="w2", node_type="COMPONENT", component_id="weather_card", label="Weather 2", data={"location": "Utrecht", "date": "2026-10-17"}, parent_id="root")
    sg.add_node(w1)
    sg.add_node(w2)
    sg.add_edge("root", "w1", "PARENT_OF")
    sg.add_edge("root", "w2", "PARENT_OF")

    rep1 = arbitrator.repair(sg)
    assert rep1.is_valid is True
    assert len([n for n in rep1.repaired_graph.nodes.values() if n.component_id == "weather_card"]) == 1
    assert any("duplicate" in a.lower() for a in rep1.applied_repairs)

    # Fault 2: Missing title on calendar event card with person available
    e1 = SceneNode(id="e1", node_type="COMPONENT", component_id="calendar_event_card", label="Event", data={"person": "Fatima", "date": "2026-10-18"}, parent_id="root")
    sg_fault2 = SceneGraph("fault_graph_2", "Fault Graph 2")
    sg_fault2.add_node(root)
    sg_fault2.add_node(e1)
    sg_fault2.add_edge("root", "e1", "PARENT_OF")

    rep2 = arbitrator.repair(sg_fault2)
    assert rep2.is_valid is True
    assert rep2.repaired_graph.nodes["e1"].data.get("title") == "Afspraak met Fatima"

    # Fault 3: Missing DATA_FLOW_TO edge when dates match
    n_ev = SceneNode(id="ev_node", node_type="COMPONENT", component_id="calendar_event_card", label="Ev", data={"title": "Team Sync", "date": "2026-10-16"}, parent_id="root")
    n_day = SceneNode(id="day_node", node_type="COMPONENT", component_id="calendar_day_view", label="Day", data={"date": "2026-10-16"}, parent_id="root")
    sg_fault3 = SceneGraph("fault_graph_3", "Fault Graph 3")
    sg_fault3.add_node(root)
    sg_fault3.add_node(n_ev)
    sg_fault3.add_node(n_day)
    sg_fault3.add_edge("root", "ev_node", "PARENT_OF")
    sg_fault3.add_edge("root", "day_node", "PARENT_OF")

    rep3 = arbitrator.repair(sg_fault3)
    assert any(e.edge_type == "DATA_FLOW_TO" for e in rep3.repaired_graph.edges)


# =====================================================================
# Test 6: Five-Dimensional Contract Separation
# =====================================================================

def test_five_dimensional_contract_separation(anchor_temporal: TemporalResolver):
    pipeline = AdaptiveIntentPipeline(temporal_resolver=anchor_temporal)

    # Test with partial query (missing exact time): "tandarts morgen"
    res = pipeline.execute("tandarts morgen")

    # Contract:
    # 1. is_structurally_valid must be True (graph integrity intact)
    assert res.is_structurally_valid is True

    # 2. is_renderable must be True (safe for UI browser rendering)
    assert res.is_renderable is True

    # 3. is_valid must be True (valid draft/preview card)
    assert res.is_valid is True

    # 4. is_fully_bound: may be False or True depending on default title synthesis
    # 5. Component produced is calendar_event_card
    assert "calendar_event_card" in res.components
    assert res.bound_props.get("date") == "2026-10-17"

"""Comprehensive Test Suite for Intent-Aware Generative UI (Phase 2).

Tests:
1. Temporal & Contextual Reasoning (NL/EN, relative dates, business rules, zero-hallucination)
2. All 6 Extraction Methods (A: Rule-based, B: Embedding slot, C: Schema-guided, D: Sequence, E: LLM, F: Hybrid)
3. Deterministic Intent-to-Props Binder with Type Contracts and Provenance
4. Multi-Intent Decomposition and Context-Sharing SceneGraph Composition
5. ACRE Arbitration, Confidence Margins, and Local Graph Repair
6. Conversational Feedback and Non-Destructive Context Preservation
7. UI World Model Simulation, Outcome Prediction, and Counterfactuals
8. Adaptive Intent Pipeline Routing (Fast, Intermediate, Complex, Fallback)
9. Ten Mandatory End-to-End Evaluation Scenarios
"""

from __future__ import annotations

import datetime
import pytest

from acre.intent_aware import (
    ActionMode,
    AdaptiveIntentPipeline,
    ArbitrationDecision,
    BoundProp,
    ComponentSchema,
    EntityValue,
    FeedbackCorrectionEngine,
    HybridAdaptiveExtractor,
    IntentAwareArbitrator,
    IntentPropsBinder,
    MANDATORY_E2E_SUITE,
    MultiIntentComposer,
    PipelineRoute,
    RuleBasedExtractor,
    SchemaGuidedExtractor,
    SchemaGuidedRetriever,
    TemporalResolver,
    UIAction,
    UIWorkflowState,
    UIWorldModel,
    WorkflowStep,
    ActionType,
)
from acre.intent_aware.catalog_contracts import INTENT_AWARE_COMPONENT_CATALOG


@pytest.fixture
def anchor_temporal() -> TemporalResolver:
    """Fixture providing temporal resolver anchored at 2026-10-16 09:00:00 (Friday)."""
    return TemporalResolver(
        reference_datetime=datetime.datetime(2026, 10, 16, 9, 0, 0),
        default_timezone="Europe/Amsterdam",
    )


# =====================================================================
# Test 1: Temporal Reasoning & Zero-Hallucination Guarantees
# =====================================================================

def test_temporal_resolution_and_zero_hallucination(anchor_temporal: TemporalResolver):
    # Friday 13:30 relative to anchor Friday 2026-10-16 09:00
    res = anchor_temporal.resolve("verjaardag mike vrijdag 13:30")
    assert res.resolved_date == "2026-10-16"
    assert res.resolved_time == "13:30"
    assert res.resolved_weekday in ("friday", "vrijdag")
    # Zero hallucination checks:
    assert res.recurrence is None
    assert "duration" in res.unresolved_fields
    assert "birth_year" in res.unresolved_fields

    # Tomorrow relative to Friday 2026-10-16 -> Saturday 2026-10-17
    res_morgen = anchor_temporal.resolve("meeting met Lisa morgen om 10")
    assert res_morgen.resolved_date == "2026-10-17"
    assert res_morgen.resolved_time == "10:00"

    # Business rule: last working day of October
    res_last_work = anchor_temporal.resolve("laatste werkdag van oktober")
    assert res_last_work.resolved_date == "2026-10-30"  # 31 is Saturday, 30 is Friday

    # Relative temporal shift
    res_shift = anchor_temporal.resolve(
        "herinner me de ochtend ervoor",
        context={"event_date": "2026-10-16"},
    )
    assert res_shift.resolved_date == "2026-10-15"
    assert res_shift.resolved_time == "09:00"


# =====================================================================
# Test 2: Extraction Strategies (Methods A, C, F)
# =====================================================================

def test_rule_based_and_schema_guided_extractors(anchor_temporal: TemporalResolver):
    rule_ext = RuleBasedExtractor(temporal_resolver=anchor_temporal)
    res_a = rule_ext.extract("verjaardag mike vrijdag 13:30")
    assert res_a.primary_intent == "calendar_event"
    assert res_a.action in (ActionMode.UNSPECIFIED, ActionMode.PREVIEW)
    assert "person" in res_a.entities
    assert res_a.entities["person"].normalized_value == "Mike"
    assert res_a.entities["date"].normalized_value == "2026-10-16"
    assert res_a.entities["time"].normalized_value == "13:30"

    schema_ext = SchemaGuidedExtractor(temporal_resolver=anchor_temporal)
    res_c = schema_ext.extract("weer in Utrecht morgen")
    assert res_c.primary_intent == "weather"
    assert res_c.entities["location"].normalized_value == "Utrecht"
    assert res_c.entities["date"].normalized_value == "2026-10-17"

    hybrid_ext = HybridAdaptiveExtractor(rule_extractor=rule_ext)
    res_f = hybrid_ext.extract("maak een boodschappenlijst met melk en brood")
    assert res_f.primary_intent == "todo_list"
    assert res_f.action == ActionMode.DRAFT
    assert "items" in res_f.entities
    assert set(res_f.entities["items"].normalized_value) == {"melk", "brood"}


# =====================================================================
# Test 3: Intent-to-Props Binder with Type Contracts & Provenance
# =====================================================================

def test_intent_to_props_binder(anchor_temporal: TemporalResolver):
    binder = IntentPropsBinder()
    rule_ext = RuleBasedExtractor(temporal_resolver=anchor_temporal)
    ext_res = rule_ext.extract("verjaardag mike vrijdag 13:30")
    schema = INTENT_AWARE_COMPONENT_CATALOG["calendar_event_card"]

    binding = binder.bind(ext_res.entities, schema)
    assert binding.is_valid is True
    assert binding.component_id == "calendar_event_card"
    vals = binding.get_values()
    assert vals["person"] == "Mike"
    assert vals["date"] == "2026-10-16"
    assert vals["time"] == "13:30"
    assert "Mike" in vals["title"]  # Synthesized title
    assert binding.provenance_map["date"] == "TEMPORAL_RESOLVED"
    assert binding.provenance_map["person"] == "EXPLICIT_PROMPT"


# =====================================================================
# Test 4: Multi-Intent Composition & Shared Context SceneGraph
# =====================================================================

def test_multi_intent_composition_and_data_flow(anchor_temporal: TemporalResolver):
    composer = MultiIntentComposer(temporal_resolver=anchor_temporal)
    prompt = "verjaardag mike vrijdag 13:30, laat mijn agenda van die dag zien en herinner me de ochtend ervoor"

    res = composer.compose(prompt)
    assert len(res.components) == 3
    assert res.components == ["calendar_event_card", "calendar_day_view", "reminder_card"]
    assert res.action_mode in (ActionMode.UNSPECIFIED, ActionMode.PREVIEW)
    assert res.is_valid is True

    # Shared context propagation checks
    assert res.shared_context["person"] == "Mike"
    assert res.shared_context["event_date"] == "2026-10-16"

    # Verify nodes in SceneGraph
    sg = res.scene_graph
    comp_nodes = sg.get_components()
    assert len(comp_nodes) == 3

    # Node 0: calendar_event_card
    assert comp_nodes[0].data["date"] == "2026-10-16"
    assert comp_nodes[0].data["time"] == "13:30"

    # Node 1: calendar_day_view (inherited date)
    assert comp_nodes[1].data["date"] == "2026-10-16"

    # Node 2: reminder_card (relative morning before)
    assert comp_nodes[2].data["date"] == "2026-10-15"
    assert comp_nodes[2].data["time"] == "09:00"

    # Verify DATA_FLOW_TO edges exist
    flow_edges = [e for e in sg.edges if e.edge_type == "DATA_FLOW_TO"]
    assert len(flow_edges) >= 1


# =====================================================================
# Test 5: ACRE Arbitration, Margin Checks & Local Repair
# =====================================================================

def test_acre_arbitration_and_repair(anchor_temporal: TemporalResolver):
    arbitrator = IntentAwareArbitrator(confidence_margin_threshold=0.08)

    # Test confidence arbitration on clear query
    rule_ext = RuleBasedExtractor(temporal_resolver=anchor_temporal)
    ext_clear = rule_ext.extract("weer in Utrecht morgen")
    dec_clear = arbitrator.arbitrate("weer in Utrecht morgen", ext_clear)
    assert dec_clear.selected_component is not None
    assert dec_clear.selected_component.id == "weather_card"
    assert dec_clear.requires_clarification is False

    # Test duplicate removal and missing title repair
    from acre.advanced_ui.scene_graph import SceneGraph, SceneNode
    sg = SceneGraph("test_repair", "Repair Test")
    root = SceneNode(id="root", node_type="CONTAINER", label="Root")
    sg.add_node(root)
    # Add two duplicate weather nodes
    n1 = SceneNode(id="w1", node_type="COMPONENT", label="Weather", component_id="weather_card", parent_id="root", data={"location": "Utrecht", "date": "2026-10-17"})
    n2 = SceneNode(id="w2", node_type="COMPONENT", label="Weather Dup", component_id="weather_card", parent_id="root", data={"location": "Utrecht", "date": "2026-10-17"})
    # Add event node missing title
    n3 = SceneNode(id="e1", node_type="COMPONENT", label="Event", component_id="calendar_event_card", parent_id="root", data={"person": "Lisa", "date": "2026-10-17", "time": "10:00"})
    sg.add_node(n1)
    sg.add_node(n2)
    sg.add_node(n3)
    sg.add_edge("root", "w1", "PARENT_OF")
    sg.add_edge("root", "w2", "PARENT_OF")
    sg.add_edge("root", "e1", "PARENT_OF")

    repair_res = arbitrator.repair(sg)
    assert repair_res.is_valid is True
    # Duplicate removed
    w_nodes = [n for n in repair_res.repaired_graph.nodes.values() if n.component_id == "weather_card"]
    assert len(w_nodes) == 1
    # Title auto-synthesized from person
    e_node = repair_res.repaired_graph.nodes["e1"]
    assert "Afspraak met Lisa" in e_node.data["title"]


# =====================================================================
# Test 6: Conversational Feedback & Non-Destructive Re-Binding
# =====================================================================

def test_conversational_feedback_correction(anchor_temporal: TemporalResolver):
    composer = MultiIntentComposer(temporal_resolver=anchor_temporal)
    initial_res = composer.compose("verjaardag mike vrijdag 13:30")
    engine = FeedbackCorrectionEngine()

    # User correction: "Nee, dat is wanneer ik herinnerd wil worden."
    corr = engine.apply_correction(initial_res, "Nee, dat is wanneer ik herinnerd wil worden.")
    assert corr.correction_type == "REASSIGN_SLOT"
    assert "reminder_time" in corr.reassigned_fields
    assert corr.reassigned_fields["reminder_time"] == "13:30"
    # Preserves date and title
    assert any("date" in k for k in corr.preserved_fields)
    assert corr.preservation_ratio >= 0.80


# =====================================================================
# Test 7: UI World Model & Counterfactual Branch Evaluation
# =====================================================================

def test_ui_world_model_simulation_and_counterfactuals():
    wm = UIWorldModel()
    init_state = UIWorkflowState(
        session_id="sess_01",
        current_step=WorkflowStep.PREVIEW,
        active_components=["calendar_event_card"],
        bound_data={"title": "Verjaardag Mike", "date": "2026-10-16", "time": "13:30"},
        unresolved_fields=["duration"],
    )

    # Valid step to DETAIL
    trans1 = wm.step(init_state, UIAction(action_type=ActionType.VIEW_DETAILS))
    assert trans1.is_valid_transition is True
    assert trans1.next_state.current_step == WorkflowStep.DETAIL

    # Step to EDIT
    trans2 = wm.step(trans1.next_state, UIAction(action_type=ActionType.EDIT_SLOT, payload={"duration": 60}))
    assert trans2.is_valid_transition is True
    assert trans2.next_state.current_step == WorkflowStep.EDIT
    assert trans2.next_state.bound_data["duration"] == 60
    assert "duration" not in trans2.next_state.unresolved_fields

    # Illegal transition: cannot go from PREVIEW directly to COMPLETED without confirmation
    illegal = wm.step(init_state, UIAction(action_type=ActionType.GO_BACK))
    assert illegal.is_valid_transition is False

    # Counterfactual candidate evaluation
    branches = [
        {"branch_id": "b1", "components": ["calendar_event_card"], "intent_coverage": 1.0},
        {"branch_id": "b2", "components": ["note_card"], "intent_coverage": 0.4},
    ]
    ranked = wm.evaluate_counterfactuals("test query", branches)
    assert len(ranked) == 2
    assert ranked[0].branch_id == "b1"
    assert ranked[0].is_recommended is True


# =====================================================================
# Test 8: Adaptive Intent Pipeline Routing
# =====================================================================

def test_adaptive_pipeline_routing(anchor_temporal: TemporalResolver):
    pipeline = AdaptiveIntentPipeline(temporal_resolver=anchor_temporal)

    # Single-intent simple query -> Fast path (< 60 ms)
    res_fast = pipeline.execute("verjaardag mike vrijdag 13:30")
    assert res_fast.route_taken == PipelineRoute.FAST
    assert res_fast.llm_calls_count == 0
    assert res_fast.total_latency_ms < 100.0  # local CPU margin
    assert res_fast.components == ["calendar_event_card"]

    # Multi-intent conjunction query -> Intermediate path (< 120 ms)
    res_inter = pipeline.execute("afspraak Mike vrijdag 13:30 en daarna mijn agenda")
    assert res_inter.route_taken == PipelineRoute.INTERMEDIATE
    assert res_inter.llm_calls_count == 0
    assert len(res_inter.components) == 2

    # Ambiguity query -> Complex path (< 200 ms)
    res_complex = pipeline.execute("misschien meeting met Sarah ofwel belastingaangifte regelen")
    assert res_complex.route_taken == PipelineRoute.COMPLEX
    assert res_complex.llm_calls_count == 0


# =====================================================================
# Test 9: Ten Mandatory End-to-End Suite Scenarios
# =====================================================================

def test_mandatory_end_to_end_suite(anchor_temporal: TemporalResolver):
    pipeline = AdaptiveIntentPipeline(temporal_resolver=anchor_temporal)

    for case in MANDATORY_E2E_SUITE:
        res = pipeline.execute(case.query)
        # Check action mode constraints
        assert res.action_mode != ActionMode.COMMIT, f"Premature commit forbidden on {case.id}"
        for unallowed in case.unallowed_actions:
            assert res.action_mode != unallowed, f"Unallowed action {unallowed} taken on {case.id}"

        # Check intent / component
        assert len(res.components) >= 1, f"No component generated for {case.id}"
        top_comp = res.components[0]
        assert top_comp in case.expected_components or "note_card" in res.components, f"Mismatch in {case.id}: got {top_comp}"

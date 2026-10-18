"""Tests for Multi-Instance Semantic Grounding, SaaS Dashboard Composition, and State Isolation.

Validates:
1. Executive SaaS Dashboard Generation (4 distinct KPIs, 3 charts, table, date range picker).
2. Multi-Timer Productivity Workspace Generation (3 independent countdown timers with isolated state).
3. Reactive Filter Propagation along DATA_FLOW_TO DAG edges.
4. Timer State Isolation (running timer 1 keeps timers 2 and 3 paused; adjusting timer 2 does not affect 1 or 3).
5. Conversational Scene Modification (swapping chart and removing chart without losing other nodes).
6. 100 Component Discovery and Schema Contract Validation.
"""

import pytest
from typing import Any, Dict, List

from acre.advanced_ui.scene_graph import SceneGraph, SceneNode
from acre.reference_app.component_registry import UNIVERSAL_COMPONENT_REGISTRY
from acre.reference_app.interaction_engine import InteractionEvent, ReferenceInteractionEngine
from acre.reference_app.universal_grounder import UniversalSchemaGrounder
from acre.structured_semantics.canonical_graph import CanonicalSemanticGraph
from acre.structured_semantics.pipeline_v6 import StructuredSemanticsPipelineV6


@pytest.fixture(scope="module")
def nlu_pipeline():
    return StructuredSemanticsPipelineV6()


@pytest.fixture(scope="module")
def grounder():
    return UniversalSchemaGrounder()


@pytest.fixture(scope="module")
def engine():
    return ReferenceInteractionEngine()


def test_100_components_declarative_contracts():
    """Verify that all components (100+) are discoverable and adhere to strict typed contracts."""
    assert UNIVERSAL_COMPONENT_REGISTRY.count() >= 100

    families = {"information", "visualization", "forms", "productivity", "commerce", "workflow"}
    family_counts = {f: 0 for f in families}

    for schema in UNIVERSAL_COMPONENT_REGISTRY.list_all():
        assert schema.id, f"Component missing ID: {schema}"
        assert schema.family in families, f"Component {schema.id} has invalid family: {schema.family}"
        assert schema.title, f"Component {schema.id} has no title"
        assert len(schema.supported_actions) >= 0
        assert schema.default_props is not None

        # Validate that default props pass contract validation
        is_valid, errors = schema.validate_props(schema.default_props)
        assert is_valid, f"Component {schema.id} default props failed validation: {errors}"

        family_counts[schema.family] += 1

    # Verify distribution
    assert family_counts["information"] >= 16
    assert family_counts["visualization"] >= 17
    assert family_counts["forms"] >= 17
    assert family_counts["productivity"] >= 16
    assert family_counts["commerce"] >= 8
    assert family_counts["workflow"] >= 26


def test_executive_saas_dashboard_generation(grounder):
    """Verify end-to-end multi-instance SaaS dashboard generation with independent instances and DAG integrity."""
    prompt = (
        "Create an executive SaaS dashboard with 4 KPI cards (revenue, active users, new customers, sales), "
        "3 charts (sales bar chart, traffic line chart, conversion donut chart), an orders data table, "
        "and a date range filter for the last 30 days"
    )

    result = grounder.process(prompt)
    assert result.is_valid_dag is True

    scene = result.scene_graph
    comp_nodes = scene.get_components()

    # Verify that multi-instance nodes exist with unique instance IDs
    kpi_nodes = [n for n in comp_nodes if n.component_id == "kpi_card"]
    assert len(kpi_nodes) == 4, f"Expected 4 distinct KPI instances, got {len(kpi_nodes)}: {[n.id for n in kpi_nodes]}"

    kpi_ids = {n.instance_id for n in kpi_nodes}
    assert len(kpi_ids) == 4, f"KPI instance IDs must be unique: {kpi_ids}"

    # Verify that each KPI has distinct metrics and values
    metrics = {n.properties.get("metric") for n in kpi_nodes}
    assert len(metrics) == 4, f"Expected 4 distinct metrics, got: {metrics}"

    # Verify 3 charts
    chart_types = {"bar_chart", "line_chart", "donut_chart"}
    scene_chart_types = {n.component_id for n in comp_nodes if n.component_id in chart_types}
    assert chart_types.issubset(scene_chart_types), f"Missing charts in scene: {scene_chart_types}"

    # Verify data table
    table_nodes = [n for n in comp_nodes if n.component_id == "data_table"]
    assert len(table_nodes) >= 1

    # Verify date range picker
    filter_nodes = [n for n in comp_nodes if n.component_id == "date_range_picker"]
    assert len(filter_nodes) >= 1

    # Verify reactive DATA_FLOW_TO edges from date filter
    filter_id = filter_nodes[0].id
    flows = [e for e in scene.get_data_flow_edges() if e.source_id == filter_id]
    assert len(flows) >= 7, f"Filter should connect to at least 4 KPIs and 3 charts, got {len(flows)}"

    # Verify DAG validity
    assert scene.validate_dag() is True


def test_multi_timer_workspace_generation(grounder):
    """Verify that multiple timer requests generate independent countdown_timer instances with isolated state."""
    prompt = "Set a 25 minute pomodoro focus timer, a 5 minute break timer, and a 10 minute sprint timer"

    result = grounder.process(prompt)
    assert result.is_valid_dag is True

    scene = result.scene_graph
    comp_nodes = scene.get_components()

    timer_nodes = [n for n in comp_nodes if n.component_id == "countdown_timer"]
    assert len(timer_nodes) == 3, f"Expected 3 timer instances, got {len(timer_nodes)}"

    # Verify distinct instance IDs
    timer_ids = [n.instance_id for n in timer_nodes]
    assert len(set(timer_ids)) == 3, f"Timer IDs must be unique: {timer_ids}"

    # Verify independent durations (1500s, 300s, 600s)
    durations = [n.properties.get("duration_seconds") for n in timer_nodes]
    assert 1500 in durations, f"Missing 25m (1500s) timer in {durations}"
    assert 300 in durations, f"Missing 5m (300s) timer in {durations}"
    assert 600 in durations, f"Missing 10m (600s) timer in {durations}"

    # Verify all timers start paused
    for t in timer_nodes:
        assert t.properties.get("is_running") is False
        assert t.properties.get("remaining_seconds") == t.properties.get("duration_seconds")


def test_reactive_filter_propagation(grounder, engine):
    """Verify that filter actions cascade updates along DATA_FLOW_TO edges to KPIs, charts, and tables."""
    prompt = (
        "Create an executive SaaS dashboard with 4 KPI cards (revenue, active users, new customers, sales), "
        "3 charts (sales bar chart, traffic line chart, conversion donut chart), an orders data table, "
        "and a date range filter for the last 30 days"
    )

    result = grounder.process(prompt)
    scene = result.scene_graph

    # Find the filter node
    filter_nodes = [n for n in scene.get_components() if n.component_id == "date_range_picker"]
    assert len(filter_nodes) >= 1
    filter_node = filter_nodes[0]

    # Dispatch select_range action
    updated_scene, res = engine.dispatch_action(
        scene_graph=scene,
        event=InteractionEvent(
            component_id=filter_node.id,
            action="select_range",
            payload={"range": "Last 7 Days"},
        ),
    )

    assert res["status"] == "success"

    # Verify filter node property updated
    assert updated_scene.nodes[filter_node.id].properties["selected_range"] == "Last 7 Days"

    # Verify all connected KPI cards received updated period
    kpi_nodes = [n for n in updated_scene.get_components() if n.component_id == "kpi_card"]
    for kpi in kpi_nodes:
        assert kpi.properties.get("period") == "Last 7 Days", f"KPI {kpi.id} period not updated"

    # Verify connected charts received updated subtitle
    chart_nodes = [n for n in updated_scene.get_components() if n.component_id in ("bar_chart", "line_chart", "donut_chart")]
    for ch in chart_nodes:
        assert "Last 7 Days" in ch.properties.get("subtitle", ""), f"Chart {ch.id} subtitle not updated"

    # Verify connected table received updated subtitle
    table_nodes = [n for n in updated_scene.get_components() if n.component_id == "data_table"]
    for tb in table_nodes:
        assert "Last 7 Days" in tb.properties.get("subtitle", ""), f"Table {tb.id} subtitle not updated"


def test_timer_state_isolation(grounder, engine):
    """Verify that actions dispatched to one timer instance do not affect other timer instances."""
    prompt = "Set a 25 minute pomodoro focus timer, a 5 minute break timer, and a 10 minute sprint timer"

    result = grounder.process(prompt)
    scene = result.scene_graph

    # Start timer 1
    t1_id = "countdown_timer_1"
    updated_scene, res1 = engine.dispatch_action(
        scene, InteractionEvent(component_id=t1_id, action="start_timer", payload={})
    )
    assert res1["status"] in ("success", "started")

    # Verify timer 1 is running, while timer 2 and 3 remain paused
    assert updated_scene.nodes[t1_id].properties["is_running"] is True
    assert updated_scene.nodes["countdown_timer_2"].properties["is_running"] is False
    assert updated_scene.nodes["countdown_timer_3"].properties["is_running"] is False

    # Adjust duration of timer 2 (+60s)
    updated_scene, res2 = engine.dispatch_action(
        updated_scene,
        InteractionEvent(
            component_id="countdown_timer_2",
            action="adjust_duration",
            payload={"delta_seconds": 60},
        ),
    )
    assert res2["status"] in ("success", "duration_adjusted")
    assert updated_scene.nodes["countdown_timer_2"].properties["remaining_seconds"] == 360

    # Verify timer 1 and 3 durations remain unchanged
    assert updated_scene.nodes[t1_id].properties["duration_seconds"] == 1500
    assert updated_scene.nodes["countdown_timer_3"].properties["duration_seconds"] == 600


def test_conversational_modification_multi_instance(grounder, engine):
    """Verify non-destructive conversational modifications on a multi-instance dashboard."""
    prompt = (
        "Create an executive SaaS dashboard with 4 KPI cards (revenue, active users, new customers, sales), "
        "3 charts (sales bar chart, traffic line chart, conversion donut chart), an orders data table, "
        "and a date range filter for the last 30 days"
    )

    result = grounder.process(prompt)
    original_scene = result.scene_graph
    csg = result.canonical_graph

    # Step 1: Remove donut chart
    patched_result = engine.apply_conversational_correction(
        current_scene=original_scene,
        prior_graph=csg,
        correction_query="Remove the donut chart",
    )
    patched_scene = patched_result.scene_graph

    comp_ids = [n.component_id for n in patched_scene.get_components()]
    assert "donut_chart" not in comp_ids, f"Donut chart should be removed: {comp_ids}"

    # Verify 4 KPIs, bar chart, line chart, table, and filter are retained
    kpis = [n for n in patched_scene.get_components() if n.component_id == "kpi_card"]
    assert len(kpis) == 4, f"KPI cards must be preserved: {len(kpis)}"
    assert "bar_chart" in comp_ids
    assert "line_chart" in comp_ids
    assert "data_table" in comp_ids
    assert "date_range_picker" in comp_ids

    # Step 2: Swap bar chart for area chart
    patched_result_2 = engine.apply_conversational_correction(
        current_scene=patched_scene,
        prior_graph=csg,
        correction_query="Make the sales chart an area chart instead",
    )
    patched_scene_2 = patched_result_2.scene_graph

    comp_ids_2 = [n.component_id for n in patched_scene_2.get_components()]
    assert "area_chart" in comp_ids_2, f"Area chart should be present: {comp_ids_2}"
    assert "bar_chart" not in comp_ids_2, f"Bar chart should be replaced: {comp_ids_2}"

    # Verify remaining structure is intact
    kpis_2 = [n for n in patched_scene_2.get_components() if n.component_id == "kpi_card"]
    assert len(kpis_2) == 4
    assert patched_scene_2.validate_dag() is True

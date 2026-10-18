"""Integration tests for ACRE Generative UI Reference Application.

Covers:
- Prompt-to-scene grounding across diverse prompts
- Multi-component layout composition and DAG integrity
- Interactive action dispatching and state updates
- Conversational graph patching (swap, add, remove)
- Full REST API endpoints via TestClient
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from acre.advanced_ui.scene_graph import SceneGraph, SceneNode
from acre.developer_platform.app import create_app
from acre.reference_app.component_registry import UNIVERSAL_COMPONENT_REGISTRY
from acre.reference_app.interaction_engine import InteractionEvent, ReferenceInteractionEngine
from acre.reference_app.scenario_gallery import REFERENCE_SCENARIOS
from acre.reference_app.universal_grounder import UniversalSchemaGrounder


@pytest.fixture(scope="module")
def grounder() -> UniversalSchemaGrounder:
    return UniversalSchemaGrounder()


@pytest.fixture(scope="module")
def engine() -> ReferenceInteractionEngine:
    return ReferenceInteractionEngine()


@pytest.fixture(scope="module")
def api_client() -> TestClient:
    app = create_app()
    return TestClient(app)


def test_single_intent_grounding(grounder: UniversalSchemaGrounder):
    """Test generating a scene graph from a single-intent prompt."""
    prompt = "Show my tasks for today"
    result = grounder.process(prompt)
    scene = result.scene_graph
    
    assert isinstance(scene, SceneGraph)
    assert "root_container" in scene.nodes
    
    comp_nodes = scene.get_components()
    assert len(comp_nodes) >= 1
    assert any(n.component_id == "task_list" for n in comp_nodes)
    
    valid, errors = scene.validate_integrity(allow_duplicate_types=True)
    assert valid is True, f"Integrity errors: {errors}"
    assert result.is_valid_dag is True


def test_multi_intent_grounding_and_composition(grounder: UniversalSchemaGrounder):
    """Test generating a composite multi-component scene graph with data flow edges."""
    prompt = "Show my tasks for today, add a calendar preview for tomorrow, and display a breakdown of my monthly expenses."
    result = grounder.process(prompt)
    scene = result.scene_graph
    
    comp_nodes = scene.get_components()
    assert len(comp_nodes) >= 3
    comp_types = [n.component_id for n in comp_nodes]
    
    assert "task_list" in comp_types
    assert any("calendar" in ct for ct in comp_types)
    assert "expense_breakdown" in comp_types or "bar_chart" in comp_types or "donut_chart" in comp_types
    
    # Check DAG integrity: no cycles, valid tree structure
    valid, errors = scene.validate_integrity(allow_duplicate_types=True)
    assert valid is True, f"Integrity errors: {errors}"
    
    # Check parent-of relationships
    children = scene.get_children("root_container", edge_type="PARENT_OF")
    assert len(children) == len(comp_nodes)


def test_interaction_dispatch_toggle_task(engine: ReferenceInteractionEngine, grounder: UniversalSchemaGrounder):
    """Test standard interaction event execution mutating component state."""
    result = grounder.process("Show my task list")
    scene = result.scene_graph
    
    task_node = next(n for n in scene.get_components() if n.component_id == "task_list")
    initial_items = list(task_node.properties.get("items", []))
    assert len(initial_items) > 0
    target_item_id = initial_items[0]["id"]
    initial_state = initial_items[0].get("completed", False)
    
    # Dispatch toggle_item action
    event = InteractionEvent(
        component_id=task_node.id,
        action="toggle_item",
        payload={"id": target_item_id},
    )
    updated_scene, dispatch_meta = engine.dispatch_action(scene, event)
    
    assert dispatch_meta["status"] == "success"
    updated_node = updated_scene.nodes[task_node.id]
    updated_items = updated_node.properties.get("items", [])
    updated_item = next(it for it in updated_items if it["id"] == target_item_id)
    assert updated_item["completed"] == (not initial_state)


def test_interaction_dispatch_tab_selection(engine: ReferenceInteractionEngine, grounder: UniversalSchemaGrounder):
    """Test select_tab action updates active tab."""
    schema = UNIVERSAL_COMPONENT_REGISTRY.get("tabs_card")
    assert schema is not None
    
    scene = SceneGraph(graph_id="sg_tabs", title="Tabs Test", root_id="tab_test_node")
    tab_node = SceneNode(
        id="tab_test_node",
        node_type="COMPONENT",
        label="Tabs",
        component_id="tabs_card",
        data=schema.get_effective_props({}),
        properties=dict(schema.get_effective_props({})),
    )
    scene.add_node(tab_node)

    event = InteractionEvent(
        component_id=tab_node.id,
        action="select_tab",
        payload={"active_tab": "tab_2"},
    )
    updated_scene, dispatch_meta = engine.dispatch_action(scene, event)
    assert dispatch_meta["status"] == "success"
    assert updated_scene.nodes[tab_node.id].properties["active_tab"] == "tab_2"


def test_conversational_patching_swap(engine: ReferenceInteractionEngine, grounder: UniversalSchemaGrounder):
    """Test non-destructive component swapping via conversational prompt."""
    res = grounder.process("Show line chart of revenue")
    initial_comps = [n.component_id for n in res.scene_graph.get_components()]
    assert "line_chart" in initial_comps
    
    # Conversational instruction: swap line chart with bar chart
    patched_result = engine.apply_conversational_correction(
        current_scene=res.scene_graph,
        prior_graph=res.canonical_graph,
        correction_query="Change the line chart into a bar chart",
    )
    
    patched_comps = [n.component_id for n in patched_result.scene_graph.get_components()]
    assert "bar_chart" in patched_comps
    assert "line_chart" not in patched_comps
    assert patched_result.is_valid_dag is True


def test_conversational_patching_removal(engine: ReferenceInteractionEngine, grounder: UniversalSchemaGrounder):
    """Test removing a component conversationally."""
    res = grounder.process("Show expenses and calendar")
    assert len(res.scene_graph.get_components()) >= 2
    
    patched_result = engine.apply_conversational_correction(
        current_scene=res.scene_graph,
        prior_graph=res.canonical_graph,
        correction_query="Remove the expense breakdown",
    )
    
    patched_comps = [n.component_id for n in patched_result.scene_graph.get_components()]
    assert "expense_breakdown" not in patched_comps
    assert patched_result.is_valid_dag is True


def test_scenario_gallery_scenarios_count():
    """Verify that all gallery scenarios (30+) are valid and present."""
    assert len(REFERENCE_SCENARIOS) >= 30
    for sc in REFERENCE_SCENARIOS:
        assert sc.id
        assert sc.title
        assert sc.prompt
        assert sc.category
        assert len(sc.expected_components) >= 1


def test_rest_api_endpoints(api_client: TestClient):
    """Test all /api/genui REST endpoints."""
    # 1. Component listing
    res = api_client.get("/api/genui/components")
    assert res.status_code == 200
    components = res.json()
    assert len(components) >= 100

    # 2. Scenario listing
    res = api_client.get("/api/genui/scenarios")
    assert res.status_code == 200
    scenarios = res.json()
    assert len(scenarios) >= 30

    # 3. Generate scene graph
    res = api_client.post("/api/genui/generate", json={
        "prompt": "Show team members and project milestones",
        "session_id": "test_api_gen"
    })
    assert res.status_code == 200
    gen_data = res.json()
    assert "scene_graph" in gen_data
    assert "canonical_graph" in gen_data
    assert "latency_breakdown_ms" in gen_data
    assert len(gen_data["scene_graph"]["nodes"]) >= 2

    # 4. Diagnostics endpoint
    res = api_client.get("/api/genui/diagnostics")
    assert res.status_code == 200
    diag = res.json()
    assert diag["total_registered_components"] >= 100
    assert diag["total_scenarios"] >= 30
    assert diag["frozen_architecture_version"] == "v7.0-GA"

    # 5. Data endpoint
    res = api_client.get("/api/genui/data/tasks")
    assert res.status_code == 200
    assert "records" in res.json()
    assert res.json()["is_synthetic"] is True

    # 6. HTML reference app endpoint
    res = api_client.get("/genui")
    assert res.status_code == 200
    assert "ACRE Generative UI" in res.text

    # 7. Conversational patch endpoint (Case C slot correction & component swap)
    res_patch = api_client.post("/api/genui/patch", json={
        "query": "Actually make it due tomorrow instead",
        "prior_graph": gen_data["canonical_graph"],
        "current_scene": gen_data["scene_graph"],
    })
    assert res_patch.status_code == 200
    patched_data = res_patch.json()
    assert "scene_graph" in patched_data
    assert "canonical_graph" in patched_data
    assert patched_data["is_valid_dag"] is True

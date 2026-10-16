"""Comprehensive Regression Suite for Context-Aware Semantic Extraction & UI Data Binding.

Tests:
1. Scenario A (View Existing): "Show my tasks for today, which are household tasks like cleaning, cooking"
   - Does NOT create draft tasks
   - Separates category qualifier ("household") and examples ("cleaning", "cooking")
   - Does NOT leak prompt instructions or relative clauses into items
   - Provenance is data_provider_filtered_empty or data_provider_tasks
2. Scenario B (Create Draft): "Create tasks for today: cleaning and cooking."
   - Produces draft payload with exact items
   - ExecutionPolicy is PREVIEW_DRAFT
   - Provenance is graph_item_nodes_explicit_draft
3. Scenario C (Filter Criteria): "Show only cleaning and cooking tasks for today."
   - VIEW action with FILTER_BY relations
   - No draft creation
4. Scenario D (Exclusion): "Show my household tasks for today, but exclude cooking."
   - VIEW action with EXCLUDES relation for "cooking"
5. Scenario E (Attributes): "Create a task called cleaning with high priority."
   - Extracts task title "cleaning" and priority="high"
   - Binds priority into component props
6. Scenario F (Ambiguous Input): "Cleaning, cooking, household tasks today."
   - Classifies as AMBIGUOUS without guessing view vs create
   - Preserves recognized concepts in Canonical Semantic Graph
7. Quoted Literal Strings: 'Create a task whose exact title is "Show my tasks for today"'
   - Preserves exact quoted literal as task title
8. Cross-Lingual Agnostic Verification across 6 Languages (EN, NL, DE, FR, ES, ZH)
9. End-to-End Headless Browser DOM Verification with Playwright
"""

import pytest
from typing import Dict, Any

from acre.developer_platform.decision_maker import EmbeddingGemma2ChoiceProvider
from acre.reference_app.universal_grounder import UniversalSchemaGrounder, UNIVERSAL_GROUNDER
from acre.reference_app.data_providers import DATA_PROVIDER
from acre.structured_semantics.canonical_graph import (
    ActionPolarity,
    ExecutionPolicy,
    SemanticNodeType,
    SemanticRelationType,
)
from acre.structured_semantics.contextual_parser import ContextualRoleParser
from acre.structured_semantics.pipeline_v6 import StructuredSemanticsPipelineV6


@pytest.fixture(scope="module")
def parser():
    return ContextualRoleParser()


@pytest.fixture(scope="module")
def pipeline():
    return StructuredSemanticsPipelineV6()


@pytest.fixture(scope="module")
def grounder():
    return UniversalSchemaGrounder()


# ── Scenario A: View Existing (The Core Bug Scenario) ──────────────────────────

def test_scenario_a_reproduced_bug_fixed(pipeline, grounder):
    """Bug prompt: 'Show my tasks for today, which are household tasks like cleaning, cooking'
    Must NOT create checkbox items with prompt instruction or examples.
    """
    prompt = "Show my tasks for today, which are household tasks like cleaning, cooking"
    
    # 1. Pipeline Verification
    pipe_res = pipeline.process(prompt)
    graph = pipe_res.canonical_graph
    
    assert pipe_res.execution_policy == ExecutionPolicy.VIEW
    assert "task_list" in pipe_res.intents
    
    # Graph must contain category qualifier and examples, NOT draft payload items
    cat_nodes = [n for n in graph.get_nodes_by_type(SemanticNodeType.CONCEPT) if n.attributes.get("semantic_role") == "category_filter"]
    assert len(cat_nodes) == 1
    assert cat_nodes[0].value.lower() == "household"
    
    example_nodes = graph.get_nodes_by_type(SemanticNodeType.EXAMPLE)
    assert len(example_nodes) >= 2
    ex_vals = [e.value.lower() for e in example_nodes]
    assert "cleaning" in ex_vals
    assert "cooking" in ex_vals
    
    # Verify relations
    example_edges = [e for e in graph.edges if e.relation == SemanticRelationType.EXAMPLE_OF]
    assert len(example_edges) >= 2
    
    qualifies_edges = [e for e in graph.edges if e.relation == SemanticRelationType.QUALIFIES]
    assert len(qualifies_edges) >= 1
    
    # CONTAINS_ITEM edges must NOT be present
    contains_edges = [e for e in graph.edges if e.relation == SemanticRelationType.CONTAINS_ITEM]
    assert len(contains_edges) == 0
    
    # 2. Grounder Verification
    g_res = grounder.process(prompt)
    assert "task_list" in g_res.bound_components
    props = g_res.props_per_component["task_list"]
    
    # Items must NOT contain instruction fragments or fabricated tasks
    item_titles = [i["title"].lower() if isinstance(i, dict) else str(i).lower() for i in props.get("items", [])]
    assert not any("show my tasks" in t for t in item_titles)
    assert not any("household tasks like" in t for t in item_titles)
    assert not any("which are" in t for t in item_titles)
    assert not any("cooking" == t for t in item_titles)
    assert not any("cleaning" == t for t in item_titles)
    
    # Because synthetic tasks are business tasks, household filter yields empty list cleanly
    assert len(props["items"]) == 0
    assert g_res.grounding_results["task_list"].field_provenance["items"] == "data_provider_filtered_empty"


def test_scenario_a_such_as_examples(pipeline, grounder):
    """Prompt: 'Show my tasks for today, such as cleaning and cooking.'"""
    prompt = "Show my tasks for today, such as cleaning and cooking."
    g_res = grounder.process(prompt)
    assert "task_list" in g_res.bound_components
    assert g_res.execution_policy == ExecutionPolicy.VIEW
    
    # Examples must not be forced into concrete draft records
    items = g_res.props_per_component["task_list"].get("items", [])
    item_titles = [i["title"].lower() if isinstance(i, dict) else str(i).lower() for i in items]
    assert "cleaning" not in item_titles
    assert "cooking" not in item_titles


def test_scenario_a_generic_view_shows_existing_data(grounder):
    """Prompt: 'Show my tasks for today'
    Must view existing tasks from data provider without fabricating new ones.
    """
    prompt = "Show my tasks for today"
    g_res = grounder.process(prompt)
    assert "task_list" in g_res.bound_components
    assert g_res.execution_policy == ExecutionPolicy.VIEW
    
    items = g_res.props_per_component["task_list"]["items"]
    assert len(items) == 4
    assert items[0]["title"] == "Review Q3 financial comparison report"
    assert g_res.grounding_results["task_list"].field_provenance["items"] == "data_provider_tasks"


# ── Scenario B: Create Draft ──────────────────────────────────────────────────

def test_scenario_b_create_draft_tasks(pipeline, grounder):
    """Prompt: 'Create tasks for today: cleaning and cooking.'"""
    prompt = "Create tasks for today: cleaning and cooking."
    g_res = grounder.process(prompt)
    
    assert g_res.execution_policy == ExecutionPolicy.PREVIEW_DRAFT
    assert "task_list" in g_res.bound_components
    
    items = g_res.props_per_component["task_list"]["items"]
    assert len(items) == 2
    titles = [i["title"].lower() for i in items]
    assert "cleaning" in titles
    assert "cooking" in titles
    assert g_res.grounding_results["task_list"].field_provenance["items"] == "graph_item_nodes_explicit_draft"


def test_scenario_b_create_task_list_with(pipeline, grounder):
    """Prompt: 'Create a task list for today with cleaning and cooking.'"""
    prompt = "Create a task list for today with cleaning and cooking."
    g_res = grounder.process(prompt)
    
    assert g_res.execution_policy == ExecutionPolicy.PREVIEW_DRAFT
    items = g_res.props_per_component["task_list"]["items"]
    assert len(items) == 2
    titles = [i["title"].lower() for i in items]
    assert "cleaning" in titles
    assert "cooking" in titles


# ── Scenario C: Filter ────────────────────────────────────────────────────────

def test_scenario_c_filter_existing_tasks(pipeline, grounder):
    """Prompt: 'Show only cleaning and cooking tasks for today.'"""
    prompt = "Show only cleaning and cooking tasks for today."
    pipe_res = pipeline.process(prompt)
    graph = pipe_res.canonical_graph
    
    assert pipe_res.execution_policy == ExecutionPolicy.VIEW
    filter_nodes = graph.get_nodes_by_type(SemanticNodeType.FILTER)
    assert len(filter_nodes) >= 1
    
    g_res = grounder.process(prompt)
    assert "task_list" in g_res.bound_components
    assert g_res.execution_policy == ExecutionPolicy.VIEW
    # No draft tasks created
    items = g_res.props_per_component["task_list"]["items"]
    # Existing data doesn't have cleaning/cooking, so filtered result is empty
    assert len(items) == 0


# ── Scenario D: Exclusion ─────────────────────────────────────────────────────

def test_scenario_d_exclusion_tasks(pipeline, grounder):
    """Prompt: 'Show my household tasks for today, but exclude cooking.'"""
    prompt = "Show my household tasks for today, but exclude cooking."
    pipe_res = pipeline.process(prompt)
    graph = pipe_res.canonical_graph
    
    assert pipe_res.execution_policy == ExecutionPolicy.VIEW
    excl_nodes = [n for n in graph.nodes.values() if n.attributes.get("is_excluded")]
    assert len(excl_nodes) >= 1
    assert any("cooking" in str(n.value).lower() for n in excl_nodes)
    
    g_res = grounder.process(prompt)
    assert "task_list" in g_res.bound_components
    assert g_res.execution_policy == ExecutionPolicy.VIEW


# ── Scenario E: Attributes (Priority, etc.) ───────────────────────────────────

def test_scenario_e_attribute_priority(pipeline, grounder):
    """Prompt: 'Create a task called cleaning with high priority.'"""
    prompt = "Create a task called cleaning with high priority."
    g_res = grounder.process(prompt)
    
    assert g_res.execution_policy == ExecutionPolicy.PREVIEW_DRAFT
    items = g_res.props_per_component["task_list"]["items"]
    assert len(items) == 1
    assert items[0]["title"].lower() == "cleaning"
    assert items[0]["priority"] == "high"


# ── Scenario F: Ambiguous Input ───────────────────────────────────────────────

def test_scenario_f_ambiguous_input(pipeline, grounder):
    """Prompt: 'Cleaning, cooking, household tasks today.'
    Must avoid guessing view vs create, preserve concepts, flag ambiguity.
    """
    prompt = "Cleaning, cooking, household tasks today."
    pipe_res = pipeline.process(prompt)
    
    assert pipe_res.action_polarity == ActionPolarity.AMBIGUOUS
    assert pipe_res.execution_policy == ExecutionPolicy.VIEW
    
    # Preserves recognized concepts
    concept_nodes = pipe_res.canonical_graph.get_nodes_by_type(SemanticNodeType.CONCEPT)
    assert len(concept_nodes) >= 1
    
    g_res = grounder.process(prompt)
    items = g_res.props_per_component["task_list"]["items"]
    # Does not invent or fabricate draft items
    assert len(items) == 0
    assert g_res.grounding_results["task_list"].field_provenance["items"] == "ambiguous_intent_hold"


# ── Quoted Literal Strings ────────────────────────────────────────────────────

def test_quoted_literal_task_title(pipeline, grounder):
    """Prompt: 'Create a task whose exact title is "Show my tasks for today"'"""
    prompt = 'Create a task whose exact title is "Show my tasks for today"'
    g_res = grounder.process(prompt)
    
    assert g_res.execution_policy == ExecutionPolicy.PREVIEW_DRAFT
    items = g_res.props_per_component["task_list"]["items"]
    assert len(items) == 1
    assert items[0]["title"] == "Show my tasks for today"


# ── Multilingual Cross-Lingual Verification (6 Languages) ────────────────────

@pytest.mark.parametrize("query,expected_action,expected_category,expected_examples", [
    (
        "Toon mijn taken voor vandaag, waaronder huishoudelijke taken zoals schoonmaken en koken",
        "VIEW_EXISTING",
        "huishoudelijke",
        ["schoonmaken", "koken"],
    ),
    (
        "Zeige meine Aufgaben für heute, wie Putzen und Kochen",
        "VIEW_EXISTING",
        None,
        ["Putzen", "Kochen"],
    ),
    (
        "Afficher mes tâches pour aujourd'hui, comme le ménage et la cuisine",
        "VIEW_EXISTING",
        None,
        ["le ménage", "la cuisine"],
    ),
    (
        "Mostrar mis tareas de hoy, que son tareas del hogar como limpiar, cocinar",
        "VIEW_EXISTING",
        "del hogar",
        ["limpiar", "cocinar"],
    ),
])
def test_multilingual_view_with_examples(parser, query, expected_action, expected_category, expected_examples):
    res = parser.parse(query)
    assert res.action_kind == expected_action
    if expected_category:
        assert res.category is not None
        assert expected_category in res.category
    for ex in expected_examples:
        assert any(ex.lower() in e.lower() for e in res.examples)
    assert len(res.draft_payloads) == 0


@pytest.mark.parametrize("query,expected_item,expected_prio", [
    ("Maak een taak genaamd schoonmaken met hoge prioriteit", "schoonmaken", "high"),
    ("Erstelle eine Aufgabe namens Putzen mit hoher Priorität", "Putzen", "high"),
    ("Créer une tâche appelée ménage avec haute priorité", "ménage", "high"),
    ("Crear una tarea llamada limpiar con alta prioridad", "limpiar", "high"),
])
def test_multilingual_create_with_attributes(parser, grounder, query, expected_item, expected_prio):
    res = parser.parse(query)
    assert res.action_kind == "CREATE_DRAFT"
    assert any(expected_item.lower() in d.lower() for d in res.draft_payloads)
    assert res.attributes.get("priority") == expected_prio
    
    g_res = grounder.process(query)
    items = g_res.props_per_component["task_list"]["items"]
    assert len(items) == 1
    assert expected_item.lower() in items[0]["title"].lower()
    assert items[0]["priority"] == expected_prio


# ── Declarative List Composition ──────────────────────────────────────────────

def test_declarative_task_list_composition_dutch(grounder):
    """Prompt: 'Takenlijst met havermelk, volkorenbrood en biologische eieren'"""
    res = grounder.process("Takenlijst met havermelk, volkorenbrood en biologische eieren")
    assert "task_list" in res.bound_components
    items = [item["title"].lower() for item in res.props_per_component["task_list"]["items"]]
    assert any("havermelk" in i for i in items)
    assert any("volkorenbrood" in i for i in items)
    assert any("biologische eieren" in i for i in items)


def test_declarative_task_list_composition_chinese(grounder):
    """Prompt: '任务列表：买牛奶，买面包，买鸡蛋'"""
    res = grounder.process("任务列表：买牛奶，买面包，买鸡蛋")
    assert "task_list" in res.bound_components
    items = [item["title"] for item in res.props_per_component["task_list"]["items"]]
    assert any("买牛奶" in i for i in items)
    assert any("买面包" in i for i in items)
    assert any("买鸡蛋" in i for i in items)


# ── Headless Browser Playwright Test ──────────────────────────────────────────

def test_browser_e2e_reproduced_bug_not_in_dom():
    """Validates in a real headless browser that typing the bug prompt into the SPA
    does not render checkboxes containing instructions or examples.
    """
    import socket
    import threading
    import time
    import requests
    import uvicorn
    from playwright.sync_api import sync_playwright
    from acre.developer_platform.app import create_app

    # Find free port & launch server
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]

    app = create_app()
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    t = threading.Thread(target=server.run, daemon=True)
    t.start()

    base_url = f"http://127.0.0.1:{port}"
    for _ in range(100):
        try:
            if requests.get(f"{base_url}/health", timeout=0.5).status_code == 200:
                break
        except Exception:
            time.sleep(0.1)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.goto(f"{base_url}/genui")
        page.wait_for_selector("#prompt-input")

        # Submit failing prompt
        prompt = "Show my tasks for today, which are household tasks like cleaning, cooking"
        page.fill("#prompt-input", prompt)
        page.click("#generate-btn")

        # Wait for scene canvas update
        page.wait_for_selector("#scene-canvas .card-panel", timeout=10000)
        time.sleep(1.0)

        # Inspect DOM text content inside the canvas
        dom_text = page.inner_text("#scene-canvas")
        
        # Verify that instruction fragments are NOT rendered as task entries
        assert "Show my tasks for today" not in dom_text
        assert "Which are household tasks like cleaning" not in dom_text
        
        # Verify empty state notice is displayed
        assert "No existing tasks match the criteria" in dom_text

        browser.close()

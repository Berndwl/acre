"""Automated verification for dynamic prompt extraction, interactive component actions, and universal editing."""

import pytest
from acre.reference_app.universal_grounder import UniversalSchemaGrounder
from acre.reference_app.interaction_engine import ReferenceInteractionEngine, InteractionEvent


@pytest.fixture
def grounder():
    return UniversalSchemaGrounder()


@pytest.fixture
def engine():
    return ReferenceInteractionEngine()


def test_file_list_dynamic_extraction_and_actions(grounder, engine):
    prompt = "Maak een bestandenlijst met offerte.pdf, plan.docx en begroting.xlsx"
    res = grounder.process(prompt)
    assert "file_list" in res.bound_components
    files = res.props_per_component["file_list"]["files"]
    filenames = [f["name"] for f in files]
    assert "offerte.pdf" in filenames
    assert "plan.docx" in filenames
    assert "begroting.xlsx" in filenames

    sc = res.scene_graph
    nid = [n for n in sc.nodes.values() if n.component_id == "file_list"][0].id

    # Test Add File
    sc, act_res = engine.dispatch_action(sc, InteractionEvent(component_id=nid, action="add_file", payload={"name": "extra.csv"}))
    current_files = [f["name"] for f in sc.nodes[nid].properties["files"]]
    assert "extra.csv" in current_files
    assert len(current_files) == 4

    # Test Remove File
    sc, act_res = engine.dispatch_action(sc, InteractionEvent(component_id=nid, action="remove_file", payload={"name": "plan.docx"}))
    current_files = [f["name"] for f in sc.nodes[nid].properties["files"]]
    assert "plan.docx" not in current_files
    assert len(current_files) == 3


def test_contact_list_dynamic_extraction_and_actions(grounder, engine):
    prompt = "Toon contactenlijst met Alice Smit, Bob Jansen en Charlie"
    res = grounder.process(prompt)
    assert "contact_list" in res.bound_components
    contacts = res.props_per_component["contact_list"]["contacts"]
    names = [c["name"] for c in contacts]
    assert "Alice Smit" in names
    assert "Bob Jansen" in names
    assert "Charlie" in names

    sc = res.scene_graph
    nid = [n for n in sc.nodes.values() if n.component_id == "contact_list"][0].id

    # Test Add Contact
    sc, _ = engine.dispatch_action(sc, InteractionEvent(component_id=nid, action="add_contact", payload={"name": "Diana Ross", "role": "Lead Singer"}))
    current_names = [c["name"] for c in sc.nodes[nid].properties["contacts"]]
    assert "Diana Ross" in current_names

    # Test Remove Contact
    sc, _ = engine.dispatch_action(sc, InteractionEvent(component_id=nid, action="remove_contact", payload={"name": "Bob Jansen"}))
    current_names = [c["name"] for c in sc.nodes[nid].properties["contacts"]]
    assert "Bob Jansen" not in current_names


def test_budget_tracker_dynamic_extraction_and_adjust(grounder, engine):
    prompt = "Budget tracker voor Marketing met 40000 gealloceerd en 15000 uitgegeven"
    res = grounder.process(prompt)
    assert "budget_tracker" in res.bound_components
    b_props = res.props_per_component["budget_tracker"]
    assert b_props["allocated"] == 40000.0
    assert b_props["spent"] == 15000.0
    assert "Marketing" in b_props["budget_name"]

    sc = res.scene_graph
    nid = [n for n in sc.nodes.values() if n.component_id == "budget_tracker"][0].id

    # Test delta spend
    sc, _ = engine.dispatch_action(sc, InteractionEvent(component_id=nid, action="update_budget", payload={"delta_spent": 500}))
    assert sc.nodes[nid].properties["spent"] == 15500.0


def test_gauge_card_dynamic_extraction_and_update(grounder, engine):
    prompt = "Gauge meter voor CPU belasting op 82%"
    res = grounder.process(prompt)
    assert "gauge_card" in res.bound_components
    g_props = res.props_per_component["gauge_card"]
    assert g_props["value"] == 82.0
    assert g_props["unit"] == "%"

    sc = res.scene_graph
    nid = [n for n in sc.nodes.values() if n.component_id == "gauge_card"][0].id

    # Test live gauge slider update
    sc, _ = engine.dispatch_action(sc, InteractionEvent(component_id=nid, action="update_gauge", payload={"value": 95}))
    assert sc.nodes[nid].properties["value"] == 95.0


def test_universal_data_editor_update_all_props(grounder, engine):
    prompt = "Maak een notitie over kwartaalcijfers"
    res = grounder.process(prompt)
    sc = res.scene_graph
    nid = [n for n in sc.nodes.values() if n.node_type == "COMPONENT"][0].id

    # Dispatch universal update_all_props
    new_props = {"title": "Aangepaste Titel", "custom_key": "custom_val"}
    sc, _ = engine.dispatch_action(sc, InteractionEvent(component_id=nid, action="update_all_props", payload={"properties": new_props}))
    assert sc.nodes[nid].properties["title"] == "Aangepaste Titel"
    assert sc.nodes[nid].properties["custom_key"] == "custom_val"

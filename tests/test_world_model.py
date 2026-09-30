"""
Unit and Integration Tests for CR-LDT V5 Persistent World Model and Local AI Hub.
"""

import pytest
from fastapi.testclient import TestClient

from src.playground.app import app, world_engine
from src.world.types import SourceType, BeliefState, ActionType, PolicyDecision
from src.world.policy import evaluate_action_policy
from src.world.conjunction import belnap_conjunction, decompose_rule
from src.world.scenarios import SCENARIOS, run_scenario, step_scenario


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def test_action_policy():
    """Verify deterministic policy layer mappings and epistemic guardrails."""
    # SURFACE for reminder when TRUE
    decision, _ = evaluate_action_policy(ActionType.REMINDER, "plastic_collection", BeliefState.TRUE)
    assert decision == PolicyDecision.SURFACE

    # ASK for calendar change or device control
    decision, _ = evaluate_action_policy(ActionType.CALENDAR_CHANGE, "dentist_appt", BeliefState.TRUE)
    assert decision == PolicyDecision.ASK

    decision, _ = evaluate_action_policy(ActionType.DEVICE_CONTROL, "thermostat", BeliefState.TRUE)
    assert decision == PolicyDecision.ASK

    # BLOCK for security sensitive
    decision, _ = evaluate_action_policy(ActionType.SECURITY_SENSITIVE, "front_door", BeliefState.TRUE)
    assert decision == PolicyDecision.BLOCK

    # Epistemic Gate: UNKNOWN or CONFLICT must block action
    decision, _ = evaluate_action_policy(ActionType.REMINDER, "plastic_collection", BeliefState.UNKNOWN)
    assert decision == PolicyDecision.BLOCK

    decision, _ = evaluate_action_policy(ActionType.REMINDER, "plastic_collection", BeliefState.CONFLICT)
    assert decision == PolicyDecision.BLOCK


def test_belnap_conjunction_meet():
    """Verify 4-valued Belnap lattice meet operations."""
    assert belnap_conjunction(BeliefState.TRUE, BeliefState.TRUE) == BeliefState.TRUE
    assert belnap_conjunction(BeliefState.TRUE, BeliefState.FALSE) == BeliefState.FALSE
    assert belnap_conjunction(BeliefState.FALSE, BeliefState.TRUE) == BeliefState.FALSE
    assert belnap_conjunction(BeliefState.UNKNOWN, BeliefState.TRUE) == BeliefState.UNKNOWN
    assert belnap_conjunction(BeliefState.TRUE, BeliefState.UNKNOWN) == BeliefState.UNKNOWN
    assert belnap_conjunction(BeliefState.CONFLICT, BeliefState.TRUE) == BeliefState.CONFLICT
    assert belnap_conjunction(BeliefState.TRUE, BeliefState.CONFLICT) == BeliefState.CONFLICT


def test_temporal_retraction_vs_conflict():
    """Verify explicit retraction vs simultaneous contradiction handling."""
    world_engine.reset()

    # Case 1: Contradictory active observations -> CONFLICT
    world_engine.add_event(
        text="Sensor A says garage door is closed.",
        source=SourceType.DEVICE,
        entity_override="garage_door_open",
        state_override=BeliefState.FALSE,
        retracts_previous=False,
    )
    world_engine.add_event(
        text="Sensor B says garage door is open.",
        source=SourceType.DEVICE,
        entity_override="garage_door_open",
        state_override=BeliefState.TRUE,
        retracts_previous=False,
    )
    assert world_engine.beliefs["garage_door_open"].state == BeliefState.CONFLICT

    # Case 2: Temporal state change / retraction -> clean update
    world_engine.reset()
    world_engine.add_event(
        text="Door sensor at 09:00: door is open.",
        source=SourceType.DEVICE,
        timestamp="2026-10-01T09:00:00",
        entity_override="front_door_open",
        state_override=BeliefState.TRUE,
        retracts_previous=False,
    )
    assert world_engine.beliefs["front_door_open"].state == BeliefState.TRUE

    world_engine.add_event(
        text="Door sensor at 10:00: door is closed.",
        source=SourceType.DEVICE,
        timestamp="2026-10-01T10:00:00",
        entity_override="front_door_open",
        state_override=BeliefState.FALSE,
        retracts_previous=True,
    )
    assert world_engine.beliefs["front_door_open"].state == BeliefState.FALSE
    # Verify previous observation was marked superseded
    active_obs = [o for o in world_engine.observations.values() if o.entity == "front_door_open" and o.is_active]
    assert len(active_obs) == 1
    assert active_obs[0].state == BeliefState.FALSE


@pytest.mark.parametrize("scenario_id", ["A", "B", "C", "D", "E", "F", "G", "H"])
def test_all_scenarios(scenario_id):
    """Verify Scenarios A through H pass completely."""
    resp = run_scenario(world_engine, scenario_id)
    assert resp.passed, f"Scenario {scenario_id} failed: {resp.evaluation_notes}"


def test_api_world_endpoints(client):
    """Verify REST API world endpoints."""
    # Reset
    resp = client.post("/world/reset")
    assert resp.status_code == 200

    # Clock update
    resp = client.post("/world/time", json={"time": "2026-10-01T15:30:00"})
    assert resp.status_code == 200
    assert resp.json()["clock"] == "2026-10-01T15:30:00"

    # Add Event
    resp = client.post("/world/events", json={
        "timestamp": "2026-10-01T15:30:00",
        "source": "CALENDAR",
        "text": "Plastic collection is tomorrow.",
    })
    assert resp.status_code == 200
    delta = resp.json()
    assert delta["event_id"] == "evt_001"
    assert len(delta["new_beliefs"]) >= 1

    # World state inspection
    resp = client.get("/world")
    assert resp.status_code == 200
    world = resp.json()
    assert world["clock"] == "2026-10-01T15:30:00"
    assert len(world["observations"]) == 1

    # Scenarios listing
    resp = client.get("/world/scenarios")
    assert resp.status_code == 200
    scenarios = resp.json()
    assert len(scenarios) == 8

    # Run Scenario A via API
    resp = client.post("/world/scenarios/A/run")
    assert resp.status_code == 200
    scen_a = resp.json()
    assert scen_a["passed"] is True
    assert len(scen_a["action_candidates"]) >= 1
    # Verify 'WHY NOW?' is present
    act = scen_a["action_candidates"][0]
    assert "WHY NOW?" in act["why_now"] or "completed antecedent set" in act["why_now"]

"""
Test suite verifying the CR-LDT V4.1 Playground API and Sanity Check.
"""

import pytest
from fastapi.testclient import TestClient
from src.playground.app import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_health_check(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "online"
    assert data["initialized"] is True


def test_dashboard_ui(client):
    resp = client.get("/")
    assert resp.status_code == 200
    assert "CR-LDT V4.1 Playground" in resp.text


def test_example_1_positive_chain(client):
    text = [
        "A is active.",
        "If A is active, B is active.",
        "If B is active, C is active."
    ]
    # Solve directly
    solve_resp = client.post("/solve", json={"text": text, "includeTrace": True})
    assert solve_resp.status_code == 200
    solve_data = solve_resp.json()

    # Step-by-step: compile then reason
    compile_resp = client.post("/compile", json={"text": text})
    assert compile_resp.status_code == 200
    comp_data = compile_resp.json()

    reason_resp = client.post("/reason", json={
        "entities": comp_data["entities"],
        "evidence": comp_data["evidence"],
        "rules": comp_data["rules"],
        "includeTrace": True
    })
    assert reason_resp.status_code == 200
    reason_data = reason_resp.json()

    # Sanity Check: /solve(text) matches /reason(/compile(text))
    assert solve_data["beliefs"] == reason_data["beliefs"]
    assert solve_data["iterations"] == reason_data["iterations"]
    assert solve_data["fixedPointReached"] == reason_data["fixedPointReached"]

    # Semantic assertions: A, B, C must all be TRUE
    b_map = {b["entity"]: b["state"] for b in solve_data["beliefs"]}
    assert b_map["A"] == "TRUE"
    assert b_map["B"] == "TRUE"
    assert b_map["C"] == "TRUE"
    assert solve_data["iterations"] == 2
    assert solve_data["fixedPointReached"] is True


def test_example_2_unknown_blocked(client):
    text = [
        "The pump is not running.",
        "If the pump is running, coolant circulates."
    ]
    solve_resp = client.post("/solve", json={"text": text, "includeTrace": True})
    assert solve_resp.status_code == 200
    data = solve_resp.json()

    b_map = {b["entity"]: b["state"] for b in data["beliefs"]}
    assert b_map["pump"] == "FALSE"
    # Crucial logical check: coolant must remain UNKNOWN (NOT false)
    assert b_map["coolant"] == "UNKNOWN"

    # Verify that rule was reported as blocked in trace
    trace = data["trace"]
    assert len(trace) > 0
    blocked = trace[0]["rulesBlocked"]
    assert any(b["actualBelief"] == "FALSE" and b["requiredBelief"] == "TRUE" for b in blocked)


def test_example_3_signed_reasoning(client):
    text = [
        "The coolant pump is not running.",
        "If the coolant pump is not running, coolant does not circulate.",
        "If coolant does not circulate, reactor temperature rises."
    ]
    solve_resp = client.post("/solve", json={"text": text, "includeTrace": True})
    assert solve_resp.status_code == 200
    data = solve_resp.json()

    b_map = {b["entity"]: b["state"] for b in data["beliefs"]}
    assert b_map["coolant pump"] == "FALSE"
    assert b_map["coolant"] == "FALSE"
    assert b_map["reactor temperature"] == "TRUE"
    assert data["iterations"] == 2
    assert data["fixedPointReached"] is True

    # Check proof explanations exist
    proof_map = {p["entity"]: p["explanation"] for p in data["proofs"]}
    assert "reactor temperature" in proof_map
    assert "because rule" in proof_map["reactor temperature"]


def test_example_4_conflict(client):
    text = [
        "Sensor A reports the valve is open.",
        "Sensor B reports the valve is closed."
    ]
    solve_resp = client.post("/solve", json={"text": text, "includeTrace": True})
    assert solve_resp.status_code == 200
    data = solve_resp.json()

    b_map = {b["entity"]: b["state"] for b in data["beliefs"]}
    assert b_map["valve"] == "CONFLICT"


def test_example_5_depth_8_chain(client):
    text = [
        "Stage 1 is operational.",
        "If Stage 1 is operational, Stage 2 is operational.",
        "If Stage 2 is operational, Stage 3 is operational.",
        "If Stage 3 is operational, Stage 4 is operational.",
        "If Stage 4 is operational, Stage 5 is operational.",
        "If Stage 5 is operational, Stage 6 is operational.",
        "If Stage 6 is operational, Stage 7 is operational.",
        "If Stage 7 is operational, Stage 8 is operational."
    ]
    solve_resp = client.post("/solve", json={"text": text, "steps": 16, "includeTrace": True})
    assert solve_resp.status_code == 200
    data = solve_resp.json()

    b_map = {b["entity"]: b["state"] for b in data["beliefs"]}
    for i in range(1, 9):
        assert b_map[f"Stage {i}"] == "TRUE"

    # Confirms multi-hop recurrence occurred
    assert data["iterations"] == 7 or data["iterations"] == 8
    assert data["fixedPointReached"] is True

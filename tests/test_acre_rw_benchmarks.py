"""
ACRE-RW v0.1: Benchmark & Integration Tests.
Validates:
    - RealWorld-SWE benchmark task generation and evaluation
    - Regression Hunt benchmark cases
    - Incident Lab multi-service simulation and OpenTelemetry spans
    - Downstream coding agent handoff comparison
    - REST API investigation endpoints
"""

import pytest
from fastapi.testclient import TestClient
from src.playground.app import app
from src.acre.realworld.investigator.coordinator import SoftwareInvestigator
from src.acre.realworld.evaluation.realworld_swe_benchmark import (
    get_pilot_swe_tasks,
    SweBenchmarkEvaluator,
)
from src.acre.realworld.evaluation.regression_hunt import (
    get_regression_hunt_cases,
    RegressionHuntEvaluator,
)
from src.acre.realworld.evaluation.incident_lab import (
    get_standard_incident_scenarios,
    IncidentLabEnvironment,
    InjectedFaultType,
)
from src.acre.realworld.evaluation.coding_agent import SimulatedCodingAgent
from src.acre.realworld.experiments.models import DiagnosticExperiment, ExperimentActionType


@pytest.fixture
def client():
    return TestClient(app)


def test_realworld_swe_task_evaluation():
    """Verify pilot task investigation and evaluator recall metrics."""
    tasks = get_pilot_swe_tasks()
    assert len(tasks) == 25

    task = tasks[0] # Pricing cache task
    investigator = SoftwareInvestigator(mode="white_box")
    session = investigator.create_session(
        repository_path=".",
        issue_description=task.issue_description,
        base_revision=task.failing_revision,
        session_id=task.task_id,
    )
    report = session.run_to_completion()
    eval_res = SweBenchmarkEvaluator.evaluate_investigation(task, session)

    assert eval_res["task_id"] == task.task_id
    assert "recall_at_5" in eval_res
    assert session.is_finished


def test_regression_hunt_evaluation():
    """Verify behavioral regression hunt discovers regressed test."""
    cases = get_regression_hunt_cases()
    assert len(cases) == 3

    case = cases[0]
    investigator = SoftwareInvestigator(mode="white_box")
    session = investigator.create_session(
        repository_path=".",
        issue_description=f"Regression in {case.system_name}",
        base_revision=case.rev_a,
        session_id=case.case_id,
    )
    # Perform candidate test experiment
    exp = DiagnosticExperiment(
        action_type=ExperimentActionType.RUN_TEST,
        target=case._hidden_regressed_test,
    )
    session.experiments_performed.append(exp)
    res = RegressionHuntEvaluator.evaluate_case(case, session)

    assert res["regression_detected"] is True
    assert res["tests_to_detection"] == 1


def test_incident_lab_opentelemetry_spans():
    """Verify Incident Lab produces OpenTelemetry error spans for distributed faults."""
    scenarios = get_standard_incident_scenarios()
    scenario = scenarios[0] # Redis pool exhaustion
    env = IncidentLabEnvironment(scenario)

    # Initial alarm
    telemetry = env.get_initial_telemetry()
    assert len(telemetry) == 1
    assert telemetry[0].subject == "Gateway"

    # Distributed trace inspection
    exp = DiagnosticExperiment(
        action_type=ExperimentActionType.ENABLE_TRACING,
        target="distributed_tracer",
    )
    spans = env.execute_diagnostic_action(exp)
    assert len(spans) == 2
    # Downstream Redis span has error
    redis_span = spans[1]
    assert redis_span.service_name == "Redis"
    assert redis_span.status_code == "ERROR"
    assert "ConnectionPoolTimeout" in redis_span.error_message


def test_coding_agent_handoff_comparison():
    """Verify downstream coding agent resolves issue when given ACRE package."""
    tasks = get_pilot_swe_tasks()
    task = tasks[0]
    investigator = SoftwareInvestigator(mode="white_box")
    session = investigator.create_session(
        repository_path=".",
        issue_description=task.issue_description,
        base_revision=task.failing_revision,
        session_id=task.task_id,
    )
    session.run_to_completion()
    package = session.create_investigation_package()
    # Ensure package has localized relevant file
    package.relevant_files = ["src/pricing/cache.py"]

    agent = SimulatedCodingAgent()
    res_direct = agent.solve_direct(task)
    res_handoff = agent.solve_with_acre_package(task, package)

    assert res_handoff.is_issue_resolved is True
    assert res_handoff.tokens_consumed < res_direct.tokens_consumed
    assert res_handoff.llm_calls < res_direct.llm_calls


def test_rest_api_investigation_lifecycle(client):
    """Verify complete REST API lifecycle for software investigations."""
    # 1. Create session
    resp = client.post("/api/investigations", json={
        "repository_path": ".",
        "issue_description": "Pricing cache collision cross tenant",
        "initial_failing_test": "tests/test_pricing.py",
        "lookahead_depth": 2,
    })
    assert resp.status_code == 200
    data = resp.json()
    inv_id = data["session_id"]
    assert inv_id.startswith("inv_")

    # 2. Check status
    resp = client.get(f"/api/investigations/{inv_id}")
    assert resp.status_code == 200
    assert resp.json()["session_id"] == inv_id

    # 3. Step investigation
    resp = client.post(f"/api/investigations/{inv_id}/step")
    assert resp.status_code == 200
    assert "step" in resp.json()

    # 4. Check hypotheses
    resp = client.get(f"/api/investigations/{inv_id}/hypotheses")
    assert resp.status_code == 200
    assert "hypotheses" in resp.json()

    # 5. Check evidence
    resp = client.get(f"/api/investigations/{inv_id}/evidence")
    assert resp.status_code == 200
    assert "observations" in resp.json()

    # 6. Check report
    resp = client.get(f"/api/investigations/{inv_id}/report")
    assert resp.status_code == 200
    assert "CURRENT_ROOT_CAUSE_HYPOTHESIS" in resp.json()

    # 7. Check package handoff
    resp = client.get(f"/api/investigations/{inv_id}/package")
    assert resp.status_code == 200
    assert resp.json()["session_id"] == inv_id

    # 8. Check UI HTML dashboard
    resp = client.get("/acre/investigator")
    assert resp.status_code == 200
    assert "ACRE-RW v0.1 Software Investigator" in resp.text

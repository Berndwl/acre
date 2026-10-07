from __future__ import annotations

import pytest
from fastapi import FastAPI
from pydantic import ValidationError

from src.acre.public_api.contracts import Candidate, CandidateType, DecisionContext, DecisionMode, EvidenceFact, PublicStatus
from src.acre.public_api.engine import AcreDecisionEngine
from src.acre.public_api.examples import EXAMPLES
from src.acre.api.public_decision_routes import router as public_router
from src.acre.api.use_case_routes import router as session_router


@pytest.mark.parametrize("name", list(EXAMPLES))
def test_all_product_examples_use_one_engine(name):
    context, expected_mode, expected_selected = EXAMPLES[name]
    result = AcreDecisionEngine().decide(context)
    assert result.mode == expected_mode
    assert result.selected == expected_selected


def test_model_output_cannot_self_verify():
    engine = AcreDecisionEngine()
    result = engine.decide(DecisionContext(
        goal="Confirm package",
        state=[EvidenceFact(key="package", value=True, status=PublicStatus.VERIFIED, provenance="MODEL_OUTPUT")],
        options=[Candidate(id="check_again", type=CandidateType.OBSERVE, metadata={"resolves": ["package"]})],
    ))
    record = engine._decisions[result.decision_id]
    assert record["context"]["state"][0]["status"] == "PROPOSED"


def test_result_does_not_turn_dispatch_into_verified_state():
    engine = AcreDecisionEngine()
    decision = engine.decide(DecisionContext(goal="Change setting", options=[Candidate(id="change", type=CandidateType.ACTION)]))
    result = engine.record_result(decision.decision_id, {"status": "SUCCESS", "observed_effect": {"setting": 2}})
    assert result["state_updated"] is False


def test_expected_and_observed_effect_are_compared():
    engine = AcreDecisionEngine()
    decision = engine.decide(DecisionContext(goal="Open door", options=[Candidate(
        id="open", type=CandidateType.ACTION, metadata={"expected_effect": {"door": "open"}})]))
    result = engine.record_result(decision.decision_id, {"status": "SUCCESS", "observed_effect": {"door": "closed"}})
    assert result["effect_matches_expectation"] is False


def test_duplicate_candidates_are_invalid():
    with pytest.raises(ValidationError):
        DecisionContext(goal="x", options=[Candidate(id="same", type=CandidateType.TOOL), Candidate(id="same", type=CandidateType.MODEL)])


def test_stateful_calls_merge_previous_state():
    engine = AcreDecisionEngine()
    first = DecisionContext(goal="Ship", session_id="s1", state=[EvidenceFact(key="payment", value=True, status=PublicStatus.VERIFIED)],
                            options=[Candidate(id="wait", type=CandidateType.WAIT)])
    engine.decide(first)
    second = DecisionContext(goal="Ship", state=[EvidenceFact(key="inventory", status=PublicStatus.UNKNOWN)],
                             options=[Candidate(id="check_inventory", type=CandidateType.OBSERVE, metadata={"resolves": ["inventory"]})])
    result = engine.decide_session("s1", second)
    assert "payment" in result.evidence_used


def test_metrics_include_model_avoidance_and_latency():
    engine = AcreDecisionEngine()
    engine.decide(DecisionContext(goal="done", metadata={"goal_satisfied": True}, options=[Candidate(id="none", type=CandidateType.NO_ACTION)]))
    metrics = engine.metrics()
    assert metrics["decision_count"] == 1
    assert metrics["no_action_count"] == 1
    assert metrics["model_calls_avoided"] == 1
    assert metrics["average_decision_latency_ms"] >= 0


def test_openapi_documents_every_public_post_contract():
    app = FastAPI()
    app.include_router(public_router)
    app.include_router(session_router)
    schema = app.openapi()
    paths = [
        "/v1/next", "/v1/route", "/v1/verify", "/v1/should-act", "/v1/observe-next",
        "/v1/attention", "/v1/model", "/v1/tool", "/v1/freshness", "/v1/conflict",
        "/v1/ask", "/v1/retry", "/v1/trust", "/v1/escalate", "/v1/check-before-act",
        "/v1/sessions/{session_id}/next", "/v1/decisions/{decision_id}/result",
    ]
    for path in paths:
        operation = schema["paths"][path]["post"]
        assert operation.get("description"), path
        assert operation["requestBody"]["content"]["application/json"].get("schema"), path
        assert operation["responses"]["200"]["content"]["application/json"].get("schema") is not None, path
        assert "422" in operation["responses"], path


def test_invalid_public_status_is_rejected():
    with pytest.raises(ValidationError):
        EvidenceFact(key="inventory", status="MODEL_SAYS_TRUE")


def test_authoritative_tool_beats_cheaper_model_for_external_fact():
    result = AcreDecisionEngine().decide(DecisionContext(
        goal="Get current payment state",
        state=[EvidenceFact(key="payment", status=PublicStatus.UNKNOWN)],
        options=[
            Candidate(id="model", type=CandidateType.MODEL, cost=0, metadata={"resolves": ["payment"]}),
            Candidate(id="payments_api", type=CandidateType.TOOL, cost=20,
                      metadata={"resolves": ["payment"], "authoritative": True}),
        ],
    ))
    assert result.mode == DecisionMode.TOOL

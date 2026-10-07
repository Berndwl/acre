"""API and dashboard routes for the interactive ACRE Use-Case Lab."""

from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, Body, HTTPException, Query
from fastapi.responses import HTMLResponse, Response

from src.acre.use_cases.session import LAB_MANAGER
from src.acre.use_cases.simulators import simulator_catalog
from src.acre.ui.use_case_lab_dashboard import render_use_case_lab
from src.acre.public_api.engine import PUBLIC_DECISION_ENGINE, PublicAPIError
from src.acre.public_api.contracts import DecisionResultRequest, ERROR_RESPONSES

router = APIRouter(tags=["ACRE Use-Case Lab"])


@router.get("/favicon.ico", include_in_schema=False)
def favicon() -> Response:
    """Avoid a noisy browser 404 for the standalone dashboard."""
    return Response(status_code=204)


def _session(session_id: str):
    try:
        return LAB_MANAGER.get(session_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Use-case session not found") from exc


@router.get("/use-cases", response_class=HTMLResponse, include_in_schema=False)
def use_case_dashboard() -> HTMLResponse:
    return HTMLResponse(render_use_case_lab())


@router.get("/use-cases/{slug}", response_class=HTMLResponse, include_in_schema=False)
def use_case_detail(slug: str) -> HTMLResponse:
    if slug not in {item["slug"] for item in simulator_catalog()}:
        raise HTTPException(status_code=404, detail="Unknown use case")
    return HTMLResponse(render_use_case_lab(slug))


@router.get("/v1/use-cases")
def list_use_cases() -> Dict[str, Any]:
    return {"items": simulator_catalog(), "count": len(simulator_catalog()), "contract": "ScenarioSimulator"}


@router.post("/v1/sessions")
def create_session(payload: Dict[str, Any] = Body(default={})) -> Dict[str, Any]:
    use_case = payload.get("use_case", "incident-response")
    if use_case not in {item["slug"] for item in simulator_catalog()}:
        raise HTTPException(status_code=422, detail="Unknown use_case")
    session = LAB_MANAGER.create(use_case, int(payload.get("seed", 1)), payload.get("preset", "easy"))
    state = session.state()
    state["api"] = {"last_endpoint": "/v1/sessions", "last_request": payload, "last_response": {"session_id": session.session_id}}
    return state


@router.get("/v1/sessions/{session_id}")
def get_session(session_id: str, ground_truth: bool = Query(False)) -> Dict[str, Any]:
    return _session(session_id).state(include_ground_truth=ground_truth)


@router.post("/v1/sessions/{session_id}/reset")
def reset_session(session_id: str, payload: Dict[str, Any] = Body(default={})) -> Dict[str, Any]:
    session = _session(session_id)
    return session.reset(payload.get("seed"), payload.get("preset"))


@router.post("/v1/sessions/{session_id}/step")
def step_session(session_id: str, payload: Dict[str, Any] = Body(default={})) -> Dict[str, Any]:
    session = _session(session_id)
    if payload.get("action"):
        decision = session.decide(payload["action"])
        result = session.execute(payload["action"], payload.get("params"), decision["decision_id"])
        return {"decision": decision, "result": result, "state": session.state()}
    return session.step()


@router.post("/v1/sessions/{session_id}/run")
def run_session(session_id: str, payload: Dict[str, Any] = Body(default={})) -> Dict[str, Any]:
    session = _session(session_id)
    steps = max(1, min(int(payload.get("steps", 5)), 30))
    trace = []
    for _ in range(steps):
        item = session.step()
        trace.append(item)
        if session.simulator.is_goal_satisfied():
            break
    return {"session_id": session_id, "trace": trace, "state": session.state()}


@router.post("/v1/sessions/{session_id}/inject")
def inject_event(session_id: str, payload: Dict[str, Any] = Body(default={})) -> Dict[str, Any]:
    session = _session(session_id)
    event = payload.get("event", "operator_event")
    result = session.simulator.inject_event(event, payload.get("params", {}))
    session._ingest(result)
    return {"result": result, "state": session.state()}


@router.post("/v1/observe")
def observe(payload: Dict[str, Any] = Body(default={})) -> Dict[str, Any]:
    session_id = payload.get("session_id")
    if session_id:
        session = _session(session_id)
    else:
        session = LAB_MANAGER.create(payload.get("use_case", "incident-response"), int(payload.get("seed", 1)), payload.get("preset", "easy"))
    state = session.observe()
    response = {"session_id": session.session_id, "observations": state, "goal_frontier": session._frontier(), "beliefs": list(session.beliefs.values())}
    return response


@router.post("/v1/decide")
def decide(payload: Dict[str, Any] = Body(default={})) -> Dict[str, Any]:
    session = _session(payload.get("session_id"))
    return session.decide(payload.get("requested_action"))


@router.post("/v1/decisions/{decision_id}/result", responses=ERROR_RESPONSES,
             summary="Report the observed result of a decision")
def decision_result(decision_id: str, request: DecisionResultRequest) -> Dict[str, Any]:
    """Compare expected and observed effects without treating dispatch as proof."""
    payload = request.model_dump(exclude_none=True)
    # The route predates the public API. Public decisions share the endpoint,
    # while legacy use-case decisions retain their original behavior.
    if PUBLIC_DECISION_ENGINE.has_decision(decision_id):
        try:
            return PUBLIC_DECISION_ENGINE.record_result(decision_id, payload)
        except PublicAPIError as exc:
            raise HTTPException(exc.status_code, detail={"code": exc.code, "message": exc.message}) from exc
    session = _session(payload.get("session_id"))
    action = payload.get("action") or (session.last_decision or {}).get("action", {}).get("id")
    if not action:
        raise HTTPException(status_code=422, detail="action is required")
    result = session.execute(action, payload.get("params"), decision_id)
    LAB_MANAGER.save_memory(session)
    return result

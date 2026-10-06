"""HTTP surface for the separate ACRE Systems Lab."""

from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, Body, HTTPException, Query
from fastapi.responses import HTMLResponse

from src.acre.systems_lab.lab import SYSTEMS_LAB
from src.acre.ui.systems_lab_dashboard import render_systems_lab

router = APIRouter(tags=["ACRE Systems Lab"])


def _session(session_id: str):
    try:
        return SYSTEMS_LAB.get(session_id)
    except KeyError as exc:
        raise HTTPException(404, "Systems Lab session not found") from exc


def _learning(learning_id: str):
    try:
        return SYSTEMS_LAB.get_learning(learning_id)
    except KeyError as exc:
        raise HTTPException(404, "Learning session not found") from exc


@router.get("/systems-lab", response_class=HTMLResponse, include_in_schema=False)
def systems_lab_dashboard() -> HTMLResponse:
    return HTMLResponse(render_systems_lab())


@router.get("/systems-lab/{slug}", response_class=HTMLResponse, include_in_schema=False)
def systems_lab_detail(slug: str) -> HTMLResponse:
    if slug not in {x["slug"] for x in SYSTEMS_LAB.catalog()}:
        raise HTTPException(404, "Unknown Systems Lab playground")
    return HTMLResponse(render_systems_lab(slug))


@router.get("/v1/systems-lab/playgrounds")
def list_playgrounds() -> Dict[str, Any]:
    return {"items": SYSTEMS_LAB.catalog(), "count": len(SYSTEMS_LAB.catalog())}


@router.post("/v1/systems-lab/sessions")
def create_session(payload: Dict[str, Any] = Body(default={})) -> Dict[str, Any]:
    slug = payload.get("playground", "causal-science")
    try:
        session = SYSTEMS_LAB.create(slug, int(payload.get("seed", 1)))
    except KeyError as exc:
        raise HTTPException(422, "Unknown playground") from exc
    return session.state()


@router.get("/v1/systems-lab/sessions/{session_id}")
def get_session(session_id: str, ground_truth: bool = Query(False)) -> Dict[str, Any]:
    return _session(session_id).state(include_ground_truth=ground_truth)


@router.post("/v1/systems-lab/sessions/{session_id}/step")
def step_session(session_id: str, payload: Dict[str, Any] = Body(default={})) -> Dict[str, Any]:
    session = _session(session_id)
    return session.step(payload.get("action"), payload.get("params"))


@router.post("/v1/systems-lab/evaluate/{slug}")
def evaluate_playground(slug: str, payload: Dict[str, Any] = Body(default={})) -> Dict[str, Any]:
    seeds = payload.get("seeds") or [1, 2, 3, 4, 5]
    try:
        return SYSTEMS_LAB.evaluate(slug, [int(s) for s in seeds])
    except KeyError as exc:
        raise HTTPException(404, "Unknown or not evaluable playground") from exc


@router.post("/v1/learning/sessions")
def create_learning_session(payload: Dict[str, Any] = Body(default={})) -> Dict[str, Any]:
    session = SYSTEMS_LAB.create_learning(payload.get("learner_id", "learner-1"), payload.get("goal", {"metric": "lap_time"}), int(payload.get("seed", 1)))
    return session.state()


@router.post("/v1/learning/{learning_id}/observe")
def learning_observe(learning_id: str, payload: Dict[str, Any] = Body(default={})) -> Dict[str, Any]:
    return _learning(learning_id).observe(payload)


@router.post("/v1/learning/{learning_id}/next-experiment")
def learning_next_experiment(learning_id: str) -> Dict[str, Any]:
    return _learning(learning_id).next_experiment()


@router.post("/v1/learning/{learning_id}/result")
def learning_result(learning_id: str, payload: Dict[str, Any] = Body(default={})) -> Dict[str, Any]:
    return _learning(learning_id).result(payload)


@router.get("/v1/learning/{learning_id}/state")
def learning_state(learning_id: str) -> Dict[str, Any]:
    return _learning(learning_id).state()

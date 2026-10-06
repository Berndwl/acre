"""Separate External Research Lab dashboard and readiness/evaluation API."""

from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, Body, HTTPException, Query
from fastapi.responses import HTMLResponse

from src.acre.external_research.lab import EXTERNAL_RESEARCH_LAB
from src.acre.ui.external_research_dashboard import render_external_research

router = APIRouter(tags=["ACRE External Research Lab"])


def _session(session_id: str):
    try:
        return EXTERNAL_RESEARCH_LAB.get_session(session_id)
    except KeyError as exc:
        raise HTTPException(404, "External Research session not found") from exc


@router.get("/external-research", response_class=HTMLResponse, include_in_schema=False)
def external_research_dashboard() -> HTMLResponse:
    return HTMLResponse(render_external_research())


@router.get("/external-research/{slug}", response_class=HTMLResponse, include_in_schema=False)
def external_research_detail(slug: str) -> HTMLResponse:
    valid = {"longmemeval", "osworld", "synthetic-hospital", "health-agent", "swe-bench", "world-models", "rl-teacher", "self-improvement", "model-arbitration"}
    if slug not in valid: raise HTTPException(404, "Unknown external research module")
    return HTMLResponse(render_external_research(slug))


@router.get("/v1/external-research/benchmarks")
def benchmark_catalog() -> Dict[str, Any]:
    return {"items": EXTERNAL_RESEARCH_LAB.benchmark_catalog(), "count": len(EXTERNAL_RESEARCH_LAB.benchmark_catalog())}


@router.get("/v1/external-research/scoreboard")
def external_scoreboard() -> Dict[str, Any]:
    return {"items": EXTERNAL_RESEARCH_LAB.external_scoreboard(), "note": "Only executed official benchmarks appear with scores."}


@router.post("/v1/external-research/benchmarks/{slug}/prepare")
def prepare_benchmark(slug: str, payload: Dict[str, Any] = Body(default={})) -> Dict[str, Any]:
    try: return EXTERNAL_RESEARCH_LAB.prepare_benchmark(slug.replace("-", "_"))
    except KeyError as exc: raise HTTPException(404, "Unknown benchmark") from exc


@router.get("/v1/external-research/artifacts")
def artifact_catalog() -> Dict[str, Any]:
    return {"directories": EXTERNAL_RESEARCH_LAB.artifact_catalog()}


@router.post("/v1/external-research/sessions")
def create_session(payload: Dict[str, Any] = Body(default={})) -> Dict[str, Any]:
    session = EXTERNAL_RESEARCH_LAB.create_session(payload.get("module", "world-models"), int(payload.get("seed", 1)))
    return session.state()


@router.get("/v1/external-research/sessions/{session_id}")
def get_session(session_id: str) -> Dict[str, Any]:
    return _session(session_id).state()


@router.post("/v1/external-research/evaluate/{module}")
def evaluate_module(module: str, payload: Dict[str, Any] = Body(default={})) -> Dict[str, Any]:
    seeds = [int(x) for x in (payload.get("seeds") or [1, 7, 21, 42, 84])]
    try: return EXTERNAL_RESEARCH_LAB.evaluate_module(module, seeds)
    except KeyError as exc: raise HTTPException(404, "Unknown controlled module") from exc

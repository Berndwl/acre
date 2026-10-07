"""Public Verified Action Runtime API."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, ConfigDict, Field

from src.acre.capability_lab.registry import CAPABILITY_REGISTRY
from src.acre.verified_actions.runtime import VERIFIED_ACTION_RUNTIME
from src.acre.ui.verified_action_dashboard import render_verified_action_lab
from pathlib import Path
import json


router = APIRouter(prefix="/v1", tags=["ACRE Verified Actions"])
RESULT_PATH = Path(__file__).resolve().parents[3] / "results" / "verified_action_runtime_v01" / "summary" / "full_results.json"


class PrepareActionRequest(BaseModel):
    model_config = ConfigDict(json_schema_extra={"example": {"decision_id": "dec_123", "capability": "calendar.create_event", "arguments": {"title": "Lunch", "start": "2026-10-08T12:30:00+02:00"}, "observed_state": {"time_available": True}}})
    decision_id: Optional[str] = None
    goal_id: Optional[str] = None
    capability: str
    arguments: Dict[str, Any] = Field(default_factory=dict)
    observed_state: Dict[str, Any] = Field(default_factory=dict)
    preconditions: Optional[List[Dict[str, Any]]] = None
    expected_effects: Optional[List[Dict[str, Any]]] = None
    verification: Optional[Dict[str, Any]] = None
    idempotency_key: Optional[str] = None
    authorized: bool = False
    dry_run: bool = False
    metadata: Dict[str, Any] = Field(default_factory=dict)


class ExecuteActionRequest(BaseModel):
    authorized: bool = False


class RepairRequest(BaseModel):
    repair_mode: str = "PREPARE_ONLY"


class PreconditionsRequest(BaseModel):
    capability: str
    observed_state: Dict[str, Any] = Field(default_factory=dict)
    preconditions: Optional[List[Dict[str, Any]]] = None


class EffectsRequest(BaseModel):
    expected: List[Dict[str, Any]]
    observed: Dict[str, Any]
    observation_sources: List[str] = Field(default_factory=list)


def _action(action) -> Dict[str, Any]:
    result = action.to_dict()
    result["verification_required"] = action.verification_plan.strategy != "NONE"
    result["repair_required"] = action.status in {"VERIFIED_PARTIAL", "VERIFIED_FAILURE", "REPAIR_REQUIRED"}
    return result


@router.post("/actions/prepare", summary="Prepare an executable action without executing it")
def prepare_action(request: PrepareActionRequest) -> Dict[str, Any]:
    try:
        action = VERIFIED_ACTION_RUNTIME.prepare(
            capability_id=request.capability,
            arguments=request.arguments,
            decision_id=request.decision_id,
            goal_id=request.goal_id,
            observed_state=request.observed_state,
            preconditions=request.preconditions,
            expected_effects=request.expected_effects,
            verification=request.verification,
            idempotency_key=request.idempotency_key,
            authorized=request.authorized,
            dry_run=request.dry_run,
            metadata=request.metadata,
        )
        return _action(action)
    except KeyError as exc:
        raise HTTPException(404, detail={"code": "INVALID_CAPABILITY", "message": f"Unknown capability: {request.capability}"}) from exc


@router.post("/actions/{action_id}/execute", summary="Execute a prepared action without claiming verified success")
def execute_action(action_id: str, request: ExecuteActionRequest = ExecuteActionRequest()) -> Dict[str, Any]:
    try:
        return _action(VERIFIED_ACTION_RUNTIME.execute(action_id, request.authorized))
    except KeyError as exc:
        raise HTTPException(404, detail={"code": "UNKNOWN_ACTION", "message": "Action was not found."}) from exc
    except ValueError as exc:
        raise HTTPException(409, detail={"code": "INVALID_ACTION_STATE", "message": str(exc)}) from exc


@router.post("/actions/{action_id}/verify", summary="Observe world state and compare it with expected effects")
def verify_action(action_id: str) -> Dict[str, Any]:
    try:
        return _action(VERIFIED_ACTION_RUNTIME.verify(action_id))
    except KeyError as exc:
        raise HTTPException(404, detail={"code": "UNKNOWN_ACTION", "message": "Action was not found."}) from exc


@router.post("/actions/{action_id}/repair", summary="Prepare or execute a postcondition-guided repair")
def repair_action(action_id: str, request: RepairRequest = RepairRequest()) -> Dict[str, Any]:
    try:
        return VERIFIED_ACTION_RUNTIME.repair(action_id, prepare_only=request.repair_mode != "EXECUTE")
    except KeyError as exc:
        raise HTTPException(404, detail={"code": "UNKNOWN_ACTION", "message": "Action was not found."}) from exc


@router.post("/actions/{action_id}/rollback", summary="Rollback only when reversibility is explicitly registered")
def rollback_action(action_id: str) -> Dict[str, Any]:
    try:
        return _action(VERIFIED_ACTION_RUNTIME.rollback(action_id))
    except KeyError as exc:
        raise HTTPException(404, detail={"code": "UNKNOWN_ACTION", "message": "Action was not found."}) from exc
    except ValueError as exc:
        raise HTTPException(409, detail={"code": "ROLLBACK_UNAVAILABLE", "message": str(exc)}) from exc


@router.get("/actions/{action_id}", summary="Read an action lifecycle and audit history")
def get_action(action_id: str) -> Dict[str, Any]:
    try:
        return _action(VERIFIED_ACTION_RUNTIME.get(action_id))
    except KeyError as exc:
        raise HTTPException(404, detail={"code": "UNKNOWN_ACTION", "message": "Action was not found."}) from exc


@router.post("/preconditions/check", summary="Check registered action preconditions without executing")
def check_preconditions(request: PreconditionsRequest) -> Dict[str, Any]:
    capability = CAPABILITY_REGISTRY.get(request.capability)
    if capability is None:
        raise HTTPException(404, detail={"code": "INVALID_CAPABILITY", "message": "Capability was not found."})
    preconditions = request.preconditions if request.preconditions is not None else [
        {"id": key, "key": key, "expected": True} for key in capability.preconditions
    ]
    result = VERIFIED_ACTION_RUNTIME.check_preconditions(capability, preconditions, request.observed_state)
    return {"capability": capability.id, **result, "next": None if result["ready"] else "OBSERVE_OR_REPAIR"}


@router.post("/effects/verify", summary="Verify third-party effects against explicit observations")
def verify_effects(request: EffectsRequest) -> Dict[str, Any]:
    source = request.observation_sources[0] if request.observation_sources else "EXTERNAL_OBSERVATION"
    effects = []
    for expected in request.expected:
        key = expected["key"]
        value = expected.get("expected", expected.get("value"))
        actual = request.observed.get(key)
        effects.append({"key": key, "expected": value, "actual": actual, "verified": actual == value, "verified_by": source})
    matched = sum(effect["verified"] for effect in effects)
    status = "VERIFIED_SUCCESS" if matched == len(effects) else "VERIFIED_PARTIAL" if matched else "VERIFIED_FAILURE"
    return {"status": status, "effects": effects, "provenance": "VERIFIED_CURRENT_RESULT"}


@router.get("/verified-actions/latest", summary="Read the latest frozen verified-action benchmark")
def latest_results() -> Dict[str, Any]:
    return json.loads(RESULT_PATH.read_text(encoding="utf-8")) if RESULT_PATH.exists() else {"status": "NOT_RUN"}


lab_router = APIRouter(tags=["ACRE Verified Action Lab"])


@lab_router.get("/verified-action-lab", response_class=HTMLResponse, include_in_schema=False)
@lab_router.get("/verified-action-lab/{page}", response_class=HTMLResponse, include_in_schema=False)
def dashboard(page: str = "overview") -> HTMLResponse:
    pages = {"overview", "preconditions", "postconditions", "partial-success", "idempotency", "repair", "domains", "results"}
    if page not in pages:
        raise HTTPException(404, "Unknown verified-action lab page")
    return HTMLResponse(render_verified_action_lab(page))

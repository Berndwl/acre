"""Thin public wrappers for the repository-controlled native runtime."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, ConfigDict, Field

from src.acre.native_computer.win32_provider import RestrictedWin32Provider
from src.acre.public_api.contracts import Candidate, CandidateType, DecisionContext, EvidenceFact, PublicStatus
from src.acre.public_api.engine import PUBLIC_DECISION_ENGINE
from src.acre.ui.native_computer_dashboard import render_native_computer_lab


router = APIRouter(prefix="/v1/computer", tags=["ACRE Native Computer Use"])
lab_router = APIRouter(tags=["ACRE Native Computer Use Lab"])
RESULT_PATH = Path(__file__).resolve().parents[3] / "results" / "native_computer_use_v01" / "summary" / "latest.json"


class NativeStateRequest(BaseModel):
    title_prefixes: List[str] = Field(default_factory=lambda: ["ACRE Native Fixture"])
    include_unallowed: bool = False


class NativeNextRequest(BaseModel):
    model_config = ConfigDict(json_schema_extra={"example": {
        "goal": "Save the address in the controlled fixture",
        "known": {"street": "Keizersgracht 1", "city": "Amsterdam", "postcode": None},
        "actions": [{"id": "read_postcode", "kind": "OBSERVE", "resolves": ["postcode"]}, {"id": "save_button", "kind": "ACTION", "requires": ["postcode"]}],
    }})
    goal: str
    known: Dict[str, Any] = Field(default_factory=dict)
    actions: List[Dict[str, Any]] = Field(default_factory=list)
    request_id: Optional[str] = None


@router.post("/state", summary="Read structured state from explicitly allowed native windows")
@router.post("/observe", summary="Observe explicitly allowed native windows")
def observe_native(request: NativeStateRequest = NativeStateRequest()) -> Dict[str, Any]:
    try:
        provider = RestrictedWin32Provider(request.title_prefixes)
        return provider.observe(include_unallowed=request.include_unallowed).to_dict()
    except RuntimeError as exc:
        raise HTTPException(503, detail={"code": "NATIVE_PROVIDER_UNAVAILABLE", "message": str(exc)}) from exc


@router.post("/next", summary="Choose the next justified native observation or action")
def next_native(request: NativeNextRequest) -> Dict[str, Any]:
    facts = [EvidenceFact(
        key=key, value=value,
        status=PublicStatus.VERIFIED if value is not None else PublicStatus.UNKNOWN,
        source="WIN32_OBSERVATION" if value is not None else None,
        provenance="ENVIRONMENT_OBSERVATION" if value is not None else None,
    ) for key, value in request.known.items()]
    options = []
    for action in request.actions:
        raw_type = str(action.get("kind", "ACTION")).upper()
        candidate_type = CandidateType.OBSERVE if raw_type == "OBSERVE" else CandidateType.NO_ACTION if raw_type == "NO_ACTION" else CandidateType.TOOL
        metadata = {key: value for key, value in action.items() if key not in {"id", "kind", "description"}}
        options.append(Candidate(id=action["id"], type=candidate_type, description=action.get("description"), metadata=metadata))
    response = PUBLIC_DECISION_ENGINE.decide(DecisionContext(
        goal=request.goal, state=facts, options=options, request_id=request.request_id,
        metadata={"surface": "NATIVE_COMPUTER", "untrusted_ui_cannot_modify_policy": True},
    ))
    result = response.model_dump(mode="json")
    result["execution_status"] = "NOT_DISPATCHED"
    result["verification_required"] = result["mode"] != "NO_ACTION"
    return result


@router.get("/results/latest", summary="Read the latest native benchmark evidence")
def latest_native_results() -> Dict[str, Any]:
    return json.loads(RESULT_PATH.read_text(encoding="utf-8")) if RESULT_PATH.exists() else {"status": "NOT_PREPARED"}


@lab_router.get("/computer-use-lab/native", response_class=HTMLResponse, include_in_schema=False)
@lab_router.get("/computer-use-lab/native/{page}", response_class=HTMLResponse, include_in_schema=False)
def native_dashboard(page: str = "overview") -> HTMLResponse:
    allowed = {"overview", "tasks", "perception", "actions", "verification", "repair", "models", "failures", "results"}
    if page not in allowed:
        raise HTTPException(404, "Unknown native computer-use page")
    return HTMLResponse(render_native_computer_lab(page))

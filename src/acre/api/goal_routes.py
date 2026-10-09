"""ACRE v1.1 persistent Goal resource."""

from __future__ import annotations

import json
from typing import Any, Dict, List, Literal, Optional

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field

from src.acre.developer_platform.runtime import DEVELOPER_PLATFORM
from src.acre.goals.controller import GOAL_CONTROLLER


router = APIRouter()


class GoalCreate(BaseModel):
    model_config = ConfigDict(json_schema_extra={"example": {
        "objective": "Keep order 1842 moving until delivery is verified.",
        "kind": "ACHIEVEMENT", "execution_mode": "MANAGED",
        "capabilities": ["orders.get"],
        "policies": {"attention_policy": {"event_types": ["ORDER_UPDATED"]}},
    }})
    objective: str = Field(min_length=1)
    kind: Literal["ACHIEVEMENT", "MAINTENANCE"] = "ACHIEVEMENT"
    execution_mode: Literal["MANAGED", "BYO_EXECUTOR"] = "MANAGED"
    semantic_policy: Literal["AUTO", "NO_MODEL", "LOCAL_ONLY"] = "AUTO"
    capabilities: List[str] = Field(default_factory=list)
    capability_mode: Optional[Literal["EXPLICIT", "GROUPS", "AUTO", "HYBRID"]] = None
    capability_groups: List[str] = Field(default_factory=list)
    capability_policy: Dict[str, Any] = Field(default_factory=dict)
    policies: Dict[str, Any] = Field(default_factory=dict)
    learning_policy: Dict[str, Any] = Field(default_factory=dict)
    attention_policy: Dict[str, Any] = Field(default_factory=dict)
    budgets: Dict[str, Any] = Field(default_factory=dict)
    context: Dict[str, Any] = Field(default_factory=dict)
    state: Dict[str, Any] = Field(default_factory=dict)
    requirements: List[Dict[str, Any]] = Field(default_factory=list)
    hypotheses: List[Dict[str, Any]] = Field(default_factory=list)
    workspace_id: str = "local"


class GoalPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    objective: Optional[str] = Field(None, min_length=1)
    policies: Optional[Dict[str, Any]] = None
    budgets: Optional[Dict[str, Any]] = None
    context: Optional[Dict[str, Any]] = None


class GoalEvent(BaseModel):
    event_id: Optional[str] = None
    workspace_id: str = "local"
    source: str = "external"
    type: str = Field(min_length=1)
    entity: Optional[str] = None
    payload: Dict[str, Any] = Field(default_factory=dict)
    timestamp: Optional[str] = None


class SkillValidation(BaseModel):
    held_out_success: bool = False
    failure_injection_passed: bool = False
    success_rate: Optional[float] = None
    failure_classes: List[str] = Field(default_factory=list)


def _goal(goal_id: str):
    try: return GOAL_CONTROLLER.get(goal_id)
    except KeyError: raise HTTPException(404, detail={"error":{"code":"GOAL_NOT_FOUND","message":"Goal was not found."}})


def _conflict(exc: ValueError):
    raise HTTPException(409, detail={"error":{"code":str(exc),"message":str(exc).replace("_", " ").title()}})


@router.post("/v1/goals", tags=["Goals"], summary="Create a persistent objective controller")
def create_goal(body: GoalCreate):
    try: return GOAL_CONTROLLER.create(body.model_dump(exclude_none=True)).public()
    except KeyError as exc: raise HTTPException(404, detail={"error":{"code":"CAPABILITY_NOT_FOUND","message":f"Capability {exc.args[0]!r} was not found."}})
    except ValueError as exc: raise HTTPException(422, detail={"error":{"code":"INVALID_GOAL","message":str(exc)}})


@router.get("/v1/goals", tags=["Goals"], summary="List persistent goals")
def list_goals(workspace_id: str = "local", status: Optional[str] = None):
    return {"goals": [item.public() for item in GOAL_CONTROLLER.list(workspace_id, status)]}


@router.get("/v1/goals/{goal_id}", tags=["Goals"], summary="Read a persistent goal")
def get_goal(goal_id: str): return _goal(goal_id).public()


@router.patch("/v1/goals/{goal_id}", tags=["Goals"], summary="Revise mutable goal configuration")
def patch_goal(goal_id: str, body: GoalPatch):
    try: return GOAL_CONTROLLER.patch(goal_id, body.model_dump(exclude_none=True)).public()
    except KeyError: return _goal(goal_id).public()
    except ValueError as exc: _conflict(exc)


@router.post("/v1/goals/{goal_id}/pause", tags=["Goals"], summary="Pause autonomous scheduling")
def pause_goal(goal_id: str):
    try: return GOAL_CONTROLLER.pause(goal_id).public()
    except KeyError: return _goal(goal_id).public()
    except ValueError as exc: _conflict(exc)


@router.post("/v1/goals/{goal_id}/resume", tags=["Goals"], summary="Resume a paused goal")
def resume_goal(goal_id: str):
    try: return GOAL_CONTROLLER.resume(goal_id).public()
    except KeyError: return _goal(goal_id).public()
    except ValueError as exc: _conflict(exc)


@router.post("/v1/goals/{goal_id}/cancel", tags=["Goals"], summary="Cancel a goal without deleting history")
def cancel_goal(goal_id: str):
    try: return GOAL_CONTROLLER.cancel(goal_id).public()
    except KeyError: return _goal(goal_id).public()


@router.get("/v1/goals/{goal_id}/state", tags=["Goal Introspection"], summary="Read reconciled objective state")
def goal_state(goal_id: str):
    item = _goal(goal_id)
    return {"goal_id": item.id, "status": item.status, "revision": item.revision, "state": item.state,
            "active_run_id": item.active_run_id, "child_run_count": len(item.child_run_ids)}


@router.get("/v1/goals/{goal_id}/frontier", tags=["Goal Introspection"], summary="Read open and satisfied requirements")
def goal_frontier(goal_id: str):
    item = _goal(goal_id)
    return {"goal_id": item.id, "requirements": [row.to_dict() for row in item.requirements],
            "open": [row.id for row in item.requirements if row.status == "OPEN"],
            "complete": item.status == "SATISFIED"}


@router.get("/v1/goals/{goal_id}/plan", tags=["Goal Introspection"], summary="Read the current bounded plan")
def goal_plan(goal_id: str):
    item = _goal(goal_id); return {"goal_id": item.id, "revision": item.revision, "nodes": [row.to_dict() for row in item.plan]}


@router.get("/v1/goals/{goal_id}/evidence", tags=["Goal Introspection"], summary="Read verified or observed child-run evidence")
def goal_evidence(goal_id: str):
    item = _goal(goal_id); return {"goal_id": item.id, "items": [row.to_dict() for row in item.evidence]}


@router.get("/v1/goals/{goal_id}/hypotheses", tags=["Goal Introspection"], summary="Read goal-owned hypotheses")
def goal_hypotheses(goal_id: str):
    item = _goal(goal_id); return {"goal_id": item.id, "hypotheses": [row.to_dict() for row in item.hypotheses]}


@router.get("/v1/goals/{goal_id}/knowledge", tags=["Goal Introspection"], summary="Read shared knowledge referenced by this goal")
def goal_knowledge(goal_id: str):
    from src.acre.v2.runtime import V2_RUNTIME
    item = _goal(goal_id); rows = [V2_RUNTIME.store.get_knowledge(key) for key in item.knowledge_refs]
    return {"goal_id": item.id, "knowledge": [row.to_dict() for row in rows if row]}


@router.get("/v1/goals/{goal_id}/skills", tags=["Goal Introspection"], summary="Read validated shared skills applicable to this goal")
def goal_skills(goal_id: str):
    from src.acre.v2.runtime import V2_RUNTIME
    item = _goal(goal_id); rows = [V2_RUNTIME.store.get_skill(key) for key in item.skill_refs]
    return {"goal_id": item.id, "skills": [row.to_dict() for row in rows if row]}


@router.post("/v1/goals/{goal_id}/skills/{skill_id}/validate", tags=["Goal Introspection"], summary="Validate a referenced skill for this goal")
def validate_goal_skill(goal_id: str, skill_id: str, body: SkillValidation):
    try: return {"goal_id": goal_id, "skill": GOAL_CONTROLLER.validate_skill(goal_id, skill_id, body.model_dump()).to_dict()}
    except KeyError: raise HTTPException(404, detail={"error":{"code":"SKILL_NOT_FOUND","message":"Applicable skill was not found."}})


@router.get("/v1/goals/{goal_id}/runs", tags=["Goal Introspection"], summary="List bounded child runs")
def goal_runs(goal_id: str):
    item = _goal(goal_id); rows = []
    for run_id in item.child_run_ids:
        run = DEVELOPER_PLATFORM.runs.get(run_id)
        rows.append(run.public(DEVELOPER_PLATFORM.actions) if run else {"run_id": run_id, "status": "NOT_LOADED", "parent_goal_id": item.id})
    return {"goal_id": item.id, "runs": rows}


@router.get("/v1/goals/{goal_id}/trace", tags=["Goal Introspection"], summary="Read high-level goal decisions without child action detail")
def goal_trace(goal_id: str):
    item = _goal(goal_id); return {"goal_id": item.id, "events": [row.to_dict() for row in item.trace], "child_trace_embedded": False, "chain_of_thought_exposed": False}


@router.get("/v1/goals/{goal_id}/events", tags=["Goal Events"], summary="Stream high-level goal events as SSE")
def goal_events(goal_id: str):
    item = _goal(goal_id)
    def stream():
        for row in item.trace:
            yield f"id: {row.sequence}\nevent: {row.type.lower().replace('_', '.')}\ndata: {json.dumps(row.to_dict(), default=str)}\n\n"
    return StreamingResponse(stream(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})


@router.post("/v1/goals/{goal_id}/events", tags=["Goal Events"], summary="Publish an untrusted event to one goal")
def publish_goal_event(goal_id: str, body: GoalEvent):
    _goal(goal_id)
    return GOAL_CONTROLLER.publish_event(body.model_dump(exclude_none=True), goal_id)


@router.post("/v1/goals/events", tags=["Goal Events"], summary="Publish an untrusted event for attention matching")
def publish_global_goal_event(body: GoalEvent):
    return GOAL_CONTROLLER.publish_event(body.model_dump(exclude_none=True))

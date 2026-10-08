from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field

from .runtime import V2_RUNTIME


class RunCreate(BaseModel):
    model_config = ConfigDict(json_schema_extra={"example": {
        "goal":"Mark order 1842 as shipped after confirming it exists.", "execution_mode":"MANAGED",
        "capabilities":["orders.get","orders.mark_shipped"],
        "requirements":[
          {"id":"order-known","type":"OBSERVATION_REQUIRED","description":"Read order","target":{"path":"order.status","operator":"exists"},"capability_id":"orders.get","arguments":{"order_id":1842}},
          {"id":"order-shipped","type":"ACTION_REQUIRED","description":"Ship order","target":{"path":"order.status","operator":"equals","value":"SHIPPED"},"depends_on":["order-known"],"capability_id":"orders.mark_shipped","arguments":{"order_id":1842}}
        ]
    }})
    goal: str = Field(min_length=1)
    execution_mode: str = "MANAGED"
    capability_mode: str = "EXPLICIT"
    capabilities: List[str] = Field(default_factory=list)
    capability_groups: List[str] = Field(default_factory=list)
    capability_policy: Dict[str, Any] = Field(default_factory=dict)
    learning_policy: Dict[str, Any] = Field(default_factory=dict)
    attention_policy: Dict[str, Any] = Field(default_factory=dict)
    budgets: Dict[str, Any] = Field(default_factory=dict)
    context: Dict[str, Any] = Field(default_factory=dict)
    state: Dict[str, Any] = Field(default_factory=dict)
    requirements: List[Dict[str, Any]] = Field(default_factory=list)
    hypotheses: List[Dict[str, Any]] = Field(default_factory=list)
    workspace_id: str = "local"


class InputBody(BaseModel): values: Dict[str, Any] = Field(default_factory=dict)
class AuthorizeBody(BaseModel): capability_id: str
class ResultBody(BaseModel): result: Dict[str, Any] = Field(default_factory=dict)
class KnowledgeQuery(BaseModel):
    workspace_id: str = "local"; environment: Optional[str] = None; subject: Optional[str] = None
    relation: Optional[str] = None; include_stale: bool = False
class SkillBody(BaseModel):
    id: Optional[str] = None; workspace_id: str = "local"; name: str; description: str = ""; goal_pattern: str
    prerequisites: List[Dict[str, Any]] = Field(default_factory=list); steps: List[Dict[str, Any]] = Field(default_factory=list)
    allowed_capabilities: List[str] = Field(default_factory=list); verification_requirements: List[Dict[str, Any]] = Field(default_factory=list)
    status: str = "DRAFT"; version: int = 1; provenance: Dict[str, Any] = Field(default_factory=dict)
class ValidateSkillBody(BaseModel):
    held_out_success: bool = False; failure_injection_passed: bool = False
    success_rate: Optional[float] = None; failure_classes: List[str] = Field(default_factory=list)
class EventBody(BaseModel):
    id: Optional[str] = None; workspace_id: str = "local"; source: str; type: str
    entity: Optional[str] = None; payload: Dict[str, Any] = Field(default_factory=dict)
    trust: str = "UNVERIFIED"; timestamp: Optional[str] = None


def _run(run_id):
    try: return V2_RUNTIME.get(run_id)
    except KeyError: raise HTTPException(404, detail={"error":{"code":"RUN_NOT_FOUND","message":"Run was not found."}})


def create_v2_app() -> FastAPI:
    app = FastAPI(title="ACRE Public API v2", version="2.0.0-alpha", openapi_version="3.1.0",
                  description="Persistent adaptive control runtime. v1 remains frozen and independent.")

    @app.post("/runs", tags=["V2 Runs"])
    def create_run(body: RunCreate):
        try: return V2_RUNTIME.create_run(body.model_dump(exclude_none=True)).public()
        except KeyError as exc: raise HTTPException(404, detail={"error":{"code":"CAPABILITY_NOT_FOUND","message":str(exc)}})
        except ValueError as exc: raise HTTPException(422, detail={"error":{"code":"INVALID_REQUEST","message":str(exc)}})

    @app.get("/runs/{run_id}", tags=["V2 Runs"])
    def get_run(run_id: str): return _run(run_id).public()

    @app.post("/runs/{run_id}/cancel", tags=["V2 Runs"])
    def cancel(run_id: str): return V2_RUNTIME.cancel(_run(run_id).id).public()

    @app.post("/runs/{run_id}/resume", tags=["V2 Runs"])
    def resume(run_id: str):
        try: return V2_RUNTIME.resume(_run(run_id).id).public()
        except ValueError as exc: raise HTTPException(409, detail={"error":{"code":"RUN_NOT_RESUMABLE","message":str(exc)}})

    @app.post("/runs/{run_id}/input", tags=["V2 Runs"])
    def provide_input(run_id: str, body: InputBody):
        try: return V2_RUNTIME.provide_input(_run(run_id).id, body.values).public()
        except ValueError as exc: raise HTTPException(409, detail={"error":{"code":"RUN_NOT_WAITING_FOR_INPUT","message":str(exc)}})

    @app.post("/runs/{run_id}/authorize", tags=["V2 Runs"])
    def authorize(run_id: str, body: AuthorizeBody):
        try: return V2_RUNTIME.authorize(_run(run_id).id, body.capability_id).public()
        except ValueError as exc: raise HTTPException(409, detail={"error":{"code":"RUN_NOT_WAITING_FOR_AUTHORIZATION","message":str(exc)}})

    @app.post("/runs/{run_id}/actions/{action_id}/result", tags=["V2 Runs"])
    def submit_result(run_id: str, action_id: str, body: ResultBody):
        try: return V2_RUNTIME.submit_result(_run(run_id).id, action_id, body.result).public()
        except ValueError as exc: raise HTTPException(409, detail={"error":{"code":"ACTION_NOT_PENDING","message":str(exc)}})

    @app.get("/runs/{run_id}/state", tags=["V2 Introspection"])
    def state(run_id: str):
        r=_run(run_id); return {"run_id":r.id,"goal":r.goal,"status":r.status,"state":r.state,"requirements":[x.to_dict() for x in r.requirements],"knowledge_refs":r.knowledge_refs,"budgets":r.budgets,"counters":r.counters}

    @app.get("/runs/{run_id}/trace", tags=["V2 Introspection"])
    def trace(run_id: str): return {"run_id":run_id,"trace":[x.to_dict() for x in _run(run_id).trace]}

    @app.get("/runs/{run_id}/events", tags=["V2 Introspection"])
    def events(run_id: str):
        def stream():
            for item in _run(run_id).trace: yield f"id: {item.sequence}\nevent: {item.type}\ndata: {json.dumps(item.to_dict(), default=str)}\n\n"
        return StreamingResponse(stream(), media_type="text/event-stream")

    @app.get("/runs/{run_id}/frontier", tags=["V2 Introspection"])
    def frontier(run_id: str): return {"run_id":run_id,"requirements":[x.to_dict() for x in _run(run_id).requirements]}

    @app.get("/runs/{run_id}/evidence", tags=["V2 Introspection"])
    def evidence(run_id: str): return {"run_id":run_id,"evidence":[x.to_dict() for x in _run(run_id).evidence]}

    @app.get("/runs/{run_id}/hypotheses", tags=["V2 Introspection"])
    def hypotheses(run_id: str): return {"run_id":run_id,"hypotheses":[x.to_dict() for x in _run(run_id).hypotheses]}

    @app.get("/runs/{run_id}/plan", tags=["V2 Introspection"])
    def plan(run_id: str): return {"run_id":run_id,"nodes":[x.to_dict() for x in _run(run_id).plan]}

    @app.post("/skills", tags=["V2 Skills"])
    def create_skill(body: SkillBody):
        try: return {"skill":V2_RUNTIME.create_skill(body.model_dump(exclude_none=True), body.workspace_id).to_dict()}
        except ValueError as exc: raise HTTPException(422, detail={"error":{"code":str(exc),"message":str(exc)}})

    @app.get("/skills", tags=["V2 Skills"])
    def list_skills(workspace_id: str = "local"): return {"skills":[x.to_dict() for x in V2_RUNTIME.store.list_skills(workspace_id)]}

    @app.get("/skills/{skill_id}", tags=["V2 Skills"])
    def get_skill(skill_id: str):
        item=V2_RUNTIME.store.get_skill(skill_id)
        if not item: raise HTTPException(404, detail={"error":{"code":"SKILL_NOT_FOUND","message":"Skill was not found."}})
        return {"skill":item.to_dict()}

    @app.put("/skills/{skill_id}", tags=["V2 Skills"])
    def replace_skill(skill_id: str, body: SkillBody):
        data=body.model_dump(exclude_none=True); data["id"]=skill_id
        return {"skill":V2_RUNTIME.create_skill(data, body.workspace_id).to_dict()}

    @app.delete("/skills/{skill_id}", tags=["V2 Skills"])
    def delete_skill(skill_id: str):
        if not V2_RUNTIME.store.delete_skill(skill_id): raise HTTPException(404, detail={"error":{"code":"SKILL_NOT_FOUND","message":"Skill was not found."}})
        return {"status":"DELETED","skill_id":skill_id}

    @app.post("/skills/{skill_id}/validate", tags=["V2 Skills"])
    def validate_skill(skill_id: str, body: ValidateSkillBody):
        try: return {"skill":V2_RUNTIME.validate_skill(skill_id, body.model_dump()).to_dict()}
        except KeyError: raise HTTPException(404, detail={"error":{"code":"SKILL_NOT_FOUND","message":"Skill was not found."}})

    @app.get("/knowledge", tags=["V2 Knowledge"])
    def knowledge(workspace_id: str="local", environment: Optional[str]=None):
        return {"knowledge":[x.to_dict() for x in V2_RUNTIME.store.query_knowledge(workspace_id, environment)]}

    @app.post("/knowledge/query", tags=["V2 Knowledge"])
    def query_knowledge(body: KnowledgeQuery):
        return {"knowledge":[x.to_dict() for x in V2_RUNTIME.store.query_knowledge(body.workspace_id, body.environment, body.subject, body.relation, body.include_stale)]}

    @app.get("/knowledge/{knowledge_id}", tags=["V2 Knowledge"])
    def get_knowledge(knowledge_id: str):
        item=V2_RUNTIME.store.get_knowledge(knowledge_id)
        if not item: raise HTTPException(404, detail={"error":{"code":"KNOWLEDGE_NOT_FOUND","message":"Knowledge was not found."}})
        return {"knowledge":item.to_dict()}

    @app.post("/events", tags=["V2 Events"])
    def publish_event(body: EventBody): return V2_RUNTIME.publish_event(body.model_dump(exclude_none=True))

    @app.get("/health", tags=["V2 System"])
    def health(): return {"status":"online","version":V2_RUNTIME.version,"release_stage":"alpha"}
    return app

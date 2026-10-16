"""ACRE Developer Platform v0.1 public HTTP surface."""

from __future__ import annotations

import json
import time
from typing import Any, Dict, List, Optional, Literal
from uuid import uuid4

from fastapi import APIRouter, Body, Header, HTTPException, Query
from fastapi.responses import HTMLResponse, StreamingResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator

from src.acre.developer_platform.contracts import CapabilityGroup, ExecutorResource, PlatformCapability
from src.acre.developer_platform.registry import CAPABILITIES, CAPABILITY_DISCOVERY, CAPABILITY_GROUPS, EXECUTORS
from src.acre.developer_platform.runtime import DEVELOPER_PLATFORM
from src.acre.ui.developer_platform_playground import DEVELOPER_PLATFORM_PLAYGROUND

router = APIRouter()


class RunResponseOptions(BaseModel):
    mode: Literal["RAW", "ANSWER", "AUTO"] = "RAW"


class RunAnswerOutputOptions(BaseModel):
    enabled: bool = True
    locale: Optional[str] = Field(default=None, min_length=2, max_length=35)
    style: Literal["CONCISE", "STANDARD", "DETAILED"] = "STANDARD"


class RunDecisionOption(BaseModel):
    id: str = Field(min_length=1, max_length=128)
    description: str = Field(min_length=1, max_length=1000)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class RunDecisionOutputOptions(BaseModel):
    enabled: bool = True
    question: str = Field(min_length=1, max_length=2000)
    options: List[RunDecisionOption] = Field(min_length=2, max_length=50)
    allow_abstain: bool = True
    minimum_confidence: float = Field(default=0.65, ge=0.0, le=1.0)
    normalize_prior: bool = True

    @field_validator("options")
    @classmethod
    def unique_option_ids(cls, value: List[RunDecisionOption]) -> List[RunDecisionOption]:
        ids = [item.id for item in value]
        if len(ids) != len(set(ids)):
            raise ValueError("decision option ids must be unique")
        return value


class RunOutputsOptions(BaseModel):
    answer: Optional[RunAnswerOutputOptions] = None
    decision: Optional[RunDecisionOutputOptions] = None


class GroundedRunAnswer(BaseModel):
    """Concise presentation whose evidence references resolve on the Run."""
    model_config = ConfigDict(extra="allow")
    status: Literal["ANSWERED", "PARTIAL", "INSUFFICIENT_EVIDENCE", "NEEDS_USER_INPUT"]
    text: str
    evidence_refs: List[str] = Field(default_factory=list)
    missing_requirements: List[str] = Field(default_factory=list)


class GroundedRunDecision(BaseModel):
    model_config = ConfigDict(extra="allow")
    status: Literal["DECIDED", "AMBIGUOUS", "INSUFFICIENT_EVIDENCE", "NEEDS_USER_INPUT", "NOT_APPLICABLE", "BLOCKED"]
    selected_option_id: Optional[str] = None
    confidence: Optional[float] = None
    confidence_kind: Optional[Literal["MODEL_PROBABILITY", "NORMALIZED_SIMILARITY"]] = None
    probabilities: Dict[str, float] = Field(default_factory=dict)
    prediction_set: List[str] = Field(default_factory=list)
    evidence_refs: List[str] = Field(default_factory=list)
    missing_requirements: List[str] = Field(default_factory=list)


class RunOutputs(BaseModel):
    answer: Optional[GroundedRunAnswer] = None
    decision: Optional[GroundedRunDecision] = None


class RunPublicResponse(BaseModel):
    """Additive public Run representation; unknown future fields are preserved."""
    model_config = ConfigDict(extra="allow")
    run_id: str
    status: str
    original_request: Optional[str] = None
    response: RunResponseOptions = Field(default_factory=RunResponseOptions)
    outputs: RunOutputs = Field(default_factory=RunOutputs)
    answer: Optional[GroundedRunAnswer] = None


class RunRequest(BaseModel):
    model_config = ConfigDict(json_schema_extra={"examples":[
        {"goal":"Mark order 1842 as shipped.","execution_mode":"MANAGED","capabilities":["orders.get","orders.mark_shipped"]},
        {"goal":"Why is order 381 delayed?","capability_mode":"GROUPS","capability_groups":["commerce.orders","logistics.shipping"]},
        {"goal":"Why is order 381 delayed?","capability_mode":"AUTO"},
        {"goal":"Resolve the shipping issue.","capability_mode":"HYBRID","capabilities":["orders.get"],"capability_groups":["logistics.shipping"]},
    ]})
    goal: str = Field(min_length=1)
    execution_mode: str = "MANAGED"
    capabilities: List[str] = Field(default_factory=list)
    capability_mode: Optional[Literal["EXPLICIT", "GROUPS", "AUTO", "HYBRID"]] = None
    capability_groups: List[str] = Field(default_factory=list)
    capability_policy: Dict[str, Any] = Field(default_factory=dict)
    context: Dict[str, Any] = Field(default_factory=dict)
    semantic_policy: str = "AUTO"
    policy: Dict[str, Any] = Field(default_factory=dict)
    response: RunResponseOptions = Field(default_factory=RunResponseOptions)
    outputs: RunOutputsOptions = Field(default_factory=RunOutputsOptions)
    workspace_id: str = "local"


class ResultRequest(BaseModel):
    executor_result: Dict[str, Any] = Field(default_factory=dict)
    observed_output: Dict[str, Any] = Field(default_factory=dict)
    observed_state: Dict[str, Any] = Field(default_factory=dict)


class InputRequest(BaseModel): selection: str
class PrepareRequest(BaseModel):
    run_id: Optional[str] = None; capability: str; arguments: Dict[str, Any] = Field(default_factory=dict); execution_mode: str = "MANAGED"
class CapabilityRequest(BaseModel):
    id: str; description: str; name: Optional[str] = None; domain: str = "custom"; operation_class: str = "UNKNOWN"
    entities: List[str] = Field(default_factory=list); tags: List[str] = Field(default_factory=list)
    semantic_roles: List[str] = Field(default_factory=list); discovery_enabled: bool = True
    discovery_examples: List[str] = Field(default_factory=list); argument_schema: Dict[str, Any] = Field(default_factory=dict)
    output_schema: Dict[str, Any] = Field(default_factory=dict); side_effect: str = "READ_ONLY"; executor: Dict[str, Any] = Field(default_factory=dict)
    preconditions: List[Dict[str, Any]] = Field(default_factory=list); expected_effects: List[Dict[str, Any]] = Field(default_factory=list)
    verification: Dict[str, Any] = Field(default_factory=dict); authoritative_for: List[str] = Field(default_factory=list)
    idempotency: Dict[str, Any] = Field(default_factory=dict); reversibility: Dict[str, Any] = Field(default_factory=dict)
    risk: str = "LOW"; metadata: Dict[str, Any] = Field(default_factory=dict); workspace_id: str = "local"
class ExecutorRequest(BaseModel):
    id: str; type: str; configuration: Dict[str, Any] = Field(default_factory=dict); credential_ref: Optional[str] = None; workspace_id: str = "local"
class CapabilityGroupRequest(BaseModel):
    model_config = ConfigDict(json_schema_extra={"example":{"id":"logistics.shipping","name":"Shipping","description":"Shipment and carrier capabilities.","capability_ids":["carrier.get_tracking"]}})
    id: str; name: str; description: str = ""; capability_ids: List[str] = Field(default_factory=list)
    tags: List[str] = Field(default_factory=list); metadata: Dict[str, Any] = Field(default_factory=dict); workspace_id: str = "local"
class CapabilityDiscoveryRequest(BaseModel):
    model_config = ConfigDict(json_schema_extra={"example":{"query":"Where did shipment SH-381 get stuck?","groups":["logistics.shipping"],"allowed_operations":["READ"],"top_k":8,"strategy":"HYBRID"}})
    query: str = Field(min_length=1); groups: List[str] = Field(default_factory=list)
    allowed_operations: List[str] = Field(default_factory=lambda:["READ"]); denied_operations: List[str] = Field(default_factory=list)
    top_k: int = Field(8, ge=1, le=50); strategy: Literal["LEXICAL", "SEMANTIC", "HYBRID"] = "HYBRID"
    allow_high_impact: bool = False; workspace_id: str = "local"


def _request_id(value: Optional[str]) -> str: return value or "req_" + uuid4().hex
def _error(status: int, code: str, message: str, request_id: str, details: Optional[Dict[str, Any]] = None):
    raise HTTPException(status, detail={"error":{"code":code,"message":message,"details":details or {},"request_id":request_id}})
def _response(run): return run.public(DEVELOPER_PLATFORM.actions)


@router.post("/v1/runs", response_model=RunPublicResponse, tags=["Runs"], summary="Start a high-level verified ACRE run", responses={404:{"description":"Capability not found"},422:{"description":"Invalid request"}})
def create_run(request: RunRequest, idempotency_key: Optional[str] = Header(None, alias="Idempotency-Key"), x_request_id: Optional[str] = Header(None, alias="X-Request-Id")) -> Dict[str, Any]:
    request_id = _request_id(x_request_id)
    try:
        return _response(DEVELOPER_PLATFORM.create_run(request.goal, request.execution_mode.upper(), request.capabilities, request.context,
            request.semantic_policy.upper(), request.policy, request.workspace_id, idempotency_key, request_id,
            request.capability_mode, request.capability_groups, request.capability_policy, response_mode=request.response.mode,
            outputs=request.outputs.model_dump(mode="json", exclude_none=True)))
    except KeyError as exc: _error(404, "CAPABILITY_NOT_FOUND", f"Capability {exc.args[0]!r} was not found.", request_id)
    except ValueError as exc: _error(422, "INVALID_REQUEST", str(exc), request_id)


@router.get("/v1/runs/{run_id}", response_model=RunPublicResponse, tags=["Runs"], summary="Read current run state")
def get_run(run_id: str) -> Dict[str, Any]:
    try: return _response(DEVELOPER_PLATFORM.get(run_id))
    except KeyError: _error(404, "RUN_NOT_FOUND", "Run was not found.", _request_id(None))


@router.post("/v1/runs/{run_id}/resume", response_model=RunPublicResponse, tags=["Runs"], summary="Resume a persisted investigation from its existing evidence frontier",
    responses={200:{"description":"Resumed from persisted frontier","content":{"application/json":{"example":{"run_id":"run_123","status":"RUNNING","investigation":{"coverage":{"satisfied":2,"total":4}}}}}},404:{"description":"Persisted investigation not found"},409:{"description":"Run is not resumable"}})
def resume_run(run_id: str, request: Optional[RunRequest] = Body(None), idempotency_key: Optional[str] = Header(None, alias="Idempotency-Key")) -> Dict[str, Any]:
    try:
        return _response(DEVELOPER_PLATFORM.resume_investigation_run(run_id, request.goal if request else None,
            request.execution_mode.upper() if request else None, request.capabilities if request else None,
            request.context if request else None, request.semantic_policy.upper() if request else None,
            request.policy if request else None, request.workspace_id if request else "local", idempotency_key))
    except (KeyError, FileNotFoundError): _error(404, "RUN_NOT_FOUND", "Persisted investigation was not found.", _request_id(None))
    except ValueError as exc: _error(409, "RUN_NOT_RESUMABLE", str(exc), _request_id(None))


@router.post("/v1/runs/{run_id}/cancel", response_model=RunPublicResponse, tags=["Runs"], summary="Cancel a non-terminal run")
def cancel_run(run_id: str) -> Dict[str, Any]:
    try: return _response(DEVELOPER_PLATFORM.cancel(run_id))
    except KeyError: _error(404, "RUN_NOT_FOUND", "Run was not found.", _request_id(None))


@router.post("/v1/runs/{run_id}/input", response_model=RunPublicResponse, tags=["Runs"], summary="Provide requested user disambiguation")
def run_input(run_id: str, request: InputRequest) -> Dict[str, Any]:
    try: return _response(DEVELOPER_PLATFORM.input(run_id, request.selection))
    except KeyError: _error(404, "RUN_NOT_FOUND", "Run was not found.", _request_id(None))
    except ValueError as exc: _error(409, "SEMANTIC_AMBIGUITY", str(exc), _request_id(None))


@router.get("/v1/runs/{run_id}/trace", tags=["Trace"], summary="Read a concise structured audit trace without chain-of-thought")
def run_trace(run_id: str, view: str = Query("summary", pattern="^(summary|full)$")) -> Dict[str, Any]:
    try: return DEVELOPER_PLATFORM.trace(run_id, view)
    except KeyError: _error(404, "RUN_NOT_FOUND", "Run was not found.", _request_id(None))


@router.get("/v1/runs/{run_id}/state", tags=["Investigation"], summary="Read safe persistent investigation state",
    responses={200:{"description":"Developer-safe aggregate state","content":{"application/json":{"example":{"run_id":"run_123","status":"RUNNING","goal":"Compare four planets","investigation":{"coverage":{"satisfied":2,"total":4},"open_questions":[],"conflicts":[]}}}}}})
def run_investigation_state(run_id: str) -> Dict[str, Any]:
    try:
        result = DEVELOPER_PLATFORM.investigation_state(run_id); run = DEVELOPER_PLATFORM.runs.get(run_id)
        return {"run_id":run_id,"status":run.status if run else "PERSISTED",**result}
    except (KeyError, FileNotFoundError): _error(404, "UNKNOWN_INVESTIGATION", "Investigation state was not found.", _request_id(None))


@router.get("/v1/runs/{run_id}/evidence", tags=["Investigation"], summary="Read accumulated evidence with provenance",
    responses={200:{"description":"Observed evidence","content":{"application/json":{"example":{"run_id":"run_123","items":[{"evidence_id":"ev_123","subject":"Mercury","predicate":"sidereal_rotation_period","value":58.646,"unit":"days","status":"OBSERVED","provenance":{"source_type":"WEB_PAGE","url":"https://en.wikipedia.org/"}}]}}}}})
def run_investigation_evidence(run_id: str) -> Dict[str, Any]:
    try:
        result = DEVELOPER_PLATFORM.investigation_evidence(run_id)
        for item in result.get("items", []): item.setdefault("provenance", item.get("source", {}))
        return {"run_id":run_id,**result}
    except (KeyError, FileNotFoundError): _error(404, "UNKNOWN_INVESTIGATION", "Investigation evidence was not found.", _request_id(None))


@router.get("/v1/runs/{run_id}/frontier", tags=["Investigation"], summary="Read missing and satisfied evidence requirements",
    responses={200:{"description":"Current evidence frontier","content":{"application/json":{"example":{"run_id":"run_123","requirements":{"total":4,"satisfied":2},"missing_requirements":[{"subject":"Earth","predicate":"sidereal_rotation_period"}],"complete":False}}}}})
def run_investigation_frontier(run_id: str) -> Dict[str, Any]:
    try:
        result = DEVELOPER_PLATFORM.investigation_frontier(run_id); missing = result.get("missing", [])
        return {"run_id":run_id,"requirements":{"total":result.get("required",0),"satisfied":result.get("satisfied",0)},
            **result,"missing_requirements":[{"subject":x.split(".",1)[0],"predicate":x.split(".",1)[1] if "." in x else "unknown"} for x in missing]}
    except (KeyError, FileNotFoundError): _error(404, "UNKNOWN_INVESTIGATION", "Investigation frontier was not found.", _request_id(None))


@router.get("/v1/runs/{run_id}/events", tags=["Trace"], summary="Stream recorded and live-compatible run events as SSE")
def run_events(run_id: str):
    try: DEVELOPER_PLATFORM.get(run_id)
    except KeyError: _error(404, "RUN_NOT_FOUND", "Run was not found.", _request_id(None))
    def stream():
        delivered = 0; terminal = {"VERIFIED_SUCCESS","VERIFIED_PARTIAL","VERIFIED_FAILURE","BLOCKED","ABSTAINED","CANCELLED"}
        while True:
            run = DEVELOPER_PLATFORM.get(run_id); rows = [x.to_dict() for x in run.trace[delivered:]]
            for row in rows:
                name = row["type"].lower().replace("_", ".")
                yield f"id: {row['sequence']}\nevent: {name}\ndata: {json.dumps(row, separators=(',', ':'))}\n\n"
            delivered += len(rows)
            if run.status in terminal and delivered >= len(run.trace): break
            time.sleep(0.1)
    return StreamingResponse(stream(), media_type="text/event-stream", headers={"Cache-Control":"no-cache","X-Accel-Buffering":"no"})


@router.post("/v1/actions/prepare", tags=["Actions"], summary="Prepare an action without execution")
def prepare_action(request: PrepareRequest) -> Dict[str, Any]:
    try:
        run = DEVELOPER_PLATFORM.create_run("Prepare action", "BYO_EXECUTOR", [request.capability], {"capability_arguments":{request.capability:request.arguments}}, "NO_MODEL")
        run.execution_mode = request.execution_mode.upper(); action = DEVELOPER_PLATFORM.get_action(run.pending_action_id)
        return {"request_id":run.request_id,"run_id":run.run_id,**action.to_dict(),"status":"READY","executed":False}
    except KeyError as exc: _error(404, "CAPABILITY_NOT_FOUND", f"Capability {exc.args[0]!r} was not found.", _request_id(None))


@router.post("/v1/actions/{action_id}/execute", tags=["Actions"], summary="Execute a managed prepared action")
def execute_action(action_id: str, idempotency_key: Optional[str] = Header(None, alias="Idempotency-Key")) -> Dict[str, Any]:
    try:
        action = DEVELOPER_PLATFORM.get_action(action_id); run = DEVELOPER_PLATFORM.get(action.run_id)
        if run.execution_mode == "BYO_EXECUTOR": _error(409, "EXECUTION_MANAGED_BY_CLIENT", "BYO actions must be executed by the client.", run.request_id)
        DEVELOPER_PLATFORM._managed_execute(run, action)
        return {"request_id":run.request_id,"run_id":run.run_id,**action.to_dict(),"run_status":run.status}
    except KeyError: _error(404, "ACTION_NOT_FOUND", "Action was not found.", _request_id(None))


@router.post("/v1/actions/{action_id}/result", response_model=RunPublicResponse, tags=["Actions"], summary="Submit a BYO executor result without granting verified provenance")
def action_result(action_id: str, request: ResultRequest) -> Dict[str, Any]:
    try: return _response(DEVELOPER_PLATFORM.submit_result(action_id, request.model_dump(mode="json")))
    except KeyError: _error(404, "ACTION_NOT_FOUND", "Action was not found.", _request_id(None))
    except ValueError as exc: _error(409, "INVALID_REQUEST", str(exc), _request_id(None))


@router.post("/v1/actions/{action_id}/verify", tags=["Actions"], summary="Verify an action from independent observed state")
def verify_action(action_id: str, request: ResultRequest = Body(default_factory=ResultRequest)) -> Dict[str, Any]:
    try:
        action = DEVELOPER_PLATFORM.get_action(action_id); run = DEVELOPER_PLATFORM.get(action.run_id)
        if request.observed_state:
            DEVELOPER_PLATFORM.verified.world.seed(request.observed_state); verified = DEVELOPER_PLATFORM.verified.verify(action.verified_action_id); action.verification_status = verified.status
        return {"request_id":run.request_id,"run_id":run.run_id,**action.to_dict()}
    except KeyError: _error(404, "ACTION_NOT_FOUND", "Action was not found.", _request_id(None))


@router.post("/v1/actions/{action_id}/repair", tags=["Actions"], summary="Prepare a repair for failed effects only")
def repair_action(action_id: str) -> Dict[str, Any]:
    try:
        action = DEVELOPER_PLATFORM.get_action(action_id); result = DEVELOPER_PLATFORM.verified.repair(action.verified_action_id, prepare_only=True)
        return {"request_id":DEVELOPER_PLATFORM.get(action.run_id).request_id,"run_id":action.run_id,"action_id":action_id,**result}
    except KeyError: _error(404, "ACTION_NOT_FOUND", "Action was not found.", _request_id(None))


@router.post("/v1/actions/{action_id}/authorize", response_model=RunPublicResponse, tags=["Actions"], summary="Authorize a high-impact action separately from semantic confidence")
def authorize_action(action_id: str) -> Dict[str, Any]:
    try: return _response(DEVELOPER_PLATFORM.authorize(action_id))
    except KeyError: _error(404, "ACTION_NOT_FOUND", "Action was not found.", _request_id(None))
    except ValueError as exc: _error(409, "AUTHORIZATION_REQUIRED", str(exc), _request_id(None))


@router.get("/v1/actions/{action_id}", tags=["Actions"], summary="Read a platform action lifecycle")
@router.get("/v1/platform/actions/{action_id}", tags=["Internal"], summary="Read a platform action lifecycle", include_in_schema=False)
def get_platform_action(action_id: str) -> Dict[str, Any]:
    try:
        action = DEVELOPER_PLATFORM.get_action(action_id); return {"request_id":DEVELOPER_PLATFORM.get(action.run_id).request_id,**action.to_dict()}
    except KeyError: _error(404, "ACTION_NOT_FOUND", "Action was not found.", _request_id(None))


@router.post("/v1/actions/{action_id}/rollback", tags=["Internal"], summary="Rollback only when the capability registered reversibility", include_in_schema=False)
def rollback_action(action_id: str) -> Dict[str, Any]:
    try:
        action = DEVELOPER_PLATFORM.get_action(action_id); verified = DEVELOPER_PLATFORM.verified.rollback(action.verified_action_id)
        action.execution_status = verified.status
        return {"request_id":DEVELOPER_PLATFORM.get(action.run_id).request_id,"run_id":action.run_id,**action.to_dict()}
    except KeyError: _error(404, "ACTION_NOT_FOUND", "Action was not found.", _request_id(None))
    except ValueError as exc: _error(409, "INVALID_REQUEST", str(exc), _request_id(None))


@router.post("/v1/capabilities", tags=["Capabilities"], summary="Register a workspace capability")
def register_capability(request: CapabilityRequest) -> Dict[str, Any]:
    executor = request.executor or {}; verification = request.verification or {}
    item = PlatformCapability(request.id, request.description, request.domain, request.argument_schema, request.output_schema, request.side_effect,
        executor.get("executor_id"), executor.get("operation"), request.preconditions, request.expected_effects, verification.get("capability"),
        request.authoritative_for, request.idempotency, request.reversibility, request.risk, request.workspace_id, request.metadata,
        request.name, request.operation_class, request.entities, request.tags, request.semantic_roles, request.discovery_enabled, request.discovery_examples)
    try: CAPABILITIES.register(item)
    except ValueError as exc: _error(422, "INVALID_CAPABILITY_METADATA", str(exc), _request_id(None))
    return {"request_id":_request_id(None),"status":"REGISTERED","capability":item.to_dict()}


@router.get("/v1/capabilities", tags=["Capabilities"], summary="List platform capabilities")
@router.get("/v1/platform/capabilities", tags=["Internal"], summary="List platform capabilities", include_in_schema=False)
def list_platform_capabilities() -> Dict[str, Any]: return {"request_id":_request_id(None),"capabilities":CAPABILITIES.list()}


@router.get("/v1/capabilities/{capability_id}", tags=["Capabilities"], summary="Read a registered capability")
def get_capability(capability_id: str) -> Dict[str, Any]:
    item = CAPABILITIES.get(capability_id)
    if not item: _error(404, "CAPABILITY_NOT_FOUND", f"Capability {capability_id!r} was not found.", _request_id(None))
    return {"request_id":_request_id(None),"capability":item.to_dict()}


@router.put("/v1/capabilities/{capability_id}", tags=["Capabilities"], summary="Replace a registered capability")
def update_capability(capability_id: str, request: CapabilityRequest) -> Dict[str, Any]:
    if capability_id != request.id: _error(422, "INVALID_REQUEST", "Path and body capability IDs must match.", _request_id(None))
    return register_capability(request)


@router.delete("/v1/capabilities/{capability_id}", tags=["Capabilities"], summary="Delete a registered capability")
def delete_capability(capability_id: str) -> Dict[str, Any]:
    if not CAPABILITIES.delete(capability_id): _error(404, "CAPABILITY_NOT_FOUND", f"Capability {capability_id!r} was not found.", _request_id(None))
    return {"request_id":_request_id(None),"status":"DELETED","capability_id":capability_id}


@router.post("/v1/capabilities/discover", tags=["Capabilities"], summary="Retrieve a bounded safe capability candidate set without execution")
def discover_capabilities(request: CapabilityDiscoveryRequest) -> Dict[str, Any]:
    try:
        return {"request_id":_request_id(None), **CAPABILITY_DISCOVERY.discover(request.query, workspace_id=request.workspace_id,
            groups=request.groups, allowed_operations=request.allowed_operations, denied_operations=request.denied_operations,
            top_k=request.top_k, strategy=request.strategy, allow_high_impact=request.allow_high_impact)}
    except KeyError as exc: _error(404, "CAPABILITY_GROUP_NOT_FOUND", f"Capability group {exc.args[0]!r} was not found.", _request_id(None))
    except ValueError as exc: _error(422, "INVALID_REQUEST", str(exc), _request_id(None))


@router.get("/v1/capability-groups", tags=["Capability Groups"], summary="List workspace capability groups")
def list_capability_groups(workspace_id: str = "local") -> Dict[str, Any]:
    return {"request_id":_request_id(None),"capability_groups":CAPABILITY_GROUPS.list(workspace_id)}


@router.post("/v1/capability-groups", tags=["Capability Groups"], summary="Create a flat capability scope group")
def create_capability_group(request: CapabilityGroupRequest) -> Dict[str, Any]:
    group = CapabilityGroup(request.id, request.name, request.description, request.capability_ids, request.tags, request.metadata, request.workspace_id)
    try: CAPABILITY_GROUPS.register(group, CAPABILITIES)
    except ValueError as exc: _error(422, "INVALID_GROUP_MEMBERSHIP", str(exc), _request_id(None))
    return {"request_id":_request_id(None),"status":"REGISTERED","capability_group":group.to_dict()}


@router.get("/v1/capability-groups/{group_id}", tags=["Capability Groups"], summary="Read a capability scope group")
def get_capability_group(group_id: str, workspace_id: str = "local") -> Dict[str, Any]:
    group = CAPABILITY_GROUPS.get(group_id, workspace_id)
    if not group: _error(404, "CAPABILITY_GROUP_NOT_FOUND", f"Capability group {group_id!r} was not found.", _request_id(None))
    return {"request_id":_request_id(None),"capability_group":group.to_dict()}


@router.put("/v1/capability-groups/{group_id}", tags=["Capability Groups"], summary="Replace a capability scope group")
def update_capability_group(group_id: str, request: CapabilityGroupRequest) -> Dict[str, Any]:
    if group_id != request.id: _error(422, "INVALID_REQUEST", "Path and body group IDs must match.", _request_id(None))
    return create_capability_group(request)


@router.delete("/v1/capability-groups/{group_id}", tags=["Capability Groups"], summary="Delete a group without deleting its capabilities")
def delete_capability_group(group_id: str, workspace_id: str = "local") -> Dict[str, Any]:
    if not CAPABILITY_GROUPS.delete(group_id, workspace_id):
        _error(404, "CAPABILITY_GROUP_NOT_FOUND", f"Capability group {group_id!r} was not found.", _request_id(None))
    return {"request_id":_request_id(None),"status":"DELETED","capability_group_id":group_id}


@router.post("/v1/executors", tags=["Executors"], summary="Register an executor by secret reference")
def register_executor(request: ExecutorRequest) -> Dict[str, Any]:
    item = EXECUTORS.register(ExecutorResource(request.id, request.type.upper(), request.configuration, request.credential_ref, request.workspace_id))
    return {"request_id":_request_id(None),"status":"REGISTERED","executor":item.public()}


@router.get("/v1/executors", tags=["Executors"], summary="List executors without exposing credentials")
def list_executors() -> Dict[str, Any]: return {"request_id":_request_id(None),"executors":EXECUTORS.list()}


@router.get("/v1/executors/{executor_id}", tags=["Executors"], summary="Read an executor without exposing credentials")
def get_executor(executor_id: str) -> Dict[str, Any]:
    item = EXECUTORS.get(executor_id)
    if not item: _error(404, "EXECUTOR_NOT_FOUND", f"Executor {executor_id!r} was not found.", _request_id(None))
    return {"request_id":_request_id(None),"executor":item.public()}


@router.put("/v1/executors/{executor_id}", tags=["Executors"], summary="Replace an executor configuration")
def update_executor(executor_id: str, request: ExecutorRequest) -> Dict[str, Any]:
    if executor_id != request.id: _error(422, "INVALID_REQUEST", "Path and body executor IDs must match.", _request_id(None))
    return register_executor(request)


@router.delete("/v1/executors/{executor_id}", tags=["Executors"], summary="Delete an executor")
def delete_executor(executor_id: str) -> Dict[str, Any]:
    if not EXECUTORS.delete(executor_id): _error(404, "EXECUTOR_NOT_FOUND", f"Executor {executor_id!r} was not found.", _request_id(None))
    return {"request_id":_request_id(None),"status":"DELETED","executor_id":executor_id}


@router.get("/v1/models", tags=["Internal"], summary="List configured semantic model routes", include_in_schema=False)
def list_models() -> Dict[str, Any]:
    return {"request_id":_request_id(None),"models":[{"id":"gemma-native","provider":"LM_STUDIO","local":True,
        "capabilities":["semantic_binding","classification"],"empirical_profile":"LOCAL_ONLY_NOT_UNIVERSAL"}]}


@router.get("/v1/state", tags=["Internal"], summary="Read controlled local platform state", include_in_schema=False)
def read_state() -> Dict[str, Any]:
    return {"request_id":_request_id(None),"workspace_id":"local","state":EXECUTORS.world.state,"provenance":"ENVIRONMENT_OBSERVATION"}


@router.get("/developer-platform/playground", response_class=HTMLResponse, include_in_schema=False)
@router.get("/playground/acre", response_class=HTMLResponse, include_in_schema=False)
def playground() -> HTMLResponse: return HTMLResponse(DEVELOPER_PLATFORM_PLAYGROUND)

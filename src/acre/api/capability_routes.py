"""Developer-facing capability registration, preparation, execution and profiles."""

from __future__ import annotations
import json, re
from pathlib import Path
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Body, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from src.acre.capability_lab.contracts import Capability, DecompositionTask, ModelCapabilityProfile
from src.acre.capability_lab.executor import ControlledWorld
from src.acre.capability_lab.registry import CAPABILITY_REGISTRY
from src.acre.capability_lab.router import DynamicControlAllocator
from src.acre.public_api.contracts import Candidate, CandidateType, DecisionContext
from src.acre.public_api.engine import PUBLIC_DECISION_ENGINE
from src.acre.ui.capability_lab_dashboard import render_capability_lab

router=APIRouter(tags=["ACRE Capability Control"])
RESULT_ROOT=Path(__file__).resolve().parents[3]/"results"/"capability_decomposition_v01"
WORLD=ControlledWorld()


class CapabilityRequest(BaseModel):
    id: str; domain: str; description: str; operation_type: str="TOOL"
    arguments: Dict[str,Dict[str,Any]]=Field(default_factory=dict); output_schema: Dict[str,Any]=Field(default_factory=dict)
    authoritative_for: List[str]=Field(default_factory=list); side_effect: str="READ_ONLY"
    preconditions: List[str]=Field(default_factory=list); postconditions: List[str]=Field(default_factory=list)
    cost: float=0; latency_class: str="LOW"; metadata: Dict[str,Any]=Field(default_factory=dict)
    expected_effects: List[Dict[str,Any]]=Field(default_factory=list)
    verification: Dict[str,Any]=Field(default_factory=dict)
    idempotency: Dict[str,Any]=Field(default_factory=dict)
    reversibility: Dict[str,Any]=Field(default_factory=dict)


class BindRequest(BaseModel):
    goal: str; capability_id: str; known_state: Dict[str,Any]=Field(default_factory=dict)


class PrepareRequest(BaseModel):
    goal: str; capabilities: List[str]=Field(min_length=1); known_state: Dict[str,Any]=Field(default_factory=dict)
    model: str="google/gemma-4-12b"; risk: str="READ_ONLY"


class ExecuteRequest(BaseModel):
    capability_id: str; arguments: Dict[str,Any]; expected_effect: Dict[str,Any]=Field(default_factory=dict)
    authorized: bool=False


def _profile(model: str) -> Optional[ModelCapabilityProfile]:
    name="gemma_profile.json" if "gemma" in model.lower() else "qwen_profile.json"
    path=RESULT_ROOT/"calibration"/name
    if not path.exists(): return None
    return ModelCapabilityProfile(**json.loads(path.read_text(encoding="utf-8")))


def _deterministic_bind(goal: str,capability: Capability,known: Dict[str,Any]) -> Dict[str,Any]:
    values=dict(known); lower=goal.lower()
    for key,spec in capability.argument_schema.items():
        if key in values: continue
        if key.endswith("_id"):
            match=re.search(r"\b(?:[a-z]+-)?\d+\b",lower)
            if match: values[key]=int(match.group().split("-")[-1]) if spec.get("type")=="integer" else match.group()
        elif key=="query": values[key]=goal
        elif key=="expression":
            match=re.search(r"[0-9][0-9 .+*/%-]*",goal)
            if match: values[key]=match.group().strip()
    allowed={k:v for k,v in values.items() if k in capability.argument_schema}
    missing=[k for k,s in capability.argument_schema.items() if s.get("required") and k not in allowed]
    return {"arguments":allowed,"missing":missing,"needs_user":bool(missing)}


@router.get("/v1/capabilities",summary="List registered provider-neutral capabilities")
def list_capabilities(domain: Optional[str]=None) -> Dict[str,Any]:
    rows=[x.to_dict() for x in CAPABILITY_REGISTRY.list(domain)]; return {"count":len(rows),"capabilities":rows}


@router.post("/v1/capabilities/register",summary="Register a capability without model-specific prompts")
def register(request: CapabilityRequest) -> Dict[str,Any]:
    capability=Capability(request.id,request.domain,request.description,request.operation_type,request.arguments,request.output_schema,
        request.authoritative_for,request.side_effect,request.preconditions,request.postconditions,request.cost,request.latency_class,request.metadata,
        request.expected_effects,request.verification,request.idempotency,request.reversibility)
    CAPABILITY_REGISTRY.register(capability); return {"status":"REGISTERED","capability":capability.to_dict(),"registry_version":CAPABILITY_REGISTRY.version}


@router.post("/v1/capabilities/bind",summary="Bind arguments without executing")
def bind(request: BindRequest) -> Dict[str,Any]:
    capability=CAPABILITY_REGISTRY.get(request.capability_id)
    if not capability: raise HTTPException(404,"Unknown capability")
    return {"capability":capability.id,**_deterministic_bind(request.goal,capability,request.known_state),"executed":False}


@router.post("/v1/capabilities/prepare",summary="Select capability and empirical control mode")
def prepare(request: PrepareRequest) -> Dict[str,Any]:
    capabilities=[]
    for id_ in request.capabilities:
        item=CAPABILITY_REGISTRY.get(id_)
        if not item: raise HTTPException(422,f"Unknown capability: {id_}")
        capabilities.append(item)
    decision=PUBLIC_DECISION_ENGINE.decide(DecisionContext(goal=request.goal,options=[Candidate(id=x.id,type=CandidateType.TOOL,cost=x.cost,
        metadata={"authoritative":bool(x.authoritative_for),"decision_impact":1 if x.authoritative_for else .5}) for x in capabilities]))
    selected=CAPABILITY_REGISTRY.get(decision.selected or capabilities[0].id) or capabilities[0]; bound=_deterministic_bind(request.goal,selected,request.known_state)
    profile=_profile(request.model); control="CONTROL_DIRECT" if not bound["missing"] else "CONTROL_ARGUMENT_ONLY"
    reason="Capability and arguments are deterministic." if control=="CONTROL_DIRECT" else "Capability is selected; semantic argument binding remains."
    if profile:
        synthetic=DecompositionTask("api",selected.domain,request.goal,selected.id,bound["arguments"],"RUNTIME","RUNTIME",control,request.risk,
            False,False,not bound["missing"],None,"ORIGINAL",False,{"structured_capability":selected.id if not bound["missing"] else None,"structured_arguments":bound["arguments"]})
        allocation=DynamicControlAllocator(profile).choose(synthetic,not bound["missing"],len(capabilities),request.risk,selected.id)
        control,reason=allocation["control_mode"],allocation["reason"]
    return {"decision_id":decision.decision_id,"mode":"TOOL","capability":selected.id,"control_mode":control,"model":request.model if control!="CONTROL_DIRECT" else None,
        "model_required":control!="CONTROL_DIRECT","model_task":"BIND_ARGUMENTS" if control=="CONTROL_ARGUMENT_ONLY" else None,"required_arguments":list(selected.argument_schema),
        "bound_arguments":bound["arguments"],"missing":bound["missing"],"reason":reason}


@router.post("/v1/capabilities/execute",summary="Execute a validated controlled capability")
def execute(request: ExecuteRequest) -> Dict[str,Any]:
    capability=CAPABILITY_REGISTRY.get(request.capability_id)
    if not capability: raise HTTPException(404,"Unknown capability")
    if capability.side_effect_class=="HIGH_IMPACT" and not request.authorized: return {"status":"AUTHORIZATION_REQUIRED","executed":False}
    missing=[k for k,s in capability.argument_schema.items() if s.get("required") and k not in request.arguments]
    if missing: return {"status":"INVALID_ARGUMENTS","missing":missing,"executed":False}
    task=DecompositionTask("api_execution",capability.domain,"API controlled execution",capability.id,request.arguments,"RUNTIME","RUNTIME","CONTROL_DIRECT",capability.side_effect_class)
    result=WORLD.execute(task,capability,request.arguments); verification=WORLD.verify(result)
    return {"status":result["status"],"executed":True,"request":{"capability":capability.id,"arguments":request.arguments},"result":result,"verification":verification}


@router.get("/v1/models/{model_id:path}/capabilities",summary="Read empirical local model capability profile")
def model_profile(model_id: str) -> Dict[str,Any]:
    profile=_profile(model_id)
    if not profile: raise HTTPException(404,"No local empirical profile")
    return {"status":"EMPIRICAL_LOCAL_PROFILE","universal_claim":False,**profile.to_dict()}


@router.get("/v1/capability-lab/latest",summary="Read preserved decomposition results")
def latest() -> Dict[str,Any]:
    path=RESULT_ROOT/"summary"/"full_results.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"status":"NOT_RUN"}


@router.get("/capability-lab",response_class=HTMLResponse,include_in_schema=False)
@router.get("/capability-lab/{page}",response_class=HTMLResponse,include_in_schema=False)
def dashboard(page: str="overview") -> HTMLResponse:
    pages={"overview","models","domains","tool-selection","arguments","control-modes","escalation","results"}
    if page not in pages: raise HTTPException(404,"Unknown capability lab page")
    return HTMLResponse(render_capability_lab(page))

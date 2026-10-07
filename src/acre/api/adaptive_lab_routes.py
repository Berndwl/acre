"""Local-first API foundation for the ACRE Adaptive Intelligence Lab."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Body, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from src.acre.adaptive_lab.analytics import evaluate_drift
from src.acre.adaptive_lab.contracts import AdaptiveRecord
from src.acre.adaptive_lab.experiment import ROOT, run_integrated
from src.acre.adaptive_lab.v02 import run_v02
from src.acre.adaptive_lab.service import ADAPTIVE_LAB
from src.acre.public_api.contracts import Candidate, CandidateType, DecisionContext, EvidenceFact, PublicStatus
from src.acre.public_api.engine import PUBLIC_DECISION_ENGINE
from src.acre.ui.adaptive_lab_dashboard import render_adaptive_lab

router=APIRouter(tags=["ACRE Adaptive Intelligence Lab"])


class EmbeddingRequest(BaseModel): inputs: List[str] = Field(min_length=1)
class SearchRequest(BaseModel):
    query: str; top_k: int=Field(10,ge=1,le=100); collection: Optional[str]=None
    filters: Dict[str,Any]=Field(default_factory=dict); method: str="embedding"
class ClusterRequest(BaseModel):
    collection: Optional[str]=None; method: str="minibatch_kmeans"; feature_strategy: str="hybrid"
class RagDecideRequest(BaseModel):
    goal: str; query: str; collection: Optional[str]=None; top_k: int=Field(5,ge=1,le=50)
class RetrieveNextRequest(BaseModel):
    goal: str; known_evidence: List[Dict[str,Any]]=Field(default_factory=list)
    sources: List[Dict[str,Any]]=Field(min_length=1)


def _record(item: Dict[str,Any]) -> AdaptiveRecord:
    structured=dict(item.get("structured_features",{}))
    for key in ("amount","urgency","hour","weekday","daily_volume"):
        if key in item: structured[key]=item[key]
    return AdaptiveRecord(id=str(item.get("id") or f"record_{len(ADAPTIVE_LAB.records.list())+1}"),
        timestamp=str(item.get("timestamp") or "2026-01-01T00:00:00+00:00"),record_type=str(item.get("record_type") or item.get("type") or "OBSERVATION").upper(),
        source=str(item.get("source","api")),content=str(item.get("content",item)),structured_features=structured,
        embedding=item.get("embedding"),metadata=dict(item.get("metadata",{})),provenance=str(item.get("provenance","UNVERIFIED_SOURCE_RECORD")),
        namespace=str(item.get("namespace","custom")))


@router.get("/adaptive-lab",response_class=HTMLResponse,include_in_schema=False)
@router.get("/adaptive-lab/{page}",response_class=HTMLResponse,include_in_schema=False)
def dashboard(page: str="discovery") -> HTMLResponse:
    if page not in {"discovery","anomalies","preferences","active-learning","drift","retrieval","attention"}: raise HTTPException(404,"Unknown adaptive lab page")
    return HTMLResponse(render_adaptive_lab(page))


@router.post("/v1/embeddings",summary="Generate local embeddings")
def embeddings(request: EmbeddingRequest) -> Dict[str,Any]:
    """Generate provider-described local embeddings without a remote dependency."""
    return ADAPTIVE_LAB.embeddings(request.inputs)


@router.post("/v1/embeddings/upsert",summary="Store records and embeddings")
def embeddings_upsert(payload: Dict[str,Any]=Body(...)) -> Dict[str,Any]:
    """Upsert provenance-bearing records into a logical local namespace."""
    items=payload.get("records") or [payload]; return ADAPTIVE_LAB.upsert([_record(x) for x in items])


@router.post("/v1/embeddings/search",summary="Search local embeddings")
def embeddings_search(request: SearchRequest) -> Dict[str,Any]:
    """Return similar candidates; similarity is never presented as factual support."""
    return {"results":ADAPTIVE_LAB.vectors.search(request.query,request.top_k,request.collection,request.filters),"status":"SIMILARITY_CANDIDATES"}


@router.post("/v1/rag/search",summary="Retrieve ranked evidence candidates")
def rag_search(request: SearchRequest) -> Dict[str,Any]:
    """Run keyword, embedding, or hybrid retrieval without requiring ACRE."""
    return {"evidence":ADAPTIVE_LAB.retrieval.search(request.query,request.top_k,request.collection,request.filters,request.method),"status":"RETRIEVED_EVIDENCE"}


@router.post("/v1/rag/decide",summary="Run ACRE-aware retrieval")
def rag_decide(request: RagDecideRequest) -> Dict[str,Any]:
    """Retrieve for a goal, detect stale/conflicting evidence, and stop when sufficient."""
    return ADAPTIVE_LAB.retrieval.acre_decide(request.goal,request.query,request.collection,request.top_k)


@router.post("/v1/anomaly",summary="Detect unusual records without assuming importance")
def anomaly(payload: Dict[str,Any]=Body(...)) -> Dict[str,Any]:
    """Measure novelty, then ask ACRE separately whether the event deserves attention."""
    result=ADAPTIVE_LAB.anomaly(_record(payload.get("record",{})),payload.get("context"))
    result["attention_required"]=result["acre"]["attention_required"]
    result["acre_status"]="RELEVANT_CANDIDATE" if result["attention_required"] else "NOT_RELEVANT_TO_CURRENT_GOALS"
    return result


@router.post("/v1/retrieve-next",summary="Choose the next information source")
def retrieve_next(request: RetrieveNextRequest) -> Dict[str,Any]:
    """Choose a sufficient authoritative source and preserve early stopping."""
    facts=[]
    for index,item in enumerate(request.known_evidence):
        raw=str(item.get("status","OBSERVED")).upper(); status=PublicStatus.STALE if raw=="STALE" else PublicStatus.CONFLICT if raw=="CONFLICT" else PublicStatus.VERIFIED if raw=="VERIFIED" else PublicStatus.OBSERVED
        facts.append(EvidenceFact(key=str(item.get("key") or item.get("field") or f"evidence_{index}"),value=item.get("value"),status=status,source=item.get("source")))
    unresolved=[x.key for x in facts if x.status in {PublicStatus.STALE,PublicStatus.CONFLICT,PublicStatus.UNKNOWN}]
    candidates=[]
    for source in request.sources:
        resolves=source.get("authority_for") or source.get("resolves") or unresolved
        authority=float(source.get("authority",1 if "approved" in str(source.get("id","")) else .6))
        candidates.append(Candidate(id=str(source["id"]),type=CandidateType.RETRIEVE,cost=float(source.get("cost",0)),
            latency_ms=float(source.get("latency_ms",0)),metadata={"resolves":resolves,"authoritative":authority>=.8,
            "decision_impact":authority,"reliability":1-float(source.get("failure_probability",0))}))
    if not unresolved and any(x.status==PublicStatus.VERIFIED for x in facts): candidates.append(Candidate(id="stop",type=CandidateType.NO_ACTION))
    decision=PUBLIC_DECISION_ENGINE.decide(DecisionContext(goal=request.goal,state=facts,options=candidates,
        metadata={"goal_satisfied":not unresolved and bool(facts)}))
    if decision.mode.value=="NO_ACTION": return {"decision_id":decision.decision_id,"action":"STOP","source":None,"query":None,"reason":decision.reason}
    query=("latest approved "+request.goal.lower().replace("determine ","")) if unresolved else request.goal
    return {"decision_id":decision.decision_id,"action":"RETRIEVE","source":decision.selected,"query":query,"reason":decision.reason}


@router.post("/v1/clusters",summary="Discover unlabelled candidate structures")
def clusters(request: ClusterRequest) -> Dict[str,Any]:
    """Return unverified clusters and outliers without automatic semantic labels."""
    return ADAPTIVE_LAB.clusters(request.collection,request.method,request.feature_strategy)


@router.post("/v1/regimes",summary="Identify recurring candidate contexts")
def regimes(request: ClusterRequest) -> Dict[str,Any]:
    """Expose cluster-derived regime candidates with null semantic labels."""
    result=ADAPTIVE_LAB.clusters(request.collection,request.method,request.feature_strategy)
    clusters_=result["clusters"]; return {"active_regime":clusters_[0]["id"] if clusters_ else None,"previous_regime":None,
        "shift_detected":False,"semantic_label":None,"candidate_regimes":clusters_}


@router.post("/v1/drift",summary="Detect changing distributions")
def drift(payload: Dict[str,Any]=Body(default={})) -> Dict[str,Any]:
    """Apply incremental drift detection without imposing a global knowledge TTL."""
    values=payload.get("observations") or payload.get("values")
    if values:
        values=[float(x) for x in values]; split=max(1,len(values)//2); before=values[:split]; after=values[split:]
        strength=abs(sum(after)/max(1,len(after))-sum(before)/len(before)); detected=strength>float(payload.get("threshold",1.0))
        confirmations=int(payload.get("confirmation_count",len(after) if detected else 0)); temporary=bool(payload.get("temporary",False))
        status="NO_SHIFT"
        if detected: status="TEMPORARY_VARIATION" if temporary else "CONFIRMED_SHIFT" if confirmations>=3 else "CANDIDATE_SHIFT"
        return {"detected":detected,"status":status,"strength":strength,"confidence_class":"HIGH" if confirmations>=3 else "MEDIUM" if detected else "LOW",
            "action":"ADAPT" if status=="CONFIRMED_SHIFT" else "MONITOR" if detected else "NO_ACTION",
            "persistent_policy_change_allowed":status=="CONFIRMED_SHIFT"}
    rows=ADAPTIVE_LAB.records.list(payload.get("collection")); raw=evaluate_drift(rows) if rows else None
    return {"detected":bool(raw and raw["shift_detected"]),"status":"CANDIDATE_SHIFT" if raw and raw["shift_detected"] else "UNKNOWN",
        "confidence_class":"MEDIUM" if raw else "LOW","action":"MONITOR" if raw else "COLLECT_BASELINE",
        "persistent_policy_change_allowed":False,"diagnostics":raw}


@router.post("/v1/feedback",summary="Record generic learning feedback")
def feedback(payload: Dict[str,Any]=Body(...)) -> Dict[str,Any]:
    """Update learning signals without rewriting verified ACRE truth."""
    return ADAPTIVE_LAB.feedback_event(payload)


@router.post("/v1/discover",summary="Find candidate structure in an unlabeled collection")
def discover(payload: Dict[str,Any]=Body(...)) -> Dict[str,Any]:
    """Combine discovery and anomaly summaries as unverified research output."""
    result=ADAPTIVE_LAB.clusters(payload.get("collection"),payload.get("method","minibatch_kmeans"),payload.get("feature_strategy","hybrid"))
    return {**result,"epistemic_status":"DISCOVERED_UNVERIFIED","truth_promoted":False}


@router.post("/v1/adaptive-lab/run",summary="Run the integrated longitudinal experiment")
def run(payload: Dict[str,Any]=Body(default={})) -> Dict[str,Any]:
    """Execute and persist a seeded 30, 90, or 365-day local experiment."""
    if payload.get("version","v02")=="v02":
        seeds=payload.get("seeds",[0,1,2,3,4]); return run_v02([int(x) for x in seeds])
    days=int(payload.get("days",365));
    if days not in {30,90,365}: raise HTTPException(422,"days must be 30, 90, or 365")
    return run_integrated(int(payload.get("seed",7)),days)


@router.get("/v1/adaptive-lab/latest",summary="Read latest integrated metrics")
def latest() -> Dict[str,Any]:
    """Read preserved metrics from the most recent integrated run."""
    v02=ROOT.parent/"adaptive_intelligence_v02"/"integrated"/"full_results.json"
    path=v02 if v02.exists() else ROOT/"integrated"/"metrics.json"
    if not path.exists(): return {"status":"NOT_RUN"}
    import json
    return json.loads(path.read_text(encoding="utf-8"))

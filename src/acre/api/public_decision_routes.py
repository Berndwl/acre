"""Developer-facing ACRE API: goal + state + options -> next step."""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Union

from fastapi import APIRouter, Body, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from src.acre.public_api.contracts import (
    Candidate,
    CandidateType,
    DecisionContext,
    DecisionMode,
    DecisionResponse,
    ERROR_RESPONSES,
    EvidenceFact,
    PublicStatus,
)
from src.acre.public_api.engine import PUBLIC_DECISION_ENGINE, PublicAPIError

router = APIRouter(prefix="/v1", tags=["ACRE Public Decision API"])

StateInput = Union[List[EvidenceFact], Dict[str, Any]]
CandidateInput = Union[Candidate, str]


def _facts(value: StateInput) -> List[EvidenceFact]:
    if isinstance(value, list):
        return value
    result = []
    for key, item in value.items():
        if isinstance(item, dict) and ("value" in item or "status" in item):
            result.append(EvidenceFact(key=key, **item))
        else:
            result.append(EvidenceFact(key=key, value=item, status=PublicStatus.UNKNOWN if item is None else PublicStatus.OBSERVED))
    return result


def _candidates(items: List[CandidateInput], default_type: CandidateType) -> List[Candidate]:
    return [item if isinstance(item, Candidate) else Candidate(id=item, type=default_type) for item in items]


def _decide(context: DecisionContext) -> DecisionResponse:
    try:
        return PUBLIC_DECISION_ENGINE.decide(context)
    except PublicAPIError as exc:
        raise HTTPException(exc.status_code, detail={"code": exc.code, "message": exc.message}) from exc
    except Exception as exc:  # no internal trace leaks through the HTTP contract
        raise HTTPException(500, detail={"code": "INTERNAL_DECISION_ERROR", "message": "The decision could not be completed."}) from exc


class RouteRequest(BaseModel):
    model_config = ConfigDict(json_schema_extra={"example": {"goal": "Determine current delivery status", "state": [{"key": "delivery_status", "value": None, "status": "UNKNOWN"}], "routes": [{"id": "carrier_api", "type": "TOOL", "metadata": {"resolves": ["delivery_status"], "authoritative": True}}]}})
    goal: str
    state: StateInput = Field(default_factory=list)
    routes: List[CandidateInput]
    request_id: Optional[str] = None


class ShouldActRequest(BaseModel):
    model_config = ConfigDict(json_schema_extra={"example": {"goal": "Ensure bin is outside", "state": [{"key": "goal_satisfied", "value": True, "status": "VERIFIED"}]}})
    goal: str
    state: StateInput = Field(default_factory=list)
    options: List[CandidateInput] = Field(default_factory=list)


class ObserveRequest(BaseModel):
    model_config = ConfigDict(json_schema_extra={"example": {"goal": "Determine why the room is cold", "known": {"boiler_state": None}, "observations": [{"id": "read_boiler_state", "type": "OBSERVE", "metadata": {"resolves": ["boiler_state"]}}]}})
    goal: str
    known: StateInput = Field(default_factory=dict)
    observations: List[CandidateInput]


class VerifyRequest(BaseModel):
    model_config = ConfigDict(json_schema_extra={"example": {"claim": {"key": "package_delivered", "value": True}, "evidence": [{"source": "vision_model", "type": "MODEL_PROPOSAL", "value": "possible_package", "confidence": 0.61}], "checks": ["request_second_camera_frame"]}})
    claim: Dict[str, Any]
    evidence: List[Dict[str, Any]] = Field(default_factory=list)
    checks: List[CandidateInput] = Field(default_factory=list)


class AttentionRequest(BaseModel):
    model_config = ConfigDict(json_schema_extra={"example": {"goals": ["Leave for meeting on time"], "events": [{"id": "e1", "type": "calendar_update", "goal_impact": 0.9}]}})
    goals: List[str]
    events: List[Dict[str, Any]]
    context: Dict[str, Any] = Field(default_factory=dict)


class GenericWrapperRequest(BaseModel):
    goal: str = "Make the next justified decision"
    state: StateInput = Field(default_factory=list)
    candidates: List[CandidateInput] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class RouteResponse(BaseModel):
    decision_id: str
    route: Optional[str]
    mode: DecisionMode
    reason: str
    model_required: bool


class ShouldActResponse(BaseModel):
    decision_id: str
    act: bool
    decision: DecisionMode
    reason: str


class ObserveResponse(BaseModel):
    decision_id: str
    next: Optional[str]
    mode: DecisionMode
    reason: str
    missing_information: List[str]


class VerifyResponse(BaseModel):
    decision_id: str
    status: str
    safe_to_act: bool
    next: Optional[str]
    reason: str


class AttentionItem(BaseModel):
    event_id: str
    action: str
    priority: str


class AttentionResponse(BaseModel):
    attention: List[AttentionItem]
    ignored: List[str]


NEXT_EXAMPLE = {
    "goal": "Fulfill order 1842",
    "state": [
        {"key": "payment", "value": "paid", "status": "VERIFIED", "source": "payments_api"},
        {"key": "inventory", "value": None, "status": "UNKNOWN"},
    ],
    "options": [
        {"id": "ship_order", "type": "ACTION", "metadata": {"requires": ["payment", "inventory"]}},
        {"id": "check_inventory", "type": "OBSERVE", "metadata": {"resolves": ["inventory"], "authoritative": True}},
        {"id": "ask_model", "type": "MODEL"},
    ],
}


@router.post(
    "/next",
    response_model=DecisionResponse,
    responses=ERROR_RESPONSES,
    summary="Choose the next justified step",
    description="Selects the cheapest reliable sufficient next step from a goal, known state, and available options.",
    openapi_extra={"requestBody": {"content": {"application/json": {"example": NEXT_EXAMPLE}}}},
)
def next_step(request: DecisionContext) -> DecisionResponse:
    """Return the next justified decision without exposing internal reasoning traces."""
    return _decide(request)


@router.post("/sessions/{session_id}/next", response_model=DecisionResponse, responses=ERROR_RESPONSES,
             summary="Choose the next step using persistent verified state")
def session_next(session_id: str, request: DecisionContext) -> DecisionResponse:
    """Merge supplied facts with session state and choose the next justified step."""
    try:
        return PUBLIC_DECISION_ENGINE.decide_session(session_id, request)
    except PublicAPIError as exc:
        raise HTTPException(exc.status_code, detail={"code": exc.code, "message": exc.message}) from exc


@router.post("/route", response_model=RouteResponse, responses=ERROR_RESPONSES, summary="Choose the right intelligence or information source")
def route(request: RouteRequest) -> Dict[str, Any]:
    """Choose whether a tool, observation, retrieval source, model, or user should handle the goal."""
    result = _decide(DecisionContext(goal=request.goal, state=_facts(request.state),
        options=_candidates(request.routes, CandidateType.TOOL), request_id=request.request_id))
    return {"decision_id": result.decision_id, "route": result.selected, "mode": result.mode, "reason": result.reason,
            "model_required": result.model_required}


@router.post("/should-act", response_model=ShouldActResponse, responses=ERROR_RESPONSES, summary="Decide whether any action is needed")
def should_act(request: ShouldActRequest) -> Dict[str, Any]:
    """Return NO_ACTION when the goal is already satisfied or intervention adds no value."""
    options = _candidates(request.options, CandidateType.ACTION)
    options.append(Candidate(id="no_action", type=CandidateType.NO_ACTION))
    result = _decide(DecisionContext(goal=request.goal, state=_facts(request.state), options=options))
    return {"decision_id": result.decision_id, "act": result.mode != DecisionMode.NO_ACTION,
            "decision": result.mode, "reason": result.reason}


@router.post("/observe-next", response_model=ObserveResponse, responses=ERROR_RESPONSES, summary="Choose what is worth inspecting next")
def observe_next(request: ObserveRequest) -> Dict[str, Any]:
    """Choose the lowest-cost reliable observation that resolves relevant missing information."""
    result = _decide(DecisionContext(goal=request.goal, state=_facts(request.known),
        options=_candidates(request.observations, CandidateType.OBSERVE)))
    return {"decision_id": result.decision_id, "next": result.selected, "mode": result.mode, "reason": result.reason,
            "missing_information": result.missing_information}


@router.post("/verify", response_model=VerifyResponse, responses=ERROR_RESPONSES, summary="Check whether a claim is sufficiently supported to act on")
def verify(request: VerifyRequest) -> Dict[str, Any]:
    """Assess claim support while preventing model proposals from self-verifying."""
    key = str(request.claim.get("key", "claim"))
    wanted = request.claim.get("value")
    facts: List[EvidenceFact] = []
    verified_match = False
    for index, item in enumerate(request.evidence):
        provenance = str(item.get("type") or item.get("provenance") or item.get("source") or "UNSPECIFIED")
        status = PublicStatus(str(item.get("status", "PROPOSED")).upper())
        value = item.get("value")
        fact = EvidenceFact(key=f"{key}_evidence_{index}", value=value, status=status,
                            source=item.get("source"), provenance=provenance, metadata={"confidence": item.get("confidence")})
        facts.append(fact)
        if status == PublicStatus.VERIFIED and value == wanted and "MODEL" not in provenance.upper():
            verified_match = True
    facts.append(EvidenceFact(key=key, value=wanted if verified_match else None,
                              status=PublicStatus.VERIFIED if verified_match else PublicStatus.UNKNOWN))
    checks = _candidates(request.checks, CandidateType.OBSERVE) or [
        Candidate(id="request_additional_evidence", type=CandidateType.OBSERVE, metadata={"resolves": [key]})
    ]
    if verified_match:
        checks = [Candidate(id="claim_supported", type=CandidateType.NO_ACTION)]
    result = _decide(DecisionContext(goal=f"Verify {key}", state=facts, options=checks,
                                     metadata={"goal_satisfied": verified_match}))
    return {"decision_id": result.decision_id, "status": "VERIFIED" if verified_match else "UNVERIFIED",
            "safe_to_act": verified_match, "next": None if verified_match else result.selected, "reason": result.reason}


@router.post("/attention", response_model=AttentionResponse, responses=ERROR_RESPONSES, summary="Choose which world changes deserve attention")
def attention(request: AttentionRequest) -> Dict[str, Any]:
    """Filter events by goal impact and identify replan or verification work."""
    selected, ignored = [], []
    for event in request.events:
        event_id = str(event.get("id", "event"))
        event_meta = event.get("metadata", {})
        explicit_impact = event.get("goal_impact", event_meta.get("goal_impact"))
        # Adaptive signals are advisory: anomaly alone never creates attention.
        relevance = float(event.get("goal_relevance", event_meta.get("goal_relevance", 0)))
        urgency = float(event.get("urgency", event_meta.get("urgency", 0)))
        impact = float(explicit_impact if explicit_impact is not None else max(relevance, relevance * urgency))
        requires_verification = bool(event.get("requires_verification", event.get("metadata", {}).get("requires_verification", False)))
        options = [Candidate(id=f"ignore_{event_id}", type=CandidateType.NO_ACTION)]
        metadata: Dict[str, Any] = {}
        if impact > 0:
            action = "VERIFY" if requires_verification else "REPLAN"
            options.append(Candidate(id=action.lower(), type=CandidateType.OBSERVE if requires_verification else CandidateType.ACTION,
                                     metadata={"decision_impact": impact}))
        result = _decide(DecisionContext(goal="; ".join(request.goals), options=options, metadata=metadata))
        if result.mode == DecisionMode.NO_ACTION:
            ignored.append(event_id)
        else:
            selected.append({"event_id": event_id, "action": result.selected.upper(),
                             "priority": "HIGH" if impact >= 0.8 else "MEDIUM" if impact >= 0.4 else "LOW"})
    return {"attention": selected, "ignored": ignored}


def _generic(request: GenericWrapperRequest, default_type: CandidateType, **metadata: Any) -> DecisionResponse:
    candidates = _candidates(request.candidates, default_type)
    return _decide(DecisionContext(goal=request.goal, state=_facts(request.state), options=candidates,
                                   metadata={**request.metadata, **metadata}))


@router.post("/model", responses=ERROR_RESPONSES, summary="Choose the smallest sufficient model, if any")
def model(request: Dict[str, Any] = Body(..., examples=[{"goal": "Summarize verified data", "models": ["local-4b", "local-12b"], "state": {}}])) -> Dict[str, Any]:
    """Choose the smallest sufficient provider-independent model candidate, or no model."""
    models = request.get("models", [])
    candidates = [Candidate(id=m if isinstance(m, str) else m["id"], type=CandidateType.MODEL,
                            cost=float(i), metadata=(m.get("metadata", {}) if isinstance(m, dict) else {"tier": "SMALL_LOCAL" if i == 0 else "MEDIUM_LOCAL"}))
                  for i, m in enumerate(models)]
    if request.get("answer_available"):
        candidates.append(Candidate(id="answer_directly", type=CandidateType.ANSWER))
    result = _decide(DecisionContext(goal=request.get("goal", "Select a model"), state=_facts(request.get("state", {})),
        options=candidates, metadata={"semantic_ambiguity": request.get("semantic_ambiguity", False),
                                     "transformation_only": request.get("transformation_only", True),
                                     "answer_available": request.get("answer_available", False)}))
    return {"decision_id": result.decision_id, "model": result.selected if result.mode == DecisionMode.MODEL else None,
            "reason": result.reason}


@router.post("/tool", responses=ERROR_RESPONSES, summary="Choose the best tool source")
def tool(request: Dict[str, Any] = Body(..., examples=[{"goal": "Check invoice payment", "tools": ["payments_api", "email_search"]}])) -> Dict[str, Any]:
    """Choose the most reliable sufficient tool from the supplied candidates."""
    result = _generic(GenericWrapperRequest(goal=request.get("goal", "Choose a tool"), state=request.get("state", {}),
        candidates=request.get("tools", [])), CandidateType.TOOL)
    return {"decision_id": result.decision_id, "tool": result.selected, "reason": result.reason}


@router.post("/freshness", responses=ERROR_RESPONSES, summary="Check whether information still applies")
def freshness(request: Dict[str, Any] = Body(..., examples=[{"goal": "Ship five units", "fact": {"key": "inventory", "value": 5}, "events_since": [{"type": "STOCK_ADJUSTMENT"}]}])) -> Dict[str, Any]:
    """Determine whether intervening events make a fact stale and require refresh."""
    fact = request.get("fact", {})
    events = request.get("events_since", [])
    changing = bool(events) and not all(not e.get("affects_fact", True) for e in events)
    key = fact.get("key", "fact")
    status = PublicStatus.STALE if changing else PublicStatus.VERIFIED
    state = [EvidenceFact(key=key, value=fact.get("value"), status=status, source=fact.get("source"), observed_at=fact.get("observed_at"))]
    result = _decide(DecisionContext(goal=request.get("goal", f"Use current {key}"), state=state,
        options=[Candidate(id=f"refresh_{key}", type=CandidateType.OBSERVE, metadata={"resolves": [key]}),
                 Candidate(id="use_current", type=CandidateType.ANSWER)], metadata={"answer_available": not changing}))
    return {"decision_id": result.decision_id, "applicable": not changing, "status": status,
            "next": result.selected if changing else None, "reason": result.reason}


@router.post("/conflict", responses=ERROR_RESPONSES, summary="Choose a discriminating check for conflicting evidence")
def conflict(request: Dict[str, Any] = Body(..., examples=[{"goal": "Is the machine running?", "evidence": [{"source": "a", "value": True}, {"source": "b", "value": False}], "available_checks": ["read_power_draw"]}])) -> Dict[str, Any]:
    """Choose an independent check capable of discriminating conflicting evidence."""
    state = [EvidenceFact(key="conflicting_claim", status=PublicStatus.CONFLICT, value=None,
                          metadata={"evidence": request.get("evidence", [])})]
    checks = [Candidate(id=x if isinstance(x, str) else x["id"], type=CandidateType.OBSERVE,
                        cost=i, metadata={"resolves": ["conflicting_claim"], **(x.get("metadata", {}) if isinstance(x, dict) else {})})
              for i, x in enumerate(request.get("available_checks", []))]
    result = _decide(DecisionContext(goal=request.get("goal", "Resolve conflict"), state=state, options=checks))
    return {"decision_id": result.decision_id, "status": "CONFLICT", "next": result.selected, "reason": result.reason}


@router.post("/ask", responses=ERROR_RESPONSES, summary="Ask the user only when the system genuinely cannot know")
def ask(request: Dict[str, Any] = Body(..., examples=[{"goal": "Book dinner", "unknowns": ["party_size"], "available_sources": ["ask_user"]}])) -> Dict[str, Any]:
    """Use ASK_USER only when required information cannot come from another source."""
    unknowns = request.get("unknowns", [])
    state = [EvidenceFact(key=k, status=PublicStatus.UNKNOWN) for k in unknowns]
    sources = request.get("available_sources", [])
    candidates = []
    for source in sources:
        source_id = source if isinstance(source, str) else source["id"]
        is_user = source_id.lower() == "ask_user"
        resolves = unknowns if is_user else (source.get("resolves", []) if isinstance(source, dict) else [])
        candidates.append(Candidate(id=source_id, type=CandidateType.ASK_USER if is_user else CandidateType.TOOL,
                                    metadata={"resolves": resolves, "only_source": is_user}))
    result = _decide(DecisionContext(goal=request.get("goal", "Resolve required input"), state=state, options=candidates,
                                     metadata={"user_input_required": bool(request.get("user_input_required", True))}))
    return {"decision_id": result.decision_id, "ask_user": result.mode == DecisionMode.ASK_USER,
            "question_target": result.missing_information[0] if result.mode == DecisionMode.ASK_USER and result.missing_information else None,
            "reason": result.reason}


@router.post("/retry", responses=ERROR_RESPONSES, summary="Avoid blind retries when a precondition is unknown")
def retry(request: Dict[str, Any] = Body(..., examples=[{"action": "open_door", "expected_effect": "door_open", "actual_result": "unchanged", "known": {"lock_state": None}}])) -> Dict[str, Any]:
    """Suppress blind retry when observing an unknown precondition is more useful."""
    known = request.get("known", {})
    state = _facts(known)
    unknowns = [f.key for f in state if f.value is None or f.status in {PublicStatus.UNKNOWN, PublicStatus.STALE, PublicStatus.CONFLICT}]
    options = [Candidate(id="retry_action", type=CandidateType.ACTION)]
    if unknowns:
        options.append(Candidate(id=f"check_{unknowns[0]}", type=CandidateType.OBSERVE,
                                 metadata={"resolves": [unknowns[0]], "decision_impact": 1}))
    result = _decide(DecisionContext(goal=f"Recover failed {request.get('action', 'action')}", state=state, options=options))
    prevented = result.selected != "retry_action"
    if prevented:
        PUBLIC_DECISION_ENGINE._metrics["retries_prevented"] += 1
    return {"decision_id": result.decision_id, "retry": not prevented, "next": result.selected, "reason": result.reason}


@router.post("/trust", responses=ERROR_RESPONSES, summary="Assess contextual empirical trust")
def trust(request: Dict[str, Any] = Body(..., examples=[{"source": "front_camera_detector", "context": {"lighting": "dark"}, "history": {"matches": 11, "mismatches": 9}}])) -> Dict[str, Any]:
    """Give a contextual support category based on empirical matches and mismatches."""
    history = request.get("history", {})
    matches, mismatches = int(history.get("matches", 0)), int(history.get("mismatches", 0))
    reliability = matches / max(1, matches + mismatches)
    level = "HIGH" if reliability >= 0.8 else "MEDIUM" if reliability >= 0.6 else "LOW"
    result = _decide(DecisionContext(goal=f"Assess {request.get('source', 'source')}", options=[
        Candidate(id="use_source", type=CandidateType.ANSWER, metadata={"reliability": reliability}),
        Candidate(id="verify_source", type=CandidateType.OBSERVE, metadata={"decision_impact": 1 if reliability < .6 else 0}),
    ]))
    return {"decision_id": result.decision_id, "trust": level,
            "recommendation": "VERIFY" if reliability < .6 else "USE", "reason": result.reason}


@router.post("/escalate", responses=ERROR_RESPONSES, summary="Use a stronger model only when necessary")
def escalate(request: Dict[str, Any] = Body(..., examples=[{"goal": "Interpret conflicting clauses", "state": {"semantic_ambiguity": True}, "available_models": ["local-12b", "local-27b"]}])) -> Dict[str, Any]:
    """Escalate to the smallest stronger model only for work that requires it."""
    models = request.get("available_models", [])
    candidates = [Candidate(id=m, type=CandidateType.MODEL, cost=i, metadata={"semantic_work": True}) for i, m in enumerate(models)]
    result = _decide(DecisionContext(goal=request.get("goal", "Resolve model limitation"), options=candidates,
                                     metadata={"semantic_ambiguity": request.get("state", {}).get("semantic_ambiguity", False)}))
    return {"decision_id": result.decision_id, "escalate": result.mode == DecisionMode.MODEL,
            "target": result.selected if result.mode == DecisionMode.MODEL else None, "reason": result.reason}


@router.post("/check-before-act", responses=ERROR_RESPONSES, summary="Find conditions that must be verified before acting")
def check_before_act(request: Dict[str, Any] = Body(..., examples=[{"goal": "Issue a refund", "action": "refund_order", "state": {"payment_received": {"value": True, "status": "VERIFIED"}, "refund_already_issued": None}}])) -> Dict[str, Any]:
    """List and prioritize unverified preconditions before a consequential action."""
    state = _facts(request.get("state", {}))
    required = request.get("required", [f.key for f in state])
    missing = [f.key for f in state if f.key in required and (f.value is None or f.status != PublicStatus.VERIFIED)]
    options = [Candidate(id=request.get("action", "act"), type=CandidateType.ACTION, metadata={"requires": required})]
    options.extend(Candidate(id=f"check_{key}", type=CandidateType.OBSERVE, metadata={"resolves": [key]}) for key in missing)
    result = _decide(DecisionContext(goal=request.get("goal", "Act safely"), state=state, options=options))
    return {"decision_id": result.decision_id, "ready": not missing, "required_checks": missing,
            "next": result.selected if missing else request.get("action", "act"), "reason": result.reason}


@router.get("/decision-metrics", summary="Read aggregate product decision metrics")
def metrics() -> Dict[str, Any]:
    """Return aggregate product routing and decision-efficiency metrics."""
    return PUBLIC_DECISION_ENGINE.metrics()

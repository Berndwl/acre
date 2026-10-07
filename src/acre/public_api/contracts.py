"""Stable, lightweight contracts for the ACRE public decision surface."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class PublicStatus(str, Enum):
    UNKNOWN = "UNKNOWN"
    PROPOSED = "PROPOSED"
    OBSERVED = "OBSERVED"
    VERIFIED = "VERIFIED"
    CONFLICT = "CONFLICT"
    STALE = "STALE"


class DecisionMode(str, Enum):
    NO_ACTION = "NO_ACTION"
    ANSWER = "ANSWER"
    OBSERVE = "OBSERVE"
    TOOL = "TOOL"
    SKILL = "SKILL"
    MODEL = "MODEL"
    ASK_USER = "ASK_USER"
    RETRIEVE = "RETRIEVE"
    WAIT = "WAIT"
    WORLD_MODEL = "WORLD_MODEL"


class CandidateType(str, Enum):
    ACTION = "ACTION"
    ANSWER = "ANSWER"
    OBSERVE = "OBSERVE"
    TOOL = "TOOL"
    MODEL = "MODEL"
    SKILL = "SKILL"
    ASK_USER = "ASK_USER"
    RETRIEVE = "RETRIEVE"
    WAIT = "WAIT"
    NO_ACTION = "NO_ACTION"
    WORLD_MODEL = "WORLD_MODEL"


class EvidenceFact(BaseModel):
    model_config = ConfigDict(extra="forbid")
    key: str = Field(min_length=1)
    value: Any = None
    status: PublicStatus = PublicStatus.OBSERVED
    source: Optional[str] = None
    provenance: Optional[str] = None
    observed_at: Optional[datetime] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class Candidate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(min_length=1)
    type: CandidateType
    description: Optional[str] = None
    cost: Optional[float] = Field(default=None, ge=0)
    latency_ms: Optional[float] = Field(default=None, ge=0)
    energy: Optional[float] = Field(default=None, ge=0)
    risk: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class DecisionContext(BaseModel):
    model_config = ConfigDict(extra="forbid")
    goal: str = Field(min_length=1)
    state: List[EvidenceFact] = Field(default_factory=list)
    options: List[Candidate] = Field(default_factory=list)
    request_id: Optional[str] = None
    session_id: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)

    @field_validator("options")
    @classmethod
    def unique_candidate_ids(cls, value: List[Candidate]) -> List[Candidate]:
        ids = [item.id for item in value]
        if len(ids) != len(set(ids)):
            raise ValueError("candidate ids must be unique")
        return value


class DecisionResponse(BaseModel):
    decision_id: str
    request_id: Optional[str] = None
    session_id: Optional[str] = None
    next: Optional[str] = None
    selected: Optional[str] = None
    mode: DecisionMode
    reason: str
    missing_information: List[str] = Field(default_factory=list)
    evidence_used: List[str] = Field(default_factory=list)
    provenance_summary: Dict[str, int] = Field(default_factory=dict)
    model_required: bool = False
    support: str = "SUFFICIENT"


class DecisionResultRequest(BaseModel):
    model_config = ConfigDict(extra="allow")
    status: str = Field(default="REPORTED", min_length=1)
    observed_effect: Dict[str, Any] = Field(default_factory=dict)
    expected_effect: Dict[str, Any] = Field(default_factory=dict)
    metadata: Dict[str, Any] = Field(default_factory=dict)
    session_id: Optional[str] = None
    action: Optional[str] = None
    params: Dict[str, Any] = Field(default_factory=dict)


class ErrorDetail(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    error: ErrorDetail


ERROR_RESPONSES = {
    400: {"model": ErrorResponse, "description": "Invalid decision request"},
    404: {"model": ErrorResponse, "description": "Unknown session or decision"},
    422: {"model": ErrorResponse, "description": "Request validation failed"},
    500: {"model": ErrorResponse, "description": "Internal decision error"},
}

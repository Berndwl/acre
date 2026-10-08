from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional
from uuid import uuid4


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


class RequirementType(str, Enum):
    OBSERVATION_REQUIRED = "OBSERVATION_REQUIRED"
    STATE_REQUIRED = "STATE_REQUIRED"
    PRECONDITION_REQUIRED = "PRECONDITION_REQUIRED"
    RESOURCE_REQUIRED = "RESOURCE_REQUIRED"
    QUANTITY_REQUIRED = "QUANTITY_REQUIRED"
    POLICY_REQUIRED = "POLICY_REQUIRED"
    USER_DECISION_REQUIRED = "USER_DECISION_REQUIRED"
    ACTION_REQUIRED = "ACTION_REQUIRED"
    VERIFICATION_REQUIRED = "VERIFICATION_REQUIRED"
    KNOWLEDGE_REQUIRED = "KNOWLEDGE_REQUIRED"


class RequirementStatus(str, Enum):
    UNKNOWN = "UNKNOWN"
    OPEN = "OPEN"
    SATISFIED = "SATISFIED"
    PARTIALLY_SATISFIED = "PARTIALLY_SATISFIED"
    BLOCKED = "BLOCKED"
    CONFLICTED = "CONFLICTED"
    STALE = "STALE"
    FAILED = "FAILED"
    NOT_APPLICABLE = "NOT_APPLICABLE"


class ControlMode(str, Enum):
    DIRECT = "DIRECT"
    ARGUMENT_ONLY = "ARGUMENT_ONLY"
    SEMANTIC_ACTION = "SEMANTIC_ACTION"
    MODEL_SELECT = "MODEL_SELECT"
    FULL_MODEL = "FULL_MODEL"
    ASK_USER = "ASK_USER"
    ESCALATE = "ESCALATE"


@dataclass
class GoalRequirement:
    id: str
    type: str
    description: str
    target: Dict[str, Any] = field(default_factory=dict)
    status: str = RequirementStatus.OPEN.value
    depends_on: List[str] = field(default_factory=list)
    capability_id: Optional[str] = None
    capability_query: Optional[str] = None
    arguments: Dict[str, Any] = field(default_factory=dict)
    priority: float = 0.5
    optional: bool = False
    evidence_ids: List[str] = field(default_factory=list)
    failure_reason: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class PlanNode:
    id: str
    requirement_id: str
    depends_on: List[str] = field(default_factory=list)
    capability_id: Optional[str] = None
    status: str = "BLOCKED"
    attempts: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class Evidence:
    id: str
    run_id: str
    key: str
    value: Any
    status: str
    source: str
    provenance: str
    observed_at: str = field(default_factory=utcnow)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class Hypothesis:
    id: str
    statement: str
    status: str = "OPEN"
    supporting_evidence_ids: List[str] = field(default_factory=list)
    contradicting_evidence_ids: List[str] = field(default_factory=list)
    discriminators: List[Dict[str, Any]] = field(default_factory=list)
    confidence: Optional[float] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class V2Action:
    id: str
    run_id: str
    requirement_id: str
    capability_id: str
    arguments: Dict[str, Any]
    control_mode: str
    status: str = "PREPARED"
    result: Dict[str, Any] = field(default_factory=dict)
    verified: bool = False
    idempotency_key: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class TraceItem:
    sequence: int
    type: str
    data: Dict[str, Any]
    timestamp: str = field(default_factory=utcnow)
    provenance: str = "ACRE_DECISION"

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class WorldKnowledge:
    id: str
    workspace_id: str
    environment: str
    subject: str
    relation: str
    object: Any
    conditions: Dict[str, Any] = field(default_factory=dict)
    status: str = "OBSERVED"
    confidence: Optional[float] = None
    support_count: int = 1
    contradiction_count: int = 0
    sources: List[str] = field(default_factory=list)
    applicability: Dict[str, Any] = field(default_factory=dict)
    first_observed_at: str = field(default_factory=utcnow)
    last_confirmed_at: str = field(default_factory=utcnow)

    def to_dict(self) -> Dict[str, Any]: return asdict(self)


@dataclass
class Skill:
    id: str
    workspace_id: str
    name: str
    description: str
    goal_pattern: str
    prerequisites: List[Dict[str, Any]]
    steps: List[Dict[str, Any]]
    allowed_capabilities: List[str]
    verification_requirements: List[Dict[str, Any]] = field(default_factory=list)
    status: str = "DRAFT"
    version: int = 1
    success_count: int = 0
    failure_count: int = 0
    provenance: Dict[str, Any] = field(default_factory=dict)
    validation: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]: return asdict(self)


@dataclass
class AttentionEvent:
    id: str
    workspace_id: str
    source: str
    type: str
    entity: Optional[str]
    payload: Dict[str, Any]
    trust: str = "UNVERIFIED"
    timestamp: str = field(default_factory=utcnow)

    def to_dict(self) -> Dict[str, Any]: return asdict(self)


@dataclass
class V2Run:
    id: str
    workspace_id: str
    goal: str
    execution_mode: str
    capability_mode: str
    capabilities: List[str]
    capability_groups: List[str]
    capability_policy: Dict[str, Any]
    learning_policy: Dict[str, Any]
    attention_policy: Dict[str, Any]
    budgets: Dict[str, Any]
    context: Dict[str, Any]
    status: str = "CREATED"
    state: Dict[str, Any] = field(default_factory=dict)
    requirements: List[GoalRequirement] = field(default_factory=list)
    plan: List[PlanNode] = field(default_factory=list)
    evidence: List[Evidence] = field(default_factory=list)
    hypotheses: List[Hypothesis] = field(default_factory=list)
    actions: List[V2Action] = field(default_factory=list)
    trace: List[TraceItem] = field(default_factory=list)
    knowledge_refs: List[str] = field(default_factory=list)
    counters: Dict[str, Any] = field(default_factory=lambda: {
        "steps": 0, "actions": 0, "observations": 0, "model_calls": 0,
        "replans": 0, "no_progress_cycles": 0, "writes": 0, "experiments": 0,
    })
    progress: Dict[str, Any] = field(default_factory=dict)
    pending_action_id: Optional[str] = None
    question: Optional[Dict[str, Any]] = None
    created_at: str = field(default_factory=utcnow)
    updated_at: str = field(default_factory=utcnow)

    def public(self) -> Dict[str, Any]:
        return {
            "run_id": self.id, "workspace_id": self.workspace_id, "goal": self.goal,
            "status": self.status, "execution_mode": self.execution_mode,
            "capability_mode": self.capability_mode, "capabilities": self.capabilities,
            "result": self.progress.get("result", {}), "current_step": self.counters["steps"],
            "budgets": self.budgets, "progress": self.progress, "question": self.question,
            "pending_action": next((a.to_dict() for a in self.actions if a.id == self.pending_action_id), None),
            "created_at": self.created_at, "updated_at": self.updated_at,
            "links": {name: f"/v2/runs/{self.id}/{name}" for name in ("state", "trace", "events", "frontier", "evidence", "hypotheses", "plan")},
        }


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex}"

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from copy import deepcopy
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


RUN_STATES = ("CREATED", "RUNNING", "WAITING_FOR_EXECUTOR", "WAITING_FOR_USER", "WAITING_FOR_AUTHORIZATION",
              "WAITING_FOR_OBSERVATION", "REPAIRING", "VERIFIED_SUCCESS", "VERIFIED_PARTIAL", "VERIFIED_FAILURE",
              "BLOCKED", "ABSTAINED", "CANCELLED")


@dataclass
class PlatformCapability:
    id: str
    description: str
    domain: str = "custom"
    argument_schema: Dict[str, Any] = field(default_factory=dict)
    output_schema: Dict[str, Any] = field(default_factory=dict)
    side_effect: str = "READ_ONLY"
    executor_id: Optional[str] = None
    operation: Optional[str] = None
    preconditions: List[Dict[str, Any]] = field(default_factory=list)
    expected_effects: List[Dict[str, Any]] = field(default_factory=list)
    verification_capability: Optional[str] = None
    authoritative_for: List[str] = field(default_factory=list)
    idempotency: Dict[str, Any] = field(default_factory=dict)
    reversibility: Dict[str, Any] = field(default_factory=dict)
    risk: str = "LOW"
    workspace_id: str = "local"
    metadata: Dict[str, Any] = field(default_factory=dict)
    name: Optional[str] = None
    operation_class: str = "UNKNOWN"
    entities: List[str] = field(default_factory=list)
    tags: List[str] = field(default_factory=list)
    semantic_roles: List[str] = field(default_factory=list)
    discovery_enabled: bool = True
    discovery_examples: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]: return asdict(self)


@dataclass
class CapabilityGroup:
    id: str
    name: str
    description: str = ""
    capability_ids: List[str] = field(default_factory=list)
    tags: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    workspace_id: str = "local"

    def to_dict(self) -> Dict[str, Any]: return asdict(self)


@dataclass
class ExecutorResource:
    id: str
    type: str
    configuration: Dict[str, Any] = field(default_factory=dict)
    credential_ref: Optional[str] = None
    workspace_id: str = "local"

    def public(self) -> Dict[str, Any]:
        config = {k: v for k, v in self.configuration.items() if "secret" not in k.lower() and "token" not in k.lower() and "password" not in k.lower()}
        return {"id": self.id, "type": self.type, "configuration": config, "credential_configured": bool(self.credential_ref),
                "workspace_id": self.workspace_id}


@dataclass
class TraceEvent:
    event_id: str
    run_id: str
    sequence: int
    type: str
    timestamp: str
    data: Dict[str, Any]
    provenance: Dict[str, Any]

    def to_dict(self) -> Dict[str, Any]: return asdict(self)


@dataclass
class PlatformAction:
    action_id: str
    run_id: str
    capability: str
    arguments: Dict[str, Any]
    expected_effects: List[Dict[str, Any]]
    side_effect: str
    executor_id: Optional[str]
    operation: str
    verified_action_id: str
    purpose: str = "EXECUTE"
    execution_status: str = "READY"
    verification_status: str = "PENDING"
    repair_status: str = "NONE"
    idempotency_key: Optional[str] = None
    created_at: str = field(default_factory=now)
    result: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]: return asdict(self)


@dataclass
class RunRecord:
    run_id: str
    request_id: str
    workspace_id: str
    goal: str
    execution_mode: str
    capabilities: List[str]
    semantic_policy: str
    context: Dict[str, Any]
    policy: Dict[str, Any]
    capability_mode: str = "EXPLICIT"
    capability_groups: List[str] = field(default_factory=list)
    capability_policy: Dict[str, Any] = field(default_factory=dict)
    capability_discovery: Dict[str, Any] = field(default_factory=dict)
    original_request: Optional[str] = None
    response_mode: str = "RAW"
    output_options: Dict[str, Any] = field(default_factory=dict)
    answer: Optional[Dict[str, Any]] = None
    decision: Optional[Dict[str, Any]] = None
    evidence: List[Dict[str, Any]] = field(default_factory=list)
    evidence_revision: int = 0
    execution_fingerprints: Dict[str, int] = field(default_factory=dict)
    status: str = "CREATED"
    created_at: str = field(default_factory=now)
    updated_at: str = field(default_factory=now)
    result: Dict[str, Any] = field(default_factory=dict)
    pending_action_id: Optional[str] = None
    actions: List[str] = field(default_factory=list)
    trace: List[TraceEvent] = field(default_factory=list)
    plan: List[str] = field(default_factory=list)
    plan_index: int = 0
    mutation_action_id: Optional[str] = None
    awaiting_kind: Optional[str] = None
    usage: Dict[str, Any] = field(default_factory=lambda: {"model_calls": 0, "model_input_tokens": 0, "model_output_tokens": 0,
        "response_finalization_model_calls": 0, "observations": 0, "actions": 0, "verification_observations": 0, "repair_actions": 0})
    timing: Dict[str, float] = field(default_factory=lambda: {"total_ms": 0, "model_ms": 0, "response_finalization_ms": 0,
        "execution_ms": 0, "verification_ms": 0, "trace_overhead_ms": 0})
    question: Optional[Dict[str, Any]] = None
    investigation: Optional[Dict[str, Any]] = None
    parent_goal_id: Optional[str] = None
    goal_revision: Optional[int] = None
    origin: str = "STANDALONE"
    trigger_event_id: Optional[str] = None
    target_requirement_ids: List[str] = field(default_factory=list)

    def public(self, actions: Dict[str, PlatformAction]) -> Dict[str, Any]:
        pending = actions[self.pending_action_id].to_dict() if self.pending_action_id in actions else None
        return {"request_id": self.request_id, "run_id": self.run_id, "workspace_id": self.workspace_id, "status": self.status,
                "goal": self.goal, "original_request":self.original_request or self.goal,
                "execution_mode": self.execution_mode, "semantic_policy": self.semantic_policy, "capabilities":self.capabilities,
                "capability_mode":self.capability_mode,"capability_groups":self.capability_groups,
                "capability_policy":self.capability_policy,"capability_discovery":self.capability_discovery,
                "response":{"mode":self.response_mode},
                "outputs":{
                    "answer":deepcopy(self.answer) if self.answer is not None else None,
                    "decision":deepcopy(self.decision) if self.decision is not None else None,
                },
                # Kept as a compatibility alias for pre-outputs SDKs.
                "answer":deepcopy(self.answer) if self.answer is not None else None,
                "result": self.result, "pending_action": pending, "question": self.question,
                "investigation": self.investigation,
                "parent_goal_id": self.parent_goal_id, "goal_revision": self.goal_revision,
                "origin": self.origin, "trigger_event_id": self.trigger_event_id,
                "target_requirement_ids": self.target_requirement_ids,
                "usage": self.usage, "timing": self.timing, "actions": [actions[x].to_dict() for x in self.actions if x in actions],
                "created_at": self.created_at, "updated_at": self.updated_at,
                "links": {"self": f"/v1/runs/{self.run_id}", "trace": f"/v1/runs/{self.run_id}/trace", "events": f"/v1/runs/{self.run_id}/events"}}

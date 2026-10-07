"""Provider-independent contracts for observable action verification."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class ActionStatus(str, Enum):
    PROPOSED = "PROPOSED"
    PREPARING = "PREPARING"
    BLOCKED_PRECONDITION = "BLOCKED_PRECONDITION"
    BLOCKED_AUTHORIZATION = "BLOCKED_AUTHORIZATION"
    READY = "READY"
    EXECUTING = "EXECUTING"
    EXECUTED_UNVERIFIED = "EXECUTED_UNVERIFIED"
    EXECUTION_OUTCOME_UNKNOWN = "EXECUTION_OUTCOME_UNKNOWN"
    VERIFYING = "VERIFYING"
    VERIFY_PENDING = "VERIFY_PENDING"
    WAITING_FOR_EFFECT = "WAITING_FOR_EFFECT"
    VERIFIED_SUCCESS = "VERIFIED_SUCCESS"
    VERIFIED_PARTIAL = "VERIFIED_PARTIAL"
    VERIFIED_FAILURE = "VERIFIED_FAILURE"
    REPAIR_REQUIRED = "REPAIR_REQUIRED"
    REPAIRING = "REPAIRING"
    ROLLED_BACK = "ROLLED_BACK"
    ABSTAINED = "ABSTAINED"
    FAILED_REPAIR_BUDGET = "FAILED_REPAIR_BUDGET"


class VerificationStrength(str, Enum):
    NONE = "NONE"
    WEAK = "WEAK"
    DIRECT = "DIRECT"
    INDEPENDENT = "INDEPENDENT"
    MULTI_SOURCE = "MULTI_SOURCE"


@dataclass
class Effect:
    key: str
    expected: Any
    required: bool = True
    actual: Any = None
    verified: bool = False
    verified_by: Optional[str] = None
    observed_at: Optional[str] = None


@dataclass
class VerificationPlan:
    strategy: str = "READ_BACK"
    strength: str = VerificationStrength.DIRECT.value
    observations: List[str] = field(default_factory=list)
    timeout_ms: int = 1000
    settling_window_ms: int = 0


@dataclass
class VerifiedAction:
    action_id: str
    decision_id: Optional[str]
    goal_id: Optional[str]
    capability_id: str
    arguments: Dict[str, Any]
    side_effect_class: str
    preconditions: List[Dict[str, Any]]
    expected_effects: List[Effect]
    verification_plan: VerificationPlan
    idempotency_key: Optional[str]
    idempotency_supported: bool
    reversibility: Dict[str, Any]
    status: str = ActionStatus.PROPOSED.value
    execution_result: Dict[str, Any] = field(default_factory=dict)
    observed_effects: Dict[str, Any] = field(default_factory=dict)
    provenance: Dict[str, str] = field(default_factory=lambda: {"execution": "TOOL_RESULT", "observation": "ENVIRONMENT_OBSERVATION"})
    retry_count: int = 0
    repair_count: int = 0
    observation_count: int = 0
    repair_history: List[Dict[str, Any]] = field(default_factory=list)
    history: List[Dict[str, Any]] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: str = field(default_factory=utc_now)
    executed_at: Optional[str] = None
    verified_at: Optional[str] = None

    def transition(self, status: ActionStatus, reason: str = "") -> None:
        self.status = status.value
        self.history.append({"status": status.value, "at": utc_now(), "reason": reason})

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


FAILURE_CLASSES = [
    "PRECONDITION_UNKNOWN", "PRECONDITION_FALSE", "AUTHORIZATION_MISSING", "EXECUTOR_REJECTED",
    "EXECUTION_OUTCOME_UNKNOWN", "EXECUTOR_FALSE_SUCCESS", "POSTCONDITION_NOT_MET", "PARTIAL_SUCCESS",
    "DELAYED_EFFECT_MISREAD", "DUPLICATE_SIDE_EFFECT", "STALE_STATE", "CONCURRENT_MODIFICATION",
    "IDEMPOTENCY_FAILURE", "BLIND_RETRY", "REPAIR_FAILED", "REPAIR_LOOP", "ROLLBACK_FAILED",
    "UNNECESSARY_VERIFICATION", "PREMATURE_VERIFIED_SUCCESS",
]


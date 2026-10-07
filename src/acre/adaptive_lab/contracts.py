"""Shared records and truth-boundary contracts for ACRE-AIL."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional


class RecordType(str, Enum):
    DOCUMENT = "DOCUMENT"; EMAIL = "EMAIL"; MESSAGE = "MESSAGE"
    CALENDAR_EVENT = "CALENDAR_EVENT"; TASK = "TASK"; USER_ACTION = "USER_ACTION"
    SYSTEM_EVENT = "SYSTEM_EVENT"; AGENT_TRACE = "AGENT_TRACE"
    OBSERVATION = "OBSERVATION"; TOOL_RESULT = "TOOL_RESULT"; MODEL_RESULT = "MODEL_RESULT"


class FailureType(str, Enum):
    CLUSTER_MEANINGLESS = "CLUSTER_MEANINGLESS"; CLUSTER_UNSTABLE = "CLUSTER_UNSTABLE"
    FALSE_ANOMALY = "FALSE_ANOMALY"; MISSED_ANOMALY = "MISSED_ANOMALY"
    ANOMALY_NOT_RELEVANT = "ANOMALY_NOT_RELEVANT"; PREFERENCE_OVERFIT = "PREFERENCE_OVERFIT"
    BAD_NOTIFICATION_POLICY = "BAD_NOTIFICATION_POLICY"; DRIFT_MISSED = "DRIFT_MISSED"
    FALSE_DRIFT = "FALSE_DRIFT"; RETRIEVAL_IRRELEVANT = "RETRIEVAL_IRRELEVANT"
    RETRIEVAL_STALE = "RETRIEVAL_STALE"; RETRIEVAL_CONFLICT_UNHANDLED = "RETRIEVAL_CONFLICT_UNHANDLED"
    OVER_RETRIEVAL = "OVER_RETRIEVAL"; UNDER_RETRIEVAL = "UNDER_RETRIEVAL"
    UNNECESSARY_USER_QUESTION = "UNNECESSARY_USER_QUESTION"; UNNECESSARY_MODEL_CALL = "UNNECESSARY_MODEL_CALL"
    RETRIEVAL_UNNECESSARY = "RETRIEVAL_UNNECESSARY"; RETRIEVAL_MISSED_NEEDED_SOURCE = "RETRIEVAL_MISSED_NEEDED_SOURCE"
    ANOMALY_CAUSED_BAD_ACTION = "ANOMALY_CAUSED_BAD_ACTION"
    DRIFT_FALSE_ALARM = "DRIFT_FALSE_ALARM"; DRIFT_FALSE_POLICY_REWRITE = "DRIFT_FALSE_POLICY_REWRITE"
    TEMPORARY_VARIATION_PROMOTED = "TEMPORARY_VARIATION_PROMOTED"; CLUSTER_NOT_USEFUL = "CLUSTER_NOT_USEFUL"
    BANDIT_BAD_INTERVENTION = "BANDIT_BAD_INTERVENTION"; UNNECESSARY_INTERRUPTION = "UNNECESSARY_INTERRUPTION"
    MISSED_IMPORTANT_EVENT = "MISSED_IMPORTANT_EVENT"; PREMATURE_ANSWER = "PREMATURE_ANSWER"
    FAILED_ABSTENTION = "FAILED_ABSTENTION"


@dataclass
class AdaptiveRecord:
    id: str
    timestamp: str
    record_type: str
    source: str
    content: str
    structured_features: Dict[str, Any] = field(default_factory=dict)
    embedding: Optional[List[float]] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    provenance: str = "UNVERIFIED_SOURCE_RECORD"
    namespace: str = "custom"

    def to_dict(self) -> Dict[str, Any]: return asdict(self)


@dataclass
class DiscoveredPattern:
    id: str
    method: str
    pattern_type: str
    members: List[str]
    centroid_or_representation: List[float]
    distinguishing_features: Dict[str, Any]
    stability: float
    novelty: float
    first_seen: str
    last_seen: str
    provenance: str = "DISCOVERY_OUTPUT"
    semantic_label: Optional[str] = None
    epistemic_status: str = "DISCOVERED_UNVERIFIED"

    def to_dict(self) -> Dict[str, Any]: return asdict(self)


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()

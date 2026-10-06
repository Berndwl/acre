"""Small, provider-neutral contracts for Systems Lab experiments."""

from __future__ import annotations

import hashlib
import json
import time
from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Protocol


class Provenance(str, Enum):
    MODEL_PROPOSED = "MODEL_PROPOSED"
    MODEL_PREDICTED = "MODEL_PREDICTED"
    ACRE_BELIEVED = "ACRE_BELIEVED"
    ENVIRONMENT_OBSERVED = "ENVIRONMENT_OBSERVED"
    ENVIRONMENT_VERIFIED = "ENVIRONMENT_VERIFIED"


class ModelProfile(str, Enum):
    NONE = "NONE"
    SMALL_LOCAL = "SMALL_LOCAL"
    LARGE_LOCAL = "LARGE_LOCAL"
    REMOTE_FRONTIER = "REMOTE_FRONTIER"
    MOCK_DETERMINISTIC = "MOCK_DETERMINISTIC"


@dataclass
class ModelCall:
    model_id: str
    role: str
    profile: str
    latency_ms: float = 0.0
    cost_units: float = 0.0
    prompt_fingerprint: Optional[str] = None
    output_provenance: str = Provenance.MODEL_PROPOSED.value


@dataclass
class ExperimentEvent:
    episode_id: str
    step: int
    state_fingerprint: str
    goal: Any
    observations: List[Dict[str, Any]] = field(default_factory=list)
    beliefs: List[Dict[str, Any]] = field(default_factory=list)
    uncertainties: List[str] = field(default_factory=list)
    available_actions: List[Dict[str, Any]] = field(default_factory=list)
    model_calls: List[Dict[str, Any]] = field(default_factory=list)
    hypotheses: List[Dict[str, Any]] = field(default_factory=list)
    predictions: List[Dict[str, Any]] = field(default_factory=list)
    selected_action: Dict[str, Any] = field(default_factory=dict)
    actual_result: Dict[str, Any] = field(default_factory=dict)
    reward: Optional[float] = None
    goal_progress: Dict[str, Any] = field(default_factory=dict)
    provenance: str = Provenance.ENVIRONMENT_OBSERVED.value
    timestamp: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class FoundationModelProvider(Protocol):
    profile: ModelProfile
    model_id: str

    def propose(self, context: Dict[str, Any]) -> Dict[str, Any]: ...


class WorldModelProvider(Protocol):
    model_id: str

    def predict(self, state: Dict[str, Any], action: Dict[str, Any]) -> Dict[str, Any]: ...


class PolicyProvider(Protocol):
    model_id: str

    def select(self, state: Dict[str, Any], candidates: List[Dict[str, Any]]) -> Dict[str, Any]: ...


def fingerprint(value: Any) -> str:
    payload = json.dumps(value, sort_keys=True, default=str).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()[:16]

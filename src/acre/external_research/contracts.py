"""Frozen-core external research contracts and provenance vocabulary."""

from __future__ import annotations

import hashlib
import json
import time
from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Protocol


class ExternalSourceType(str, Enum):
    ENVIRONMENT_OBSERVATION = "ENVIRONMENT_OBSERVATION"
    TOOL_RESULT = "TOOL_RESULT"
    FOUNDATION_MODEL_PROPOSAL = "FOUNDATION_MODEL_PROPOSAL"
    FOUNDATION_MODEL_PREDICTION = "FOUNDATION_MODEL_PREDICTION"
    WORLD_MODEL_PREDICTION = "WORLD_MODEL_PREDICTION"
    LEARNED_POLICY_ACTION = "LEARNED_POLICY_ACTION"
    RETRIEVED_MEMORY = "RETRIEVED_MEMORY"
    EXTERNAL_DOCUMENT = "EXTERNAL_DOCUMENT"
    BENCHMARK_METADATA = "BENCHMARK_METADATA"
    VERIFIED_RESULT = "VERIFIED_RESULT"


class ControllerProfile(str, Enum):
    DIRECT_LLM = "DIRECT_LLM"
    LLM_WITH_RAW_HISTORY = "LLM_WITH_RAW_HISTORY"
    LLM_WITH_STANDARD_MEMORY = "LLM_WITH_STANDARD_MEMORY"
    ACRE = "ACRE"
    LLM_PLUS_ACRE = "LLM_PLUS_ACRE"
    WORLD_MODEL_ONLY = "WORLD_MODEL_ONLY"
    ACRE_PLUS_WORLD_MODEL = "ACRE_PLUS_WORLD_MODEL"
    RL_BASELINE = "RL_BASELINE"
    RL_PLUS_LLM_TEACHER = "RL_PLUS_LLM_TEACHER"
    RL_PLUS_ACRE_TEACHER = "RL_PLUS_ACRE_TEACHER"
    RL_PLUS_LLM_PLUS_ACRE = "RL_PLUS_LLM_PLUS_ACRE"
    STATIC_MODEL_ROUTER = "STATIC_MODEL_ROUTER"
    LLM_SELF_ROUTER = "LLM_SELF_ROUTER"
    ACRE_EPISTEMIC_ROUTER = "ACRE_EPISTEMIC_ROUTER"


@dataclass
class ModelConfig:
    provider: str
    model_id: str
    capabilities: List[str] = field(default_factory=list)
    cost: float = 0.0
    latency_ms: float = 0.0
    context_limit: int = 0
    reasoning_mode: str = "standard"
    vision_support: bool = False
    tool_support: bool = False
    prompt_hash: Optional[str] = None


@dataclass
class CanonicalEpisodeTrace:
    benchmark: str
    benchmark_version: str
    instance_id: str
    episode_id: str
    step: int
    goal: Dict[str, Any] = field(default_factory=dict)
    observation: Dict[str, Any] = field(default_factory=dict)
    acre: Dict[str, Any] = field(default_factory=dict)
    model_calls: List[Dict[str, Any]] = field(default_factory=list)
    world_model_predictions: List[Dict[str, Any]] = field(default_factory=list)
    available_actions: List[Dict[str, Any]] = field(default_factory=list)
    selected_action: Dict[str, Any] = field(default_factory=dict)
    expected_effect: Dict[str, Any] = field(default_factory=dict)
    actual_result: Dict[str, Any] = field(default_factory=dict)
    verified: bool = False
    score: Optional[float] = None
    source_types: List[str] = field(default_factory=list)
    timestamp: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class ExternalBenchmarkAdapter(Protocol):
    benchmark: str
    benchmark_version: str

    def prepare(self) -> Dict[str, Any]: ...
    def reset(self, instance_id: str, seed: int = 1) -> Dict[str, Any]: ...
    def observe(self) -> Dict[str, Any]: ...
    def available_actions(self) -> List[Dict[str, Any]]: ...
    def execute(self, action: Dict[str, Any]) -> Dict[str, Any]: ...
    def is_terminal(self) -> bool: ...
    def score(self) -> Dict[str, Any]: ...
    def get_ground_truth_for_evaluator_only(self) -> Dict[str, Any]: ...
    def get_metadata(self) -> Dict[str, Any]: ...
    def cleanup(self) -> None: ...


def state_fingerprint(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, default=str).encode()).hexdigest()[:16]

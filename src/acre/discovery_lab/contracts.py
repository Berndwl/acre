"""Provider-neutral contracts and truth boundaries for ACRE-DP."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Protocol


class DiscoveryProvenance(str, Enum):
    CLUSTER_DISCOVERED = "CLUSTER_DISCOVERED"
    VISION_MODEL_PROPOSAL = "VISION_MODEL_PROPOSAL"
    VISION_MODEL_OBSERVATION = "VISION_MODEL_OBSERVATION"
    WORLD_MODEL_PREDICTION = "WORLD_MODEL_PREDICTION"
    FOUNDATION_MODEL_PROPOSAL = "FOUNDATION_MODEL_PROPOSAL"
    ACRE_HYPOTHESIS = "ACRE_HYPOTHESIS"
    ENVIRONMENT_OBSERVATION = "ENVIRONMENT_OBSERVATION"
    VERIFIED_RESULT = "VERIFIED_RESULT"


class EpistemicState(str, Enum):
    UNKNOWN = "UNKNOWN"
    PROPOSED = "PROPOSED"
    PARTIALLY_SUPPORTED = "PARTIALLY_SUPPORTED"
    SUPPORTED = "SUPPORTED"
    REFUTED = "REFUTED"


class FailureType(str, Enum):
    CLUSTER_NOT_STABLE = "CLUSTER_NOT_STABLE"
    CLUSTER_NOT_DECISION_RELEVANT = "CLUSTER_NOT_DECISION_RELEVANT"
    FALSE_REGIME_PROMOTION = "FALSE_REGIME_PROMOTION"
    OUTLIER_MISCLASSIFIED = "OUTLIER_MISCLASSIFIED"
    VISION_FALSE_POSITIVE = "VISION_FALSE_POSITIVE"
    VISION_FALSE_NEGATIVE = "VISION_FALSE_NEGATIVE"
    VISION_OVERTRUST = "VISION_OVERTRUST"
    VISION_UNDERTRUST = "VISION_UNDERTRUST"
    ACTIVE_PERCEPTION_BAD_VIEW = "ACTIVE_PERCEPTION_BAD_VIEW"
    OPPONENT_REGIME_STALE = "OPPONENT_REGIME_STALE"
    WORLD_SHIFT_MISSED = "WORLD_SHIFT_MISSED"
    RL_TEACHER_BAD_CURRICULUM = "RL_TEACHER_BAD_CURRICULUM"
    WORLD_MODEL_OVERTRUST = "WORLD_MODEL_OVERTRUST"
    WORLD_MODEL_UNDERTRUST = "WORLD_MODEL_UNDERTRUST"
    REPRESENTATION_FAILURE = "REPRESENTATION_FAILURE"
    BENCHMARK_TOO_EASY = "BENCHMARK_TOO_EASY"
    LATENT_REGIME_FALSE_POSITIVE = "LATENT_REGIME_FALSE_POSITIVE"
    LATENT_REGIME_FALSE_NEGATIVE = "LATENT_REGIME_FALSE_NEGATIVE"
    DECISION_IRRELEVANT_CLUSTER = "DECISION_IRRELEVANT_CLUSTER"
    REGIME_BOUNDARY_FAILURE = "REGIME_BOUNDARY_FAILURE"
    REGIME_RECURRENCE_FAILURE = "REGIME_RECURRENCE_FAILURE"
    HIERARCHY_WRONG = "HIERARCHY_WRONG"
    REPRESENTATION_DRIFT = "REPRESENTATION_DRIFT"
    GREEDY_EQUIVALENCE = "GREEDY_EQUIVALENCE"
    INFORMATION_GAIN_MISESTIMATED = "INFORMATION_GAIN_MISESTIMATED"
    TEACHER_TARGET_INVALID = "TEACHER_TARGET_INVALID"
    TEACHER_CURRICULUM_INEFFECTIVE = "TEACHER_CURRICULUM_INEFFECTIVE"
    DISCOVERY_DOES_NOT_HELP_TEACHER = "DISCOVERY_DOES_NOT_HELP_TEACHER"
    WORLD_MODEL_NOT_USEFUL = "WORLD_MODEL_NOT_USEFUL"
    WORLD_MODEL_TOO_INACCURATE = "WORLD_MODEL_TOO_INACCURATE"
    TRUST_TOO_CONSERVATIVE = "TRUST_TOO_CONSERVATIVE"
    TRUST_TOO_AGGRESSIVE = "TRUST_TOO_AGGRESSIVE"
    IMAGINATION_NOT_USED = "IMAGINATION_NOT_USED"
    REAL_INTERACTION_NOT_REDUCED = "REAL_INTERACTION_NOT_REDUCED"
    PLANNER_CANNOT_EXPLOIT_MODEL = "PLANNER_CANNOT_EXPLOIT_MODEL"
    ENVIRONMENT_TOO_CHEAP = "ENVIRONMENT_TOO_CHEAP"
    TASK_DOES_NOT_REQUIRE_MODEL = "TASK_DOES_NOT_REQUIRE_MODEL"


@dataclass
class CandidateRegime:
    regime_id: str
    discovery_method: str
    member_count: int
    feature_summary: Dict[str, Any]
    representative_examples: List[str]
    provenance: str = DiscoveryProvenance.CLUSTER_DISCOVERED.value
    stability: float = 0.0
    semantic_label: Optional[str] = None
    epistemic_state: str = EpistemicState.UNKNOWN.value

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class LatentRegime:
    id: str
    discovery_method: str
    representation_version: str
    support_count: int
    centroid_or_signature: Dict[str, float]
    representative_events: List[str]
    provenance: str = DiscoveryProvenance.CLUSTER_DISCOVERED.value
    parent_regime_id: Optional[str] = None
    temporal_interval: Optional[List[int]] = None
    recurrence_history: List[List[int]] = field(default_factory=list)
    correlations: Dict[str, float] = field(default_factory=dict)
    semantic_hypotheses: List[str] = field(default_factory=list)
    causal_status: str = "UNVERIFIED"
    decision_utility: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class FirstCausalFailure:
    failure_type: str
    episode_id: str
    step: int
    first_preventable_decision: str
    final_symptom: str
    context: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class DiscoveryProvider(Protocol):
    method: str

    def discover(self, rows: List[List[float]], seed: int) -> List[int]: ...


class PerceptionProvider(Protocol):
    model_id: str

    def observe(self, image: Any, context: Dict[str, Any]) -> List[Dict[str, Any]]: ...


class TeacherProvider(Protocol):
    teacher_id: str

    def choose(self, history: List[Dict[str, Any]], choices: List[Dict[str, Any]]) -> Dict[str, Any]: ...


class LearnedWorldModelProvider(Protocol):
    model_id: str

    def fit(self, transitions: List[Dict[str, Any]]) -> None: ...
    def predict(self, state: List[float], action: int) -> List[float]: ...

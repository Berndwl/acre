"""Provider-neutral research contracts for ACRE-DRIG v0.3."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any, Dict, List, Mapping, Optional


class InformationActionType(str, Enum):
    OBSERVE_SENSOR = "OBSERVE_SENSOR"
    RUN_TEST = "RUN_TEST"
    QUERY_DATABASE = "QUERY_DATABASE"
    INSPECT_FILE = "INSPECT_FILE"
    USE_CAMERA = "USE_CAMERA"
    ASK_USER = "ASK_USER"
    CALL_SMALL_LLM = "CALL_SMALL_LLM"
    CALL_LARGE_LLM = "CALL_LARGE_LLM"
    CALL_WORLD_MODEL = "CALL_WORLD_MODEL"
    USE_KNOWN_SKILL = "USE_KNOWN_SKILL"
    ACT_NOW = "ACT_NOW"
    WAIT = "WAIT"
    NO_ACTION = "NO_ACTION"
    STOP_GATHERING = "STOP_GATHERING"


class EvidenceProvenance(str, Enum):
    LLM_PROPOSAL = "LLM_PROPOSAL"
    RETRIEVED_MEMORY = "RETRIEVED_MEMORY"
    SENSOR_OBSERVATION = "SENSOR_OBSERVATION"
    TOOL_RESULT = "TOOL_RESULT"
    PREDICTION = "PREDICTION"
    HISTORICAL_EVIDENCE = "HISTORICAL_EVIDENCE"
    VERIFIED_CURRENT_RESULT = "VERIFIED_CURRENT_RESULT"


class DRIGFailureType(str, Enum):
    IRRELEVANT_UNCERTAINTY_SELECTED = "IRRELEVANT_UNCERTAINTY_SELECTED"
    HIGH_INFO_LOW_DECISION_VALUE_SELECTED = "HIGH_INFO_LOW_DECISION_VALUE_SELECTED"
    CHEAP_DECISIVE_TEST_MISSED = "CHEAP_DECISIVE_TEST_MISSED"
    OVER_INVESTIGATION = "OVER_INVESTIGATION"
    PREMATURE_STOP = "PREMATURE_STOP"
    LLM_CALLED_UNNECESSARILY = "LLM_CALLED_UNNECESSARILY"
    LLM_NOT_CALLED_WHEN_NEEDED = "LLM_NOT_CALLED_WHEN_NEEDED"
    SEMANTIC_HYPOTHESIS_FAILURE = "SEMANTIC_HYPOTHESIS_FAILURE"
    DECISION_RELEVANCE_MISESTIMATED = "DECISION_RELEVANCE_MISESTIMATED"
    INFORMATION_ACTION_COST_MISESTIMATED = "INFORMATION_ACTION_COST_MISESTIMATED"
    RESOLUTION_POWER_MISESTIMATED = "RESOLUTION_POWER_MISESTIMATED"
    TEMPORALLY_STALE_OBSERVATION_USED = "TEMPORALLY_STALE_OBSERVATION_USED"
    PROVENANCE_CONFUSION = "PROVENANCE_CONFUSION"
    GREEDY_HEURISTIC_FAILURE = "GREEDY_HEURISTIC_FAILURE"
    ENTROPY_HEURISTIC_FAILURE = "ENTROPY_HEURISTIC_FAILURE"


@dataclass(frozen=True)
class InformationAction:
    action_id: str
    action_type: str
    source: str
    expected_observation_type: str
    estimated_cost: float
    latency: float
    reliability_metadata: Mapping[str, Any]
    prerequisites: tuple[str, ...] = ()
    resolves: tuple[str, ...] = ()
    unlocks: tuple[str, ...] = ()
    information_amount: float = 0.0
    local_score: float = 0.0
    provenance: str = EvidenceProvenance.TOOL_RESULT.value
    semantic_only: bool = False
    temporally_applicable: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class Unknown:
    proposition: str
    affected_decisions: Mapping[str, str]
    currently_available_information_actions: tuple[str, ...]
    provenance: str = EvidenceProvenance.PREDICTION.value

    @property
    def relevance_to_goal(self) -> float:
        """Derived from whether counterfactual outcomes change the best decision."""
        return float(len(set(self.affected_decisions.values())) > 1)

    def to_dict(self) -> Dict[str, Any]:
        result = asdict(self)
        result["relevance_to_goal"] = self.relevance_to_goal
        return result


@dataclass(frozen=True)
class ScoredInformationAction:
    action_id: str
    decision_impact: float
    resolution_power: float
    cost: float
    selected_score: float
    heuristic: str = "decision_impact * resolution_power / cost"

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class DRIGEpisode:
    episode_id: str
    domain: str
    goal: str
    hidden_truth: Dict[str, bool]
    unknowns: List[Unknown]
    actions: List[InformationAction]
    correct_decision: str
    initial_verified: Dict[str, bool] = field(default_factory=dict)
    semantic_ambiguity: bool = False
    multi_step: bool = False
    no_more_information_needed: bool = False
    instance_tags: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


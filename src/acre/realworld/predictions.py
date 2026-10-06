"""
ACRE-RW: Predictive World Model & Prediction Mismatch Handling.
Enables ACRE to make testable predictions BEFORE taking diagnostic actions,
evaluating actual outcomes against expected outcomes and updating predictive reliability.

Invariant:
    A hypothesis that repeatedly predicts future observations correctly gains
    planning utility; a hypothesis that merely explains past evidence without
    predictive validity is demoted.
"""

from __future__ import annotations
import uuid
import time
from enum import Enum
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, field

from src.acre.realworld.observations import SoftwareObservation


class PredictionStatus(str, Enum):
    PENDING = "PENDING"
    CONFIRMED = "CONFIRMED"
    MISMATCH = "MISMATCH"
    INCONCLUSIVE = "INCONCLUSIVE"


@dataclass
class Prediction:
    """
    Explicit conditional expectation of what should be observed if a hypothesis holds.
    """
    id: str = field(default_factory=lambda: f"pred_{uuid.uuid4().hex[:8]}")
    hypothesis_id: str = ""
    experiment_id: str = ""
    statement: str = ""
    predicted_outcome: Dict[str, Any] = field(default_factory=dict) # e.g. {"status": "PASS", "latency_ms": "< 100"}
    outcome_if_false: Dict[str, Any] = field(default_factory=dict)  # e.g. {"status": "FAIL"}
    status: PredictionStatus = PredictionStatus.PENDING
    created_at: float = field(default_factory=time.time)
    resolved_at: Optional[float] = None
    observation_id: Optional[str] = None
    prediction_error: float = 0.0
    notes: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "hypothesis_id": self.hypothesis_id,
            "experiment_id": self.experiment_id,
            "statement": self.statement,
            "predicted_outcome": self.predicted_outcome,
            "outcome_if_false": self.outcome_if_false,
            "status": self.status.value if hasattr(self.status, "value") else str(self.status),
            "created_at": self.created_at,
            "resolved_at": self.resolved_at,
            "observation_id": self.observation_id,
            "prediction_error": round(self.prediction_error, 3),
            "notes": self.notes,
        }


@dataclass
class PredictionMismatchRecord:
    """
    First-class event emitted when an observation contradicts a prediction.
    """
    id: str = field(default_factory=lambda: f"mismatch_{uuid.uuid4().hex[:8]}")
    prediction_id: str = ""
    hypothesis_id: str = ""
    experiment_id: str = ""
    expected_outcome: Dict[str, Any] = field(default_factory=dict)
    observed_outcome: Dict[str, Any] = field(default_factory=dict)
    timestamp: float = field(default_factory=time.time)
    explanation: str = ""
    affected_hypotheses: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "prediction_id": self.prediction_id,
            "hypothesis_id": self.hypothesis_id,
            "experiment_id": self.experiment_id,
            "expected_outcome": self.expected_outcome,
            "observed_outcome": self.observed_outcome,
            "timestamp": self.timestamp,
            "explanation": self.explanation,
            "affected_hypotheses": self.affected_hypotheses,
        }


class PredictiveReliabilityTracker:
    """
    Tracks prediction successes and failures across hypotheses, mechanics, skills, and providers.
    """

    def __init__(self):
        # Maps entity_key -> {"successes": int, "failures": int, "consecutive_failures": int}
        self.stats: Dict[str, Dict[str, int]] = {}

    def _ensure_entry(self, key: str):
        if key not in self.stats:
            self.stats[key] = {
                "successes": 0,
                "failures": 0,
                "consecutive_failures": 0,
            }

    def record_outcome(self, entity_type: str, entity_id: str, is_match: bool):
        key = f"{entity_type}:{entity_id}"
        self._ensure_entry(key)
        if is_match:
            self.stats[key]["successes"] += 1
            self.stats[key]["consecutive_failures"] = 0
        else:
            self.stats[key]["failures"] += 1
            self.stats[key]["consecutive_failures"] += 1

    def get_stats(self, entity_type: str, entity_id: str) -> Dict[str, int]:
        key = f"{entity_type}:{entity_id}"
        return self.stats.get(key, {"successes": 0, "failures": 0, "consecutive_failures": 0})

    def get_reliability_score(self, entity_type: str, entity_id: str) -> float:
        stats = self.get_stats(entity_type, entity_id)
        total = stats["successes"] + stats["failures"]
        if total == 0:
            return 0.50
        return stats["successes"] / total


class PredictiveWorldModel:
    """
    Manages active predictions, evaluates experiment observations against predicted outcomes,
    and signals prediction mismatches to trigger epistemic revision.
    """

    def __init__(self, tracker: Optional[PredictiveReliabilityTracker] = None):
        self.predictions: Dict[str, Prediction] = {}
        self.mismatches: List[PredictionMismatchRecord] = []
        self.tracker = tracker or PredictiveReliabilityTracker()

    def register_prediction(self, prediction: Prediction):
        self.predictions[prediction.id] = prediction

    def evaluate_observation(
        self,
        experiment_id: str,
        observation: SoftwareObservation,
    ) -> List[PredictionMismatchRecord]:
        """
        Matches incoming observation against all pending predictions for the experiment.
        """
        emitted_mismatches: List[PredictionMismatchRecord] = []
        now = time.time()

        for pred in self.predictions.values():
            if pred.experiment_id == experiment_id and pred.status == PredictionStatus.PENDING:
                is_match = self._check_match(pred.predicted_outcome, observation)
                pred.resolved_at = now
                pred.observation_id = observation.id

                if is_match:
                    pred.status = PredictionStatus.CONFIRMED
                    pred.prediction_error = 0.0
                    self.tracker.record_outcome("hypothesis", pred.hypothesis_id, True)
                else:
                    pred.status = PredictionStatus.MISMATCH
                    pred.prediction_error = 1.0
                    self.tracker.record_outcome("hypothesis", pred.hypothesis_id, False)

                    # Create mismatch record
                    mismatch = PredictionMismatchRecord(
                        prediction_id=pred.id,
                        hypothesis_id=pred.hypothesis_id,
                        experiment_id=experiment_id,
                        expected_outcome=pred.predicted_outcome,
                        observed_outcome={"value": observation.value, "subject": observation.subject},
                        explanation=f"Observation {observation.id} contradicted predicted outcome for hypothesis {pred.hypothesis_id}",
                        affected_hypotheses=[pred.hypothesis_id],
                    )
                    self.mismatches.append(mismatch)
                    emitted_mismatches.append(mismatch)

        return emitted_mismatches

    def _check_match(self, expected: Dict[str, Any], observation: SoftwareObservation) -> bool:
        """
        Determines whether observed data satisfies expected outcome criteria.
        """
        obs_val = observation.value
        # If expected specifies a status key
        if "status" in expected:
            exp_status = str(expected["status"]).strip().upper()
            if isinstance(obs_val, dict) and "status" in obs_val:
                return str(obs_val["status"]).strip().upper() == exp_status
            elif isinstance(obs_val, str):
                return exp_status in obs_val.strip().upper()
            elif isinstance(obs_val, bool):
                exp_bool = exp_status in ("PASS", "TRUE", "SUCCESS", "1")
                return obs_val == exp_bool

        # If expected specifies exact value match
        if "value" in expected:
            return expected["value"] == obs_val

        # Partial dict containment
        if isinstance(obs_val, dict):
            for k, v in expected.items():
                if k in obs_val and obs_val[k] != v:
                    return False
            return True

        return True

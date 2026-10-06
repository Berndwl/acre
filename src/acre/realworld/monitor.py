"""
ACRE-RW: Unknown-Unknown Detection & Hypothesis Space Monitoring.
Detects when the current active hypothesis set is inadequate to explain observations.

Core Principle:
    Saying 'MY CURRENT EXPLANATIONS ARE INADEQUATE' is a successful epistemic state.
    Silently ranking an invalid hypothesis set is a critical failure.
"""

from __future__ import annotations
import uuid
import time
from enum import Enum
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, field

from src.acre.core.statuses import EpistemicStatus
from src.acre.realworld.hypotheses import SoftwareHypothesis, HypothesisPool
from src.acre.realworld.predictions import PredictionMismatchRecord


class InadequacyTrigger(str, Enum):
    ALL_TOP_HYPOTHESES_INVALIDATED = "ALL_TOP_HYPOTHESES_INVALIDATED"
    REPEATED_PREDICTION_MISMATCH = "REPEATED_PREDICTION_MISMATCH"
    UNEXPLAINED_OBSERVATION = "UNEXPLAINED_OBSERVATION"
    PERSISTENT_CONFLICT = "PERSISTENT_CONFLICT"
    NEGLIGIBLE_INFORMATION_GAIN = "NEGLIGIBLE_INFORMATION_GAIN"
    COMPLETE_CANDIDATE_ELIMINATION = "COMPLETE_CANDIDATE_ELIMINATION"


@dataclass
class HypothesisSpaceInadequateEvent:
    """
    First-class event signalling that the hypothesis space is inadequate.
    """
    id: str = field(default_factory=lambda: f"inadeq_{uuid.uuid4().hex[:8]}")
    trigger: InadequacyTrigger = InadequacyTrigger.ALL_TOP_HYPOTHESES_INVALIDATED
    step: int = 0
    reason: str = ""
    timestamp: float = field(default_factory=time.time)
    recommended_broadening: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "trigger": self.trigger.value,
            "step": self.step,
            "reason": self.reason,
            "timestamp": self.timestamp,
            "recommended_broadening": self.recommended_broadening,
        }


class HypothesisSpaceMonitor:
    """
    Monitors epistemic health during investigation sessions.
    Fires HYPOTHESIS_SPACE_INADEQUATE when active hypotheses fail to account for reality.
    """

    def __init__(
        self,
        mismatch_threshold: int = 2,
        low_info_gain_threshold: float = 0.01,
        consecutive_low_gain_limit: int = 2,
    ):
        self.mismatch_threshold = mismatch_threshold
        self.low_info_gain_threshold = low_info_gain_threshold
        self.consecutive_low_gain_limit = consecutive_low_gain_limit

        self.consecutive_mismatches = 0
        self.consecutive_low_gains = 0
        self.inadequacy_events: List[HypothesisSpaceInadequateEvent] = []

    def check_status(
        self,
        hypothesis_pool: HypothesisPool,
        recent_mismatches: List[PredictionMismatchRecord],
        last_info_gain: float,
        step: int,
    ) -> Optional[HypothesisSpaceInadequateEvent]:
        """
        Evaluates criteria and returns an event if broadening is necessary.
        """
        all_hyp = hypothesis_pool.all()
        active_hyp = hypothesis_pool.active_hypotheses()

        # Trigger 1: All proposed hypotheses have been invalidated or contradicted
        if len(all_hyp) > 0 and len(active_hyp) == 0:
            return self._trigger(
                InadequacyTrigger.COMPLETE_CANDIDATE_ELIMINATION,
                "All candidate hypotheses have been contradicted or eliminated by evidence.",
                step,
                [
                    "expand_git_history_diff",
                    "broaden_ast_dependency_depth",
                    "request_novel_llm_mechanisms",
                ],
            )

        # Trigger 2: Repeated consecutive prediction mismatches
        if len(recent_mismatches) >= self.mismatch_threshold:
            return self._trigger(
                InadequacyTrigger.REPEATED_PREDICTION_MISMATCH,
                f"Observed {len(recent_mismatches)} consecutive prediction mismatches.",
                step,
                [
                    "expand_ast_dependency_depth",
                    "probe_external_service_dependencies",
                    "prompt_llm_with_failure_stack_and_mismatches",
                ],
            )

        # Trigger 3: Repeated negligible information gain from diagnostic experiments
        if last_info_gain < self.low_info_gain_threshold:
            self.consecutive_low_gains += 1
            if self.consecutive_low_gains >= self.consecutive_low_gain_limit:
                return self._trigger(
                    InadequacyTrigger.NEGLIGIBLE_INFORMATION_GAIN,
                    "Experiments are yielding negligible information gain; candidate space has stalled.",
                    step,
                    [
                        "broaden_runtime_probes",
                        "switch_to_runtime_tracing",
                        "request_alternative_hypotheses_from_llm",
                    ],
                )
        else:
            self.consecutive_low_gains = 0

        return None

    def _trigger(
        self,
        trigger: InadequacyTrigger,
        reason: str,
        step: int,
        broadening_actions: List[str],
    ) -> HypothesisSpaceInadequateEvent:
        evt = HypothesisSpaceInadequateEvent(
            trigger=trigger,
            step=step,
            reason=reason,
            recommended_broadening=broadening_actions,
        )
        self.inadequacy_events.append(evt)
        return evt

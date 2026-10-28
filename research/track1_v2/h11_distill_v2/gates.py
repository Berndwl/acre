"""Verification gates and error classification for distillation v2."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple


class GateMode(str, Enum):
    NO_GATE = "no_gate"
    TECHNICAL_ONLY = "technical_only"
    SEMANTIC_ONLY = "semantic_only"
    DUAL_GATE = "dual_gate"


@dataclass(frozen=True)
class CandidateAction:
    id: str
    description: str
    required_args: Sequence[str] = field(default_factory=list)


@dataclass(frozen=True)
class PrequentialEvent:
    event_id: str
    timestamp: float
    session_id: str
    tenant_id: str
    query: str
    context: str
    candidate_actions: Sequence[CandidateAction]
    ground_truth_id: str
    # Teacher outputs
    teacher_selected_id: str
    teacher_arguments: Dict[str, Any]
    teacher_confidence: float
    # Ground-truth failure characteristics
    is_technically_valid: bool
    is_semantically_correct: bool
    error_type: Optional[str] = None  # "clean", "plausible_hallucination", "sem_ok_tech_fail", "total_failure"


@dataclass(frozen=True)
class GateEvaluation:
    accepted: bool
    technical_passed: bool
    semantic_passed: bool
    rejection_reason: Optional[str] = None


class TechnicalGate:
    """Verifies syntactic, candidate-boundary and execution dry-run constraints."""

    @staticmethod
    def verify(event: PrequentialEvent) -> Tuple[bool, Optional[str]]:
        candidate_ids = {c.id for c in event.candidate_actions}
        if event.teacher_selected_id not in candidate_ids:
            return False, f"Unknown candidate ID: {event.teacher_selected_id}"

        target = next(c for c in event.candidate_actions if c.id == event.teacher_selected_id)
        for arg in target.required_args:
            if arg not in event.teacher_arguments or event.teacher_arguments[arg] is None:
                return False, f"Missing required argument: {arg}"

        if not event.is_technically_valid:
            return False, "Technical validation or dry-run execution failed"

        return True, None


class SemanticGate:
    """Verifies semantic task correctness against independent audit oracle."""

    @staticmethod
    def verify(event: PrequentialEvent, validator_noise_rate: float = 0.0, rng_seed: Optional[int] = None) -> Tuple[bool, Optional[str]]:
        is_correct = event.is_semantically_correct and (event.teacher_selected_id == event.ground_truth_id)

        # Inject validator noise if requested for stress testing
        if validator_noise_rate > 0.0 and rng_seed is not None:
            import random
            rng = random.Random(rng_seed + hash(event.event_id))
            if rng.random() < validator_noise_rate:
                # Invert decision to model human/oracle audit error
                is_correct = not is_correct

        if not is_correct:
            return False, "Semantic ground-truth audit mismatch"
        return True, None


class DualVerificationGate:
    """Combines Technical and Semantic gates with explicit audit tracking."""

    def __init__(self, mode: GateMode = GateMode.DUAL_GATE, validator_noise_rate: float = 0.0) -> None:
        self.mode = mode
        self.validator_noise_rate = validator_noise_rate
        self.accepted_event_ids: List[str] = []

    def evaluate(self, event: PrequentialEvent, seed: int = 42) -> GateEvaluation:
        tech_ok, tech_err = TechnicalGate.verify(event)
        sem_ok, sem_err = SemanticGate.verify(event, self.validator_noise_rate, seed)

        if self.mode == GateMode.NO_GATE:
            accepted = True
            reason = None
        elif self.mode == GateMode.TECHNICAL_ONLY:
            accepted = tech_ok
            reason = tech_err
        elif self.mode == GateMode.SEMANTIC_ONLY:
            accepted = sem_ok
            reason = sem_err
        elif self.mode == GateMode.DUAL_GATE:
            accepted = tech_ok and sem_ok
            reason = tech_err if not tech_ok else (sem_err if not sem_ok else None)
        else:
            raise ValueError(f"Unknown gate mode: {self.mode}")

        if accepted:
            self.accepted_event_ids.append(event.event_id)

        return GateEvaluation(
            accepted=accepted,
            technical_passed=tech_ok,
            semantic_passed=sem_ok,
            rejection_reason=reason,
        )

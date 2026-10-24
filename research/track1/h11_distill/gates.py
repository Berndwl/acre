"""Verification gates for distillation of escalated decisions."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Sequence, Set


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
class EscalationItem:
    id: str
    timestamp: float
    tenant_id: str
    query: str
    context: str
    candidate_actions: Sequence[CandidateAction]
    ground_truth_id: str
    # Teacher outputs
    teacher_selected_id: str
    teacher_arguments: Dict[str, Any]
    teacher_confidence: float
    # Flags describing synthetic teacher behavior
    is_technically_valid: bool
    is_semantically_correct: bool
    error_type: Optional[str] = None  # "schema_violation", "invalid_candidate", "hallucination", None


@dataclass(frozen=True)
class GateDecision:
    accepted: bool
    technical_passed: bool
    semantic_passed: bool
    rejection_reason: Optional[str] = None


class TechnicalGate:
    """Verifies syntactic and execution integrity of a teacher proposal.

    Checks:
    1. The proposed action ID exists in the candidate set.
    2. Required arguments are present and non-empty.
    3. Dry-run execution succeeds (no runtime/schema exceptions).
    """

    @staticmethod
    def verify(item: EscalationItem) -> tuple[bool, Optional[str]]:
        candidate_ids = {c.id for c in item.candidate_actions}
        if item.teacher_selected_id not in candidate_ids:
            return False, f"Unknown candidate ID: {item.teacher_selected_id}"

        target_candidate = next(c for c in item.candidate_actions if c.id == item.teacher_selected_id)
        for arg in target_candidate.required_args:
            if arg not in item.teacher_arguments or item.teacher_arguments[arg] is None:
                return False, f"Missing required argument: {arg}"

        if not item.is_technically_valid:
            return False, "Technical validation / dry-run failed"

        return True, None


class SemanticGate:
    """Verifies content correctness (e.g. human sign-off or dual-verifier audit).

    Catches plausible hallucinations: decisions that are technically well-formed
    and executable, but select the wrong action for the user's intent.
    """

    @staticmethod
    def verify(item: EscalationItem) -> tuple[bool, Optional[str]]:
        if not item.is_semantically_correct or item.teacher_selected_id != item.ground_truth_id:
            return False, "Semantic ground-truth mismatch (hallucination or misclassification)"
        return True, None


class DualVerificationGate:
    """Combines Technical and Semantic gates according to the configured policy."""

    def __init__(self, mode: GateMode = GateMode.DUAL_GATE) -> None:
        self.mode = mode

    def evaluate(self, item: EscalationItem) -> GateDecision:
        tech_ok, tech_err = TechnicalGate.verify(item)
        sem_ok, sem_err = SemanticGate.verify(item)

        if self.mode == GateMode.NO_GATE:
            return GateDecision(accepted=True, technical_passed=tech_ok, semantic_passed=sem_ok)

        if self.mode == GateMode.TECHNICAL_ONLY:
            return GateDecision(accepted=tech_ok, technical_passed=tech_ok, semantic_passed=sem_ok, rejection_reason=tech_err)

        if self.mode == GateMode.SEMANTIC_ONLY:
            return GateDecision(accepted=sem_ok, technical_passed=tech_ok, semantic_passed=sem_ok, rejection_reason=sem_err)

        if self.mode == GateMode.DUAL_GATE:
            accepted = tech_ok and sem_ok
            reason = tech_err if not tech_ok else (sem_err if not sem_ok else None)
            return GateDecision(accepted=accepted, technical_passed=tech_ok, semantic_passed=sem_ok, rejection_reason=reason)

        raise ValueError(f"Unknown gate mode {self.mode}")

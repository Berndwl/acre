"""
Shared Latent Logic Engine and Symbolic Oracle.

Defines the domain-agnostic constraint satisfaction and hypothesis elimination
engine used across all benchmark domains. Provides deterministic ground-truth
verification, multi-step trajectory tracking, and monotonic lattice state computation.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import List, Dict, Set, Optional, Tuple, Any
import copy


@dataclass(frozen=True)
class AbstractHypothesis:
    """A symbolic hypothesis candidate."""
    id: str
    name: str
    category: str
    attributes: Dict[str, Any] = field(default_factory=dict)

    def __hash__(self):
        return hash(self.id)


@dataclass
class AbstractEvidence:
    """A symbolic piece of evidence or observation."""
    id: str
    observation_type: str
    target_entity: str
    observed_value: Any
    expected_if: Dict[str, Any] = field(default_factory=dict)
    # Rules: maps hypothesis_id -> expected_value
    # If hypothesis_id expects value V, and observed_value != V, hypothesis is ruled out.
    incompatible_hypotheses: Set[str] = field(default_factory=set)
    compatible_hypotheses: Set[str] = field(default_factory=set)
    is_distractor: bool = False
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class StepState:
    """The formal lattice state at trajectory step t."""
    step_index: int
    added_evidence_id: Optional[str]
    cumulative_evidence_ids: List[str]
    viable_hypothesis_ids: List[str]
    eliminated_hypothesis_ids: List[str]
    is_contradiction: bool  # len(viable) == 0
    is_unique: bool  # len(viable) == 1
    is_uncertain: bool  # len(viable) > 1


@dataclass
class TrajectoryRecord:
    """Full multi-step problem record with trajectory supervision."""
    domain: str
    problem_id: str
    state_description: str
    all_candidates: List[AbstractHypothesis]
    all_evidence: List[AbstractEvidence]
    steps: List[StepState]
    metadata: Dict[str, Any] = field(default_factory=dict)

    @property
    def final_step(self) -> StepState:
        return self.steps[-1]

    @property
    def final_viable_ids(self) -> List[str]:
        return self.final_step.viable_hypothesis_ids

    @property
    def is_contradiction(self) -> bool:
        return self.final_step.is_contradiction


class SymbolicOracle:
    """
    Deterministically computes ground-truth viability sets at each step of deduction.
    Validates that hypothesis elimination respects monotonic lattice properties:
    V(t) <= V(t-1) for all t.
    """

    @staticmethod
    def compute_trajectory(
        candidates: List[AbstractHypothesis],
        evidence_sequence: List[AbstractEvidence],
    ) -> List[StepState]:
        """
        Given candidates and an ordered sequence of evidence items,
        returns the sequence of lattice states for t = 0..len(evidence_sequence).
        """
        all_ids = [c.id for c in candidates]
        candidate_id_set = set(all_ids)

        # Step 0: Initial state before evidence (or with base state)
        current_viable = set(all_ids)
        current_eliminated = set()

        steps: List[StepState] = []

        # Step 0: all candidates initially viable (Top of lattice)
        steps.append(
            StepState(
                step_index=0,
                added_evidence_id=None,
                cumulative_evidence_ids=[],
                viable_hypothesis_ids=sorted(list(current_viable)),
                eliminated_hypothesis_ids=[],
                is_contradiction=(len(current_viable) == 0),
                is_unique=(len(current_viable) == 1),
                is_uncertain=(len(current_viable) > 1),
            )
        )

        cumulative_ev_ids = []
        for t, ev in enumerate(evidence_sequence, start=1):
            cumulative_ev_ids.append(ev.id)

            if not ev.is_distractor:
                # Rule out any candidate in incompatible_hypotheses
                newly_eliminated = set()
                for c_id in current_viable:
                    if c_id in ev.incompatible_hypotheses:
                        newly_eliminated.add(c_id)
                    elif c_id in ev.expected_if:
                        expected = ev.expected_if[c_id]
                        if ev.observed_value != expected:
                            newly_eliminated.add(c_id)

                current_viable -= newly_eliminated
                current_eliminated |= newly_eliminated

            # Monotonicity check
            prev_viable = set(steps[-1].viable_hypothesis_ids)
            assert current_viable.issubset(prev_viable), (
                f"Lattice monotonicity violation at step {t}: "
                f"{current_viable} not subset of {prev_viable}"
            )

            steps.append(
                StepState(
                    step_index=t,
                    added_evidence_id=ev.id,
                    cumulative_evidence_ids=list(cumulative_ev_ids),
                    viable_hypothesis_ids=sorted(list(current_viable)),
                    eliminated_hypothesis_ids=sorted(list(current_eliminated)),
                    is_contradiction=(len(current_viable) == 0),
                    is_unique=(len(current_viable) == 1),
                    is_uncertain=(len(current_viable) > 1),
                )
            )

        return steps

    @staticmethod
    def verify_monotonicity(steps: List[StepState]) -> bool:
        """Verifies that viable sets strictly shrink or remain equal across steps."""
        for i in range(1, len(steps)):
            curr_viable = set(steps[i].viable_hypothesis_ids)
            prev_viable = set(steps[i - 1].viable_hypothesis_ids)
            if not curr_viable.issubset(prev_viable):
                return False
        return True

    @staticmethod
    def find_minimal_evidence(
        candidates: List[AbstractHypothesis],
        evidence_sequence: List[AbstractEvidence],
    ) -> List[str]:
        """
        Finds a minimal subset of evidence IDs that yields the same final viable set.
        """
        full_steps = SymbolicOracle.compute_trajectory(candidates, evidence_sequence)
        target_viable = set(full_steps[-1].viable_hypothesis_ids)

        essential_ids: List[str] = []
        # Greedy elimination from reverse
        active_ev = list(evidence_sequence)
        for i in range(len(evidence_sequence) - 1, -1, -1):
            candidate_subset = [e for e in active_ev if e.id != evidence_sequence[i].id]
            sub_steps = SymbolicOracle.compute_trajectory(candidates, candidate_subset)
            if set(sub_steps[-1].viable_hypothesis_ids) == target_viable:
                # Can drop this evidence
                active_ev = candidate_subset
            else:
                essential_ids.append(evidence_sequence[i].id)

        return [e.id for e in active_ev]

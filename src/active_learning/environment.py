"""
Active Information Gathering Diagnostic Environment.

Simulates an interactive diagnostic episode where an agent has partial evidence,
maintains multiple candidate hypotheses, and selectively requests diagnostic tests
from a pool of candidate observations to minimize uncertainty.
"""

from __future__ import annotations
import random
from dataclasses import dataclass
from typing import List, Dict, Any, Optional, Set, Tuple

from ..data.logic_engine import AbstractHypothesis, AbstractEvidence, SymbolicOracle


@dataclass
class DiagnosticTest:
    """An available diagnostic test/probe."""
    test_id: str
    target_entity: str
    description: str
    observation_type: str
    revealed_evidence: AbstractEvidence


class ActiveDiagnosticEpisode:
    """A single interactive diagnostic session."""

    def __init__(
        self,
        problem_id: str,
        domain: str,
        state_description: str,
        candidates: List[AbstractHypothesis],
        available_tests: List[DiagnosticTest],
        target_viable_ids: Set[str],
    ):
        self.problem_id = problem_id
        self.domain = domain
        self.state_description = state_description
        self.candidates = candidates
        self.available_tests = {t.test_id: t for t in available_tests}
        self.executed_test_ids: List[str] = []
        self.accumulated_evidence: List[AbstractEvidence] = []
        self.target_viable_ids = target_viable_ids

        # Initial state: all candidates viable
        self.current_viable_ids = {c.id for c in candidates}

    @property
    def is_resolved(self) -> bool:
        """Resolved if unique singleton or contradiction reached."""
        return len(self.current_viable_ids) <= 1

    def step(self, test_id: str) -> Tuple[AbstractEvidence, Set[str], bool]:
        """
        Executes a diagnostic test.
        Returns: (revealed_evidence, updated_viable_candidate_ids, is_done)
        """
        if test_id not in self.available_tests:
            raise ValueError(f"Test '{test_id}' not available.")
        if test_id in self.executed_test_ids:
            raise ValueError(f"Test '{test_id}' already executed.")

        test = self.available_tests[test_id]
        self.executed_test_ids.append(test_id)
        ev = test.revealed_evidence
        self.accumulated_evidence.append(ev)

        # Monotonically eliminate incompatible candidates
        newly_eliminated = set()
        for cid in self.current_viable_ids:
            if cid in ev.incompatible_hypotheses:
                newly_eliminated.add(cid)

        self.current_viable_ids -= newly_eliminated
        done = self.is_resolved or (len(self.executed_test_ids) >= len(self.available_tests))
        return ev, set(self.current_viable_ids), done

"""
Action Policies for Active Information Acquisition.

Compares:
1. RandomPolicy (Uninformed baseline)
2. ContrastiveGreedyPolicy (CLM heuristic: picks test matching highest-confidence candidate)
3. LatticeInfoGainPolicy (LDT heuristic: picks test that maximizes expected entropy reduction / information gain).
"""

from __future__ import annotations
import math
import random
import torch
import numpy as np
from typing import List, Dict, Any, Optional

from .environment import ActiveDiagnosticEpisode, DiagnosticTest
from ..models.lattice_reasoner import ContrastiveLatticeReasoner


def shannon_entropy(probs: np.ndarray, eps: float = 1e-9) -> float:
    """Computes Shannon entropy in bits for a probability distribution."""
    p = np.clip(probs, eps, 1.0)
    p = p / np.sum(p)
    return float(-np.sum(p * np.log2(p)))


class BaseActivePolicy:
    """Base interface for active test selection."""

    def select_test(
        self,
        episode: ActiveDiagnosticEpisode,
        unexecuted_tests: List[DiagnosticTest],
    ) -> str:
        raise NotImplementedError


class RandomPolicy(BaseActivePolicy):
    """Random test selection baseline."""

    def __init__(self, rng: Optional[random.Random] = None):
        self.rng = rng or random.Random(42)

    def select_test(
        self,
        episode: ActiveDiagnosticEpisode,
        unexecuted_tests: List[DiagnosticTest],
    ) -> str:
        chosen = self.rng.choice(unexecuted_tests)
        return chosen.test_id


class ContrastiveGreedyPolicy(BaseActivePolicy):
    """
    CLM-style heuristic:
    Selects the test whose target entity matches the most likely candidate hypothesis.
    """

    def select_test(
        self,
        episode: ActiveDiagnosticEpisode,
        unexecuted_tests: List[DiagnosticTest],
    ) -> str:
        viable_names = {c.name for c in episode.candidates if c.id in episode.current_viable_ids}
        # Score tests by whether target entity is currently considered viable
        best_test = unexecuted_tests[0]
        best_score = -1.0

        for t in unexecuted_tests:
            score = 1.0 if t.target_entity in viable_names else 0.0
            if score > best_score:
                best_score = score
                best_test = t

        return best_test.test_id


class LatticeInfoGainPolicy(BaseActivePolicy):
    """
    Information-Theoretic Lattice policy:
    Estimates expected information gain (entropy reduction) for each available test:
    E[Delta H] = H(current) - E[H(after test)]
    Selects the test that maximally resolves candidate uncertainty.
    """

    def select_test(
        self,
        episode: ActiveDiagnosticEpisode,
        unexecuted_tests: List[DiagnosticTest],
    ) -> str:
        current_viable_count = len(episode.current_viable_ids)
        if current_viable_count <= 1:
            return unexecuted_tests[0].test_id

        # Uniform distribution over currently viable candidates
        current_probs = np.ones(current_viable_count) / current_viable_count
        h_current = shannon_entropy(current_probs)

        best_test = unexecuted_tests[0]
        max_info_gain = -1.0

        for t in unexecuted_tests:
            eliminated = t.revealed_evidence.incompatible_hypotheses
            remaining_if_elim = episode.current_viable_ids - eliminated
            n_rem = len(remaining_if_elim)

            if n_rem == 0:
                h_after = 0.0
            else:
                probs_after = np.ones(n_rem) / n_rem
                h_after = shannon_entropy(probs_after)

            info_gain = h_current - h_after
            if info_gain > max_info_gain:
                max_info_gain = info_gain
                best_test = t

        return best_test.test_id

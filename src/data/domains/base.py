"""
Base domain interface for procedural problem generation.
"""

from __future__ import annotations
from abc import ABC, abstractmethod
import random
from typing import Dict, Any, List, Optional
from ..logic_engine import TrajectoryRecord, AbstractHypothesis, AbstractEvidence, SymbolicOracle


class BaseDomain(ABC):
    """Abstract base class for all benchmark domains."""

    def __init__(self, name: str):
        self.name = name

    @abstractmethod
    def generate_problem(
        self,
        rng: random.Random,
        problem_id: str,
        num_candidates: int = 6,
        reasoning_depth: int = 3,
        num_distractors: int = 1,
        allow_contradiction: bool = False,
        allow_uncertainty: bool = True,
        unseen_entities: bool = False,
        unseen_rule_combos: bool = False,
    ) -> TrajectoryRecord:
        """
        Generate a fully deterministic problem instance with underlying symbolic logic
        and corresponding textual verbalizations.
        """
        raise NotImplementedError

    @abstractmethod
    def candidate_to_text(self, candidate: AbstractHypothesis, rng: random.Random) -> str:
        """Verbalize a candidate hypothesis using randomized phrasing."""
        raise NotImplementedError

    @abstractmethod
    def evidence_to_text(self, evidence: AbstractEvidence, rng: random.Random) -> str:
        """Verbalize an evidence item using randomized phrasing."""
        raise NotImplementedError

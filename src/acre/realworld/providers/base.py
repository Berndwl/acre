"""
ACRE-RW: Hypothesis Provider Interface.
Defines the contract for the Hypothesis Provider Ensemble.

Invariant:
    All provider outputs enter ACRE strictly as HYPOTHESIZED candidates.
    No provider output can directly assert truth without empirical evidence.
"""

from __future__ import annotations
from abc import ABC, abstractmethod
from typing import Dict, List, Any, Optional

from src.acre.realworld.hypotheses import SoftwareHypothesis
from src.acre.realworld.observations import SoftwareObservation
from src.acre.realworld.repository.graph import RepositoryGraph


class RealWorldHypothesisProvider(ABC):
    """Abstract interface for providers in the Real-World Hypothesis Ensemble."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Name of the provider (e.g. LLM, STATIC, RUNTIME, GIT, PRIOR_INVESTIGATION)."""
        pass

    @abstractmethod
    def propose(
        self,
        issue_description: str,
        observations: List[SoftwareObservation],
        repo_graph: Optional[RepositoryGraph] = None,
        context: Optional[Dict[str, Any]] = None,
    ) -> List[SoftwareHypothesis]:
        """
        Generates candidate hypotheses to explain observations or localize faults.
        """
        pass

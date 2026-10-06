"""
ACRE Providers: Interface Definition.
Defines abstract provider contracts for LLM hypothesis generation and planning.
Strictly guarantees that all generated claims enter ACRE as HYPOTHESIZED.
"""

from __future__ import annotations
from abc import ABC, abstractmethod
from typing import Dict, List, Any, Optional

from src.acre.providers.accounting import LLMCallAccountant


class HypothesisProvider(ABC):
    """Generates candidate hypotheses to explain observations or explore mechanics."""

    @abstractmethod
    def propose_hypotheses(
        self,
        context: Dict[str, Any],
        accountant: Optional[LLMCallAccountant] = None,
        episode_id: str = "default",
        step: int = 0,
    ) -> List[Dict[str, Any]]:
        """
        Returns list of candidate hypothesis dicts:
        [{'subject': ..., 'target': ..., 'relation': ..., 'description': ..., 'priority': ...}]
        """
        pass


class PlannerProvider(ABC):
    """Suggests exploratory plans or sequences of actions for a given goal."""

    @abstractmethod
    def create_plan(
        self,
        context: Dict[str, Any],
        goal: str,
        accountant: Optional[LLMCallAccountant] = None,
        episode_id: str = "default",
        step: int = 0,
    ) -> Dict[str, Any]:
        """
        Returns plan dictionary:
        {'plan_name': ..., 'steps': [...], 'rationale': ...}
        """
        pass

"""
ACRE-RW: Baseline Implementations for Investigation and Experiment Selection.

Investigation Systems:
    Baseline A: Coding Agent Direct (No investigation; directly generates patch from issue)
    Baseline B: LLM Investigation (LLM investigates iteratively without structured state)
    Baseline C: LLM + Raw Memory (LLM with vector/transcript memory)
    Baseline D: LLM + Repository Graph (LLM with code graph context only)
    Baseline E: ACRE Myopic (1-step VOI without lookahead)
    Baseline F: ACRE-RW Full (Multi-step VOI, Ensemble, Predictive Model, Unknown-Unknown Monitor)
    Baseline G: Oracle (Uses ground truth for evaluation upper bound)

Experiment Selection Heuristics:
    - Random
    - LLM choice
    - Cheapest-first
    - Coverage-guided
    - Dependency-distance
    - Recent-change heuristic
    - Greedy information gain
    - Myopic VOI
    - Lookahead VOI
"""

from __future__ import annotations
import random
from typing import Dict, List, Any, Optional

from src.acre.realworld.experiments.models import DiagnosticExperiment, ExperimentActionType
from src.acre.realworld.hypotheses import SoftwareHypothesis, HypothesisPool


class ExperimentSelectionBaselines:
    """
    Comparison heuristics for diagnostic experiment selection.
    """

    @staticmethod
    def random_select(candidates: List[DiagnosticExperiment]) -> Optional[DiagnosticExperiment]:
        return random.choice(candidates) if candidates else None

    @staticmethod
    def cheapest_first(candidates: List[DiagnosticExperiment]) -> Optional[DiagnosticExperiment]:
        if not candidates:
            return None
        return min(candidates, key=lambda e: e.cost)

    @staticmethod
    def recent_change_heuristic(candidates: List[DiagnosticExperiment]) -> Optional[DiagnosticExperiment]:
        """Prioritizes experiments inspecting git revisions or diffs."""
        for e in candidates:
            if e.action_type in (ExperimentActionType.COMPARE_REVISIONS, ExperimentActionType.GIT_BISECT_STEP):
                return e
        return candidates[0] if candidates else None

    @staticmethod
    def coverage_guided(candidates: List[DiagnosticExperiment]) -> Optional[DiagnosticExperiment]:
        """Prioritizes test runs that cover the widest set of hypotheses."""
        if not candidates:
            return None
        return max(candidates, key=lambda e: len(e.hypotheses_distinguished))

    @staticmethod
    def greedy_information_gain(
        candidates: List[DiagnosticExperiment],
        active_hypotheses: List[SoftwareHypothesis],
    ) -> Optional[DiagnosticExperiment]:
        """Greedy binary partition without cost, risk, or reversibility penalties."""
        if not candidates:
            return None
        n = max(1, len(active_hypotheses))
        
        def greedy_score(e: DiagnosticExperiment) -> float:
            k = len([h for h in active_hypotheses if h.id in e.hypotheses_distinguished])
            return 1.0 - abs(0.5 - (k / n))

        return max(candidates, key=greedy_score)

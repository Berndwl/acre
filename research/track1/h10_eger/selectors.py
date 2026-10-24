"""Clarification question selectors for ACRE task disambiguation.

Includes:
- FixedOrderSelector (Baseline 1: Static schema/field order)
- MostUncertainSelector (Baseline 2: Marginal uncertainty / lowest top confidence)
- SymbolicCoverageSelector (Baseline 3: Generalized Binary Search / Minimax partition)
- EGERUniformSelector (Method 4: Expected Graph Entropy Reduction with uniform candidate prior)
- EGERCalibratedSelector (Method 5: EGER with calibrated candidate likelihoods)
- CostAwareEGERSelector (Method 6: Value of Information per cognitive cost unit)
- AblationNoDependenciesSelector (Ablation A1: Ignores schema-attribute graph links)
- AblationNoConstraintsSelector (Ablation A2: Without symbolic constraints)
"""

from __future__ import annotations

import math
from abc import ABC, abstractmethod
from typing import Dict, List, Optional, Set, Tuple

from .contracts import (
    CandidateConfiguration,
    ClarificationTask,
    FieldDefinition,
    QuestionAction,
)
from .graph_engine import ConstraintGraph


def shannon_entropy(probs: List[float]) -> float:
    """Shannon entropy in bits."""
    h = 0.0
    for p in probs:
        if p > 1e-12:
            h -= p * math.log2(p)
    return h


class BaseQuestionSelector(ABC):
    def __init__(self, name: str):
        self.name = name

    @abstractmethod
    def select_question(
        self, graph: ConstraintGraph, candidate_fields: List[str]
    ) -> Optional[QuestionAction]:
        pass

    def _make_question_action(
        self, graph: ConstraintGraph, field_id: str
    ) -> QuestionAction:
        field_def = graph.task.fields[field_id]
        rem = graph.get_remaining_candidates()
        # Active options in remaining candidates
        options = sorted({
            c.field_values.get(field_id)
            for c in rem
            if c.field_values.get(field_id) is not None
        })
        return QuestionAction(
            field_id=field_id,
            question_text=f"Wat is de waarde van '{field_def.label}'?",
            valid_options=options,
            cost=field_def.cost,
        )


class FixedOrderSelector(BaseQuestionSelector):
    """Baseline 1: Selects the first unresolved field in a static predefined list."""

    def __init__(self, static_order: Optional[List[str]] = None):
        super().__init__("FixedOrder")
        self.static_order = static_order

    def select_question(
        self, graph: ConstraintGraph, candidate_fields: List[str]
    ) -> Optional[QuestionAction]:
        if not candidate_fields:
            return None

        # Predefined or alphabetical static ordering
        order = self.static_order or sorted(graph.task.fields.keys())
        for f in order:
            if f in candidate_fields:
                return self._make_question_action(graph, f)

        # Fallback to first available
        return self._make_question_action(graph, candidate_fields[0])


class MostUncertainSelector(BaseQuestionSelector):
    """Baseline 2: Asks the field with highest marginal uncertainty (or lowest top confidence).
    
    Treats each field in isolation without calculating joint factor-graph information gain.
    """

    def __init__(self, use_calibrated: bool = False):
        super().__init__("MostUncertain")
        self.use_calibrated = use_calibrated

    def select_question(
        self, graph: ConstraintGraph, candidate_fields: List[str]
    ) -> Optional[QuestionAction]:
        if not candidate_fields:
            return None

        best_field = None
        lowest_max_p = 2.0
        highest_marginal_entropy = -1.0

        for f in candidate_fields:
            dist = graph.get_marginal_field_distribution(f, use_calibrated_weights=self.use_calibrated)
            if not dist:
                continue
            probs = list(dist.values())
            max_p = max(probs)
            ent = shannon_entropy(probs)

            # Maximize entropy / minimize top confidence
            if ent > highest_marginal_entropy or (
                abs(ent - highest_marginal_entropy) < 1e-6 and max_p < lowest_max_p
            ):
                highest_marginal_entropy = ent
                lowest_max_p = max_p
                best_field = f

        selected = best_field or candidate_fields[0]
        return self._make_question_action(graph, selected)


class SymbolicCoverageSelector(BaseQuestionSelector):
    """Baseline 3: Generalized Binary Search / Minimax Candidate Partition.
    
    Distribution-free: does not assume any prior distribution or invent probabilities.
    Chooses the question that minimizes the worst-case size of the remaining candidate set,
    maximizing the guaranteed candidate pruning capacity.
    """

    def __init__(self):
        super().__init__("SymbolicCoverage_GBS")

    def select_question(
        self, graph: ConstraintGraph, candidate_fields: List[str]
    ) -> Optional[QuestionAction]:
        if not candidate_fields:
            return None

        rem = graph.get_remaining_candidates()
        n = len(rem)
        if n <= 1:
            return None

        best_field = None
        best_worst_case = n + 1
        best_avg_partition = n + 1.0

        for f in candidate_fields:
            # Count partition sizes for each possible answer
            partition_sizes: Dict[str, int] = {}
            for c in rem:
                val = c.field_values.get(f, "__N_A__")
                partition_sizes[val] = partition_sizes.get(val, 0) + 1

            worst_case = max(partition_sizes.values())
            # Sum of squared partition sizes measures dispersion (lower is better balanced)
            avg_dispersion = sum(s * s for s in partition_sizes.values()) / float(n)

            if worst_case < best_worst_case or (
                worst_case == best_worst_case and avg_dispersion < best_avg_partition
            ):
                best_worst_case = worst_case
                best_avg_partition = avg_dispersion
                best_field = f

        selected = best_field or candidate_fields[0]
        return self._make_question_action(graph, selected)


class EGERSelector(BaseQuestionSelector):
    """Method 4 & 5: Expected Graph Entropy Reduction (Gemini proposal).
    
    Computes Shannon Mutual Information I(C; q) = H(C) - E_v[ H(C | q=v) ].
    """

    def __init__(self, use_calibrated: bool = False, name: str = "EGER"):
        super().__init__(name)
        self.use_calibrated = use_calibrated

    def compute_mutual_information(
        self, graph: ConstraintGraph, field_id: str
    ) -> float:
        rem = graph.get_remaining_candidates()
        n = len(rem)
        if n <= 1:
            return 0.0

        # Prior distribution over configurations
        probs_prior = graph.get_candidate_probabilities(rem, use_calibrated=self.use_calibrated)
        h_prior = shannon_entropy(probs_prior)

        # Marginal answer probabilities P(q=v) and candidate subsets
        subsets: Dict[str, List[Tuple[CandidateConfiguration, float]]] = {}
        for c, p in zip(rem, probs_prior):
            v = c.field_values.get(field_id, "__N_A__")
            if v not in subsets:
                subsets[v] = []
            subsets[v].append((c, p))

        h_conditional = 0.0
        for v, items in subsets.items():
            p_v = sum(p for _, p in items)
            if p_v <= 1e-12:
                continue
            # Posterior probabilities P(c | q=v)
            post_probs = [p / p_v for _, p in items]
            h_v = shannon_entropy(post_probs)
            h_conditional += p_v * h_v

        info_gain = max(0.0, h_prior - h_conditional)
        return info_gain

    def select_question(
        self, graph: ConstraintGraph, candidate_fields: List[str]
    ) -> Optional[QuestionAction]:
        if not candidate_fields:
            return None

        best_field = None
        best_gain = -1.0

        for f in candidate_fields:
            gain = self.compute_mutual_information(graph, f)
            if gain > best_gain:
                best_gain = gain
                best_field = f

        selected = best_field or candidate_fields[0]
        return self._make_question_action(graph, selected)


class EGERUniformSelector(EGERSelector):
    def __init__(self):
        super().__init__(use_calibrated=False, name="EGER_Uniform")


class EGERCalibratedSelector(EGERSelector):
    def __init__(self):
        super().__init__(use_calibrated=True, name="EGER_Calibrated")



class CostAwareEGERSelector(EGERSelector):
    """Method 6: Cost-sensitive Value of Information (VoI).
    
    Maximizes expected information gain per unit of user effort: Delta H(q) / cost(q).
    """

    def __init__(self, use_calibrated: bool = True):
        super().__init__(
            use_calibrated=use_calibrated, name="CostAware_EGER_VoI"
        )

    def select_question(
        self, graph: ConstraintGraph, candidate_fields: List[str]
    ) -> Optional[QuestionAction]:
        if not candidate_fields:
            return None

        best_field = None
        best_efficiency = -1.0

        for f in candidate_fields:
            gain = self.compute_mutual_information(graph, f)
            cost = graph.task.fields[f].cost
            efficiency = gain / max(0.1, cost)

            if efficiency > best_efficiency:
                best_efficiency = efficiency
                best_field = f

        selected = best_field or candidate_fields[0]
        return self._make_question_action(graph, selected)


class AblationNoDependenciesSelector(BaseQuestionSelector):
    """Ablation A1: Ignores schema-attribute dependencies.
    
    Treats each attribute as an isolated slot without considering how confirming
    schema or vendor eliminates dependent fields.
    """

    def __init__(self):
        super().__init__("Ablation_NoDependencies")

    def select_question(
        self, graph: ConstraintGraph, candidate_fields: List[str]
    ) -> Optional[QuestionAction]:
        if not candidate_fields:
            return None

        # Naively selects field with most unique values in global candidate pool
        # ignoring schema hierarchy
        best_field = None
        max_vals = -1
        for f in candidate_fields:
            vals = len({c.field_values.get(f) for c in graph.task.candidate_configurations})
            if vals > max_vals:
                max_vals = vals
                best_field = f

        selected = best_field or candidate_fields[0]
        return self._make_question_action(graph, selected)


class AblationNoConstraintsSelector(BaseQuestionSelector):
    """Ablation A2: Without symbolic constraints.
    
    Does not validate admissibility or prune impossible attribute combinations,
    resulting in redundant questions for already impossible branches.
    """

    def __init__(self):
        super().__init__("Ablation_NoConstraints")

    def select_question(
        self, graph: ConstraintGraph, candidate_fields: List[str]
    ) -> Optional[QuestionAction]:
        if not candidate_fields:
            return None

        # Picks randomly or pseudo-arbitrarily among all declared schema fields
        # even if downstream values are invalid
        return self._make_question_action(graph, candidate_fields[len(candidate_fields) // 2])

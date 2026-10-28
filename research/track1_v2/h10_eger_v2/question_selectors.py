"""Clarification question selectors for H10 v2.

Compares:
- FixedOrder_FormLayout (Baseline 1a: Form layout order)
- FixedOrder_Alphabetical (Baseline 1b: Alphabetical name order)
- FixedOrder_DependencyAware (Baseline 1c: Strong simple top-down schema dependency order)
- MostUncertain (Baseline 2: Myopic marginal entropy / lowest confidence)
- SymbolicCoverage_GBS (Baseline 3: Distribution-free Generalized Binary Search / Minimax partition)
- EGER_Uniform (Gemini uncalibrated conformal set assumption)
- EGER_LearnedCalibrated (Gemini H10 with empirically learned probabilities)
- CostAware_VoI (Value of Information per unit of cognitive effort)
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
    """Selects the first unresolved field in a static predefined list."""

    def __init__(self, static_order: Optional[List[str]] = None, name: str = "FixedOrder"):
        super().__init__(name)
        self.static_order = static_order

    def select_question(
        self, graph: ConstraintGraph, candidate_fields: List[str]
    ) -> Optional[QuestionAction]:
        if not candidate_fields:
            return None

        order = self.static_order or sorted(graph.task.fields.keys())
        for f in order:
            if f in candidate_fields:
                return self._make_question_action(graph, f)

        return self._make_question_action(graph, candidate_fields[0])


class DependencyAwareOrderSelector(BaseQuestionSelector):
    """Strong Simple Baseline: Asks fields in top-down hierarchical dependency order.
    
    Level 0: Root schema / document type
    Level 1: Core branch entities (vendor, store, jurisdiction, fiscal year)
    Level 2: Regime / method / terms
    Level 3: Technical leaf slots (VAT ID, IBAN, terminal ID, filing code)
    """

    HIERARCHY_RANK = {
        "doc_type": 0,
        "vendor": 1,
        "store_id": 1,
        "jurisdiction": 1,
        "fiscal_year": 1,
        "tax_regime": 2,
        "payment_method": 2,
        "renewal_terms": 2,
        "vendor_vat": 3,
        "iban": 3,
        "terminal_id": 3,
        "filing_code": 3,
    }

    def __init__(self):
        super().__init__("FixedOrder_DependencyAware")

    def select_question(
        self, graph: ConstraintGraph, candidate_fields: List[str]
    ) -> Optional[QuestionAction]:
        if not candidate_fields:
            return None

        # Sort candidate fields by topological rank, then by cost, then alphabetically
        sorted_fields = sorted(
            candidate_fields,
            key=lambda f: (
                self.HIERARCHY_RANK.get(f, 99),
                graph.task.fields[f].cost,
                f,
            ),
        )
        return self._make_question_action(graph, sorted_fields[0])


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
    Chooses the question that minimizes the worst-case size of the remaining candidate set.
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
            partition_sizes: Dict[str, int] = {}
            for c in rem:
                val = c.field_values.get(f, "__N_A__")
                partition_sizes[val] = partition_sizes.get(val, 0) + 1

            worst_case = max(partition_sizes.values())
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
    """Expected Graph Entropy Reduction (Gemini proposal).
    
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

        probs_prior = graph.get_candidate_probabilities(rem, use_calibrated=self.use_calibrated)
        h_prior = shannon_entropy(probs_prior)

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


class CostAwareEGERSelector(EGERSelector):
    """Cost-sensitive Value of Information (VoI).
    
    Maximizes expected information gain per unit of user effort: Delta H(q) / cost(q).
    """

    def __init__(self, use_calibrated: bool = True):
        super().__init__(
            use_calibrated=use_calibrated, name="CostAware_VoI"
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

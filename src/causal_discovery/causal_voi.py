"""
Symbolic Value of Information (VOI), Branch Simulation & Active Learning for CR-LDT V8.

Implements:
1. Branch Simulation: W + (H=TRUE) vs W + (H=FALSE) in isolated hypothetical worlds.
2. Value of Information (VOI) and Expected Value of Information (EVI).
3. Risk-Weighted VOI with consequence weighting.
4. Active Learning Loop comparing 9 question selection strategies under limited query budgets.
"""

from __future__ import annotations
import math
import random
from typing import Dict, List, Tuple, Any, Optional, Set
from dataclasses import dataclass, field
import numpy as np

from src.causal_discovery.types import (
    CausalHypothesisRecord,
    HypothesisType,
    EpistemicStatus,
)
from src.models.incremental_belnap_reasoner import (
    IncrementalBelnapReasoner,
    SymbolicRule,
    BELIEF_UNKNOWN,
    BELIEF_TRUE,
    BELIEF_FALSE,
    BELIEF_CONFLICT,
)


@dataclass
class BranchSimulationResult:
    hypothesis_id: str
    impact_if_true: int
    impact_if_false: int
    conflicts_if_true: int
    conflicts_if_false: int
    downstream_hypotheses_unlocked: int
    deterministic_voi: float
    expected_voi: float
    risk_weighted_voi: float


class SymbolicVOIEngine:
    """
    Computes rigorous information-theoretic value of hypotheses using hypothetical Belnap branching.
    """

    def __init__(self, risk_weights: Optional[Dict[str, float]] = None):
        self.risk_weights = risk_weights or {}

    def simulate_branch(
        self,
        hypothesis: CausalHypothesisRecord,
        known_rules: List[SymbolicRule],
        known_evidence: Dict[str, int],
        all_hypotheses: List[CausalHypothesisRecord],
    ) -> BranchSimulationResult:
        """
        Executes branch simulation without mutating factual world state.
        Simulates:
        Branch 1: Hypothesis is TRUE (promoted as positive rule).
        Branch 2: Hypothesis is FALSE (antecedent leads to negative / contradiction).
        """
        # Base factual forward chain
        base_r = IncrementalBelnapReasoner()
        for r in known_rules:
            base_r.add_rule(r)
        for ent, st in known_evidence.items():
            base_r.assert_evidence(ent, st)
        base_res = base_r.forward_chain()
        base_raw = base_res["beliefs_raw"]
        base_resolved = sum(1 for v in base_raw.values() if v != BELIEF_UNKNOWN)

        # Branch 1: H = TRUE
        r_true = IncrementalBelnapReasoner()
        for r in known_rules:
            r_true.add_rule(r)
        rule_true = SymbolicRule(
            id=f"sim_true_{hypothesis.id}",
            antecedents=[(hypothesis.subject, BELIEF_TRUE)],
            consequent_entity=hypothesis.target,
            consequent_polarity=BELIEF_TRUE if hypothesis.polarity else BELIEF_FALSE,
            name=f"[SIM_TRUE] {hypothesis.subject} -> {hypothesis.target}"
        )
        r_true.add_rule(rule_true)
        for ent, st in known_evidence.items():
            r_true.assert_evidence(ent, st)
        res_true = r_true.forward_chain()
        true_raw = res_true["beliefs_raw"]

        # Branch 2: H = FALSE (polarity inverted)
        r_false = IncrementalBelnapReasoner()
        for r in known_rules:
            r_false.add_rule(r)
        rule_false = SymbolicRule(
            id=f"sim_false_{hypothesis.id}",
            antecedents=[(hypothesis.subject, BELIEF_TRUE)],
            consequent_entity=hypothesis.target,
            consequent_polarity=BELIEF_FALSE if hypothesis.polarity else BELIEF_TRUE,
            name=f"[SIM_FALSE] {hypothesis.subject} -> NOT {hypothesis.target}"
        )
        r_false.add_rule(rule_false)
        for ent, st in known_evidence.items():
            r_false.assert_evidence(ent, st)
        res_false = r_false.forward_chain()
        false_raw = res_false["beliefs_raw"]

        # Calculate impacts
        impact_true = sum(1 for k, v in true_raw.items() if v != BELIEF_UNKNOWN and base_raw.get(k, BELIEF_UNKNOWN) == BELIEF_UNKNOWN)
        impact_false = sum(1 for k, v in false_raw.items() if v != BELIEF_UNKNOWN and base_raw.get(k, BELIEF_UNKNOWN) == BELIEF_UNKNOWN)
        conflicts_true = sum(1 for v in true_raw.values() if v == BELIEF_CONFLICT)
        conflicts_false = sum(1 for v in false_raw.values() if v == BELIEF_CONFLICT)

        # Downstream hypotheses unlocked
        unlocked_hyp_count = 0
        for other in all_hypotheses:
            if other.id != hypothesis.id:
                if base_raw.get(other.subject, BELIEF_UNKNOWN) == BELIEF_UNKNOWN:
                    if true_raw.get(other.subject, BELIEF_UNKNOWN) != BELIEF_UNKNOWN:
                        unlocked_hyp_count += 1

        prob_true = max(0.05, min(0.95, hypothesis.ledger.model_confidence))
        prob_false = 1.0 - prob_true

        det_voi = float(impact_true)
        exp_voi = float(prob_true * impact_true + prob_false * impact_false)

        # Risk-weighted VOI
        rw_sum = 0.0
        for k, v in true_raw.items():
            if v != BELIEF_UNKNOWN and base_raw.get(k, BELIEF_UNKNOWN) == BELIEF_UNKNOWN:
                rw_sum += self.risk_weights.get(k, 1.0)
        risk_voi = rw_sum * hypothesis.risk_weight

        hypothesis.value_of_information = det_voi
        hypothesis.expected_voi = exp_voi

        return BranchSimulationResult(
            hypothesis_id=hypothesis.id,
            impact_if_true=impact_true,
            impact_if_false=impact_false,
            conflicts_if_true=conflicts_true,
            conflicts_if_false=conflicts_false,
            downstream_hypotheses_unlocked=unlocked_hyp_count,
            deterministic_voi=det_voi,
            expected_voi=exp_voi,
            risk_weighted_voi=risk_voi,
        )

    def select_next_question(
        self,
        candidate_hypotheses: List[CausalHypothesisRecord],
        strategy: str,
        known_rules: List[SymbolicRule],
        known_evidence: Dict[str, int],
    ) -> Optional[CausalHypothesisRecord]:
        """Selects the single optimal hypothesis to verify next under the specified strategy."""
        unres = [h for h in candidate_hypotheses if h.status in (EpistemicStatus.HYPOTHESIZED, EpistemicStatus.UNRESOLVED)]
        if not unres:
            return None

        # Precompute branch simulations for VOI-based strategies
        if strategy in ("highest_voi", "highest_evi", "risk_weighted_voi", "falsification_first", "highest_downstream_impact"):
            for h in unres:
                self.simulate_branch(h, known_rules, known_evidence, candidate_hypotheses)

        if strategy == "random":
            return random.choice(unres)
        elif strategy == "highest_confidence":
            return max(unres, key=lambda h: h.ledger.model_confidence)
        elif strategy == "lowest_confidence":
            return min(unres, key=lambda h: abs(h.ledger.model_confidence - 0.50))
        elif strategy == "highest_degree":
            # Count occurrence of subject/target
            deg_map: Dict[str, int] = {}
            for h in candidate_hypotheses:
                deg_map[h.subject] = deg_map.get(h.subject, 0) + 1
                deg_map[h.target] = deg_map.get(h.target, 0) + 1
            return max(unres, key=lambda h: deg_map.get(h.subject, 0) + deg_map.get(h.target, 0))
        elif strategy == "highest_downstream_impact":
            return max(unres, key=lambda h: h.value_of_information)
        elif strategy == "highest_voi":
            return max(unres, key=lambda h: (h.value_of_information, h.ledger.model_confidence))
        elif strategy == "highest_evi":
            return max(unres, key=lambda h: (h.expected_voi, h.ledger.model_confidence))
        elif strategy == "falsification_first":
            # Prioritizes hypotheses where false impact is largest or potential conflict is highest
            return max(unres, key=lambda h: (1.0 - h.ledger.model_confidence, h.value_of_information))
        elif strategy == "risk_weighted_voi":
            return max(unres, key=lambda h: (h.risk_weight * h.value_of_information, h.expected_voi))
        else:
            return unres[0]


class ActiveLearningCausalLoop:
    """
    Simulates the active learning loop under restricted verification budgets.
    """

    def __init__(self, voi_engine: Optional[SymbolicVOIEngine] = None):
        self.voi_engine = voi_engine or SymbolicVOIEngine()

    def run_budget_experiment(
        self,
        candidate_hypotheses: List[CausalHypothesisRecord],
        ground_truth_edges: Set[Tuple[str, str]],
        initial_rules: List[SymbolicRule],
        initial_evidence: Dict[str, int],
        target_entities: List[str],
        budget: int = 5,
        strategy: str = "highest_voi",
    ) -> Dict[str, Any]:
        """
        Runs active learning up to query budget.
        Returns trajectory of uncertainty reduction, useful conclusions, and queries used.
        """
        curr_hyps = [h.model_copy(deep=True) for h in candidate_hypotheses]
        curr_rules = list(initial_rules)
        curr_evidence = dict(initial_evidence)

        queries_used = 0
        useful_conclusions_trajectory = []
        uncertainty_trajectory = []

        # Baseline resolution
        base_r = IncrementalBelnapReasoner()
        for r in curr_rules:
            base_r.add_rule(r)
        for ent, st in curr_evidence.items():
            base_r.assert_evidence(ent, st)
        base_res = base_r.forward_chain()
        resolved_count = sum(1 for e in target_entities if base_res["beliefs_raw"].get(e, BELIEF_UNKNOWN) != BELIEF_UNKNOWN)
        useful_conclusions_trajectory.append(resolved_count)
        uncertainty_trajectory.append(len(target_entities) - resolved_count)

        for step in range(budget):
            selected = self.voi_engine.select_next_question(curr_hyps, strategy, curr_rules, curr_evidence)
            if not selected:
                break

            queries_used += 1
            # Query oracle
            is_valid = (selected.subject, selected.target) in ground_truth_edges

            if is_valid:
                selected.status = EpistemicStatus.EXTERNALLY_VERIFIED
                new_rule = SymbolicRule(
                    id=f"active_rule_{selected.id}",
                    antecedents=[(selected.subject, BELIEF_TRUE)],
                    consequent_entity=selected.target,
                    consequent_polarity=BELIEF_TRUE if selected.polarity else BELIEF_FALSE,
                    name=f"[VERIFIED] {selected.subject} -> {selected.target}"
                )
                curr_rules.append(new_rule)
            else:
                selected.status = EpistemicStatus.REJECTED

            # Forward chain
            step_r = IncrementalBelnapReasoner()
            for r in curr_rules:
                step_r.add_rule(r)
            for ent, st in curr_evidence.items():
                step_r.assert_evidence(ent, st)
            step_res = step_r.forward_chain()

            resolved_now = sum(1 for e in target_entities if step_res["beliefs_raw"].get(e, BELIEF_UNKNOWN) != BELIEF_UNKNOWN)
            useful_conclusions_trajectory.append(resolved_now)
            uncertainty_trajectory.append(len(target_entities) - resolved_now)

        return {
            "strategy": strategy,
            "budget": budget,
            "queries_used": queries_used,
            "final_resolved": useful_conclusions_trajectory[-1] if useful_conclusions_trajectory else 0,
            "uncertainty_trajectory": uncertainty_trajectory,
            "useful_conclusions_trajectory": useful_conclusions_trajectory,
            "uncertainty_reduction_per_query": (uncertainty_trajectory[0] - uncertainty_trajectory[-1]) / max(1, queries_used),
            "useful_conclusions_per_query": (useful_conclusions_trajectory[-1] - useful_conclusions_trajectory[0]) / max(1, queries_used),
        }

"""
ACRE-RW: Value of Information (VOI) Planner v2.
Implements 1-step Myopic VOI and bounded Lookahead VOI (depth 1, 2, 3) with beam search.

Principles:
    - Multi-component objective: information gain, goal progress, cost, risk, reversibility.
    - Explicitly records components separately to avoid opaque scalar collapses.
"""

from __future__ import annotations
import math
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass, field

from src.acre.realworld.experiments.models import DiagnosticExperiment, SafetyClass
from src.acre.realworld.hypotheses import SoftwareHypothesis, HypothesisPool


@dataclass
class VoiEvaluationResult:
    experiment_id: str
    action_description: str
    expected_info_gain: float
    goal_progress: float
    action_cost: float
    action_risk: float
    reversibility_bonus: float
    net_voi_score: float
    distinguished_hypotheses: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "experiment_id": self.experiment_id,
            "action_description": self.action_description,
            "expected_info_gain": round(self.expected_info_gain, 4),
            "goal_progress": round(self.goal_progress, 4),
            "action_cost": round(self.action_cost, 2),
            "action_risk": round(self.action_risk, 2),
            "reversibility_bonus": round(self.reversibility_bonus, 2),
            "net_voi_score": round(self.net_voi_score, 4),
            "distinguished_hypotheses": self.distinguished_hypotheses,
        }


class RealWorldVoiPlanner:
    """
    VOI Planner for diagnostic software experiments.
    Supports both Myopic (1-step) and Bounded Lookahead (depth 1, 2, 3) search.
    """

    def __init__(
        self,
        lookahead_depth: int = 1,
        beam_width: int = 3,
        cost_weight: float = 0.15,
        risk_weight: float = 0.50,
    ):
        self.lookahead_depth = max(1, min(lookahead_depth, 3))
        self.beam_width = beam_width
        self.cost_weight = cost_weight
        self.risk_weight = risk_weight

    def evaluate_experiment(
        self,
        experiment: DiagnosticExperiment,
        active_hypotheses: List[SoftwareHypothesis],
    ) -> VoiEvaluationResult:
        """
        Evaluates a single diagnostic experiment on epistemic components.
        """
        n_active = len(active_hypotheses)
        if n_active <= 1:
            return VoiEvaluationResult(
                experiment_id=experiment.id,
                action_description=experiment.description,
                expected_info_gain=0.0,
                goal_progress=1.0 if n_active == 1 else 0.0,
                action_cost=experiment.cost,
                action_risk=experiment.risk,
                reversibility_bonus=0.2 if experiment.reversibility else 0.0,
                net_voi_score=0.0,
                distinguished_hypotheses=[],
            )

        # Count how many active hypotheses this experiment distinguishes
        distinguished = [h.id for h in active_hypotheses if h.id in experiment.hypotheses_distinguished]
        k = len(distinguished)
        
        # Binary split Shannon entropy model
        # Prior entropy H0 = log2(N)
        # If test partitions into k and (N - k), expected posterior entropy:
        # H1 = (k/N)*log2(k) + ((N-k)/N)*log2(N-k)
        # IG = H0 - H1
        if 0 < k < n_active:
            p = k / n_active
            h_post = -(p * math.log2(p) + (1.0 - p) * math.log2(1.0 - p))
            info_gain = 1.0 - h_post  # Max info gain when p = 0.5
        elif k == n_active:
            info_gain = 0.70  # Uniform test capable of confirming/rejecting all
        else:
            # Fallback heuristic: experiments testing relevant subjects
            exp_targets = {experiment.target.lower()} | {str(v).lower() for v in experiment.parameters.values()}
            matched = sum(1 for h in active_hypotheses if any(s.lower() in exp_targets for s in h.subjects))
            info_gain = 0.35 * (matched / n_active) if matched else 0.05

        # Goal progress: fraction of hypothesis space pruned or resolved
        goal_progress = min(1.0, (k + 1) / n_active)

        # Reversibility bonus
        rev_bonus = 0.20 if experiment.reversibility else 0.0
        if experiment.safety_class == SafetyClass.READ_ONLY:
            rev_bonus += 0.10

        # Net VOI score: IG + goal_progress - cost_penalty - risk_penalty + rev_bonus
        cost_penalty = self.cost_weight * experiment.cost
        risk_penalty = self.risk_weight * experiment.risk
        net_score = info_gain + (0.5 * goal_progress) - cost_penalty - risk_penalty + rev_bonus

        return VoiEvaluationResult(
            experiment_id=experiment.id,
            action_description=experiment.description,
            expected_info_gain=info_gain,
            goal_progress=goal_progress,
            action_cost=experiment.cost,
            action_risk=experiment.risk,
            reversibility_bonus=rev_bonus,
            net_voi_score=net_score,
            distinguished_hypotheses=distinguished,
        )

    def select_experiment(
        self,
        candidate_experiments: List[DiagnosticExperiment],
        hypothesis_pool: HypothesisPool,
    ) -> Tuple[Optional[DiagnosticExperiment], List[VoiEvaluationResult]]:
        """
        Selects optimal experiment using myopic or lookahead VOI.
        """
        active_hyp = hypothesis_pool.active_hypotheses()
        if not candidate_experiments:
            return None, []

        # 1-step evaluations
        evaluations: List[VoiEvaluationResult] = [
            self.evaluate_experiment(exp, active_hyp)
            for exp in candidate_experiments
            if exp.is_auto_executable()
        ]

        if not evaluations:
            # Fallback if none are strictly auto_executable (or all filtered)
            evaluations = [self.evaluate_experiment(exp, active_hyp) for exp in candidate_experiments]

        # Rank evaluations
        evaluations.sort(key=lambda ev: ev.net_voi_score, reverse=True)

        # Depth 1: Myopic VOI
        if self.lookahead_depth == 1 or len(candidate_experiments) <= 1:
            best_id = evaluations[0].experiment_id if evaluations else None
            best_exp = next((e for e in candidate_experiments if e.id == best_id), None)
            return best_exp, evaluations

        # Depth > 1: Bounded Lookahead Beam Search
        top_candidates = evaluations[:self.beam_width]
        best_candidate_id = top_candidates[0].experiment_id
        best_lookahead_score = -float("inf")

        for cand_eval in top_candidates:
            # Simulate remaining hypotheses after candidate action
            dist = set(cand_eval.distinguished_hypotheses)
            sim_remaining = [h for h in active_hyp if h.id not in dist]
            
            # Step 2 lookahead on remaining candidates
            step2_candidates = [e for e in candidate_experiments if e.id != cand_eval.experiment_id]
            if step2_candidates and sim_remaining:
                step2_evals = [self.evaluate_experiment(e, sim_remaining) for e in step2_candidates]
                best_step2 = max(ev.net_voi_score for ev in step2_evals) if step2_evals else 0.0
            else:
                best_step2 = 0.0

            total_path_score = cand_eval.net_voi_score + (0.80 * best_step2)
            if total_path_score > best_lookahead_score:
                best_lookahead_score = total_path_score
                best_candidate_id = cand_eval.experiment_id

        selected_exp = next((e for e in candidate_experiments if e.id == best_candidate_id), None)
        return selected_exp, evaluations

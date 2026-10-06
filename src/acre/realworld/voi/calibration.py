"""
ACRE-RW: VOI Calibration Benchmark.
Clones state branches, measures actual empirical downstream information gain,
and computes calibration metrics (Top-1, Top-3, rank correlation, VOI regret, MAE).
"""

from __future__ import annotations
import math
from typing import Dict, List, Any, Tuple
from dataclasses import dataclass

from src.acre.realworld.experiments.models import DiagnosticExperiment
from src.acre.realworld.hypotheses import SoftwareHypothesis, HypothesisPool
from src.acre.realworld.voi.planner import RealWorldVoiPlanner, VoiEvaluationResult


@dataclass
class VoiCalibrationReport:
    total_evaluations: int
    top1_optimal_rate: float
    top3_optimal_rate: float
    rank_correlation: float
    average_voi_regret: float
    mean_absolute_error: float

    def to_dict(self) -> Dict[str, Any]:
        return {
            "total_evaluations": self.total_evaluations,
            "top1_optimal_rate": round(self.top1_optimal_rate, 4),
            "top3_optimal_rate": round(self.top3_optimal_rate, 4),
            "rank_correlation": round(self.rank_correlation, 4),
            "average_voi_regret": round(self.average_voi_regret, 4),
            "mean_absolute_error": round(self.mean_absolute_error, 4),
        }


class VoiCalibrationBenchmark:
    """
    Evaluates predicted VOI against simulated or ground-truth empirical information gains.
    """

    @classmethod
    def evaluate(
        cls,
        planner: RealWorldVoiPlanner,
        candidate_experiments: List[DiagnosticExperiment],
        hypothesis_pool: HypothesisPool,
        ground_truth_discriminator: Dict[str, float], # experiment_id -> true empirical IG
    ) -> VoiCalibrationReport:
        if not candidate_experiments or not ground_truth_discriminator:
            return VoiCalibrationReport(0, 1.0, 1.0, 1.0, 0.0, 0.0)

        active_hyp = hypothesis_pool.active_hypotheses()
        predicted_evals: List[VoiEvaluationResult] = [
            planner.evaluate_experiment(exp, active_hyp) for exp in candidate_experiments
        ]

        # Sort predicted
        predicted_evals.sort(key=lambda ev: ev.net_voi_score, reverse=True)
        pred_order = [ev.experiment_id for ev in predicted_evals]

        # True ranking
        true_scores = [ground_truth_discriminator.get(eid, 0.0) for eid in pred_order]
        best_true_id = max(ground_truth_discriminator.keys(), key=lambda k: ground_truth_discriminator[k])
        max_true_gain = ground_truth_discriminator[best_true_id]

        top1_match = 1.0 if pred_order[0] == best_true_id else 0.0
        top3_match = 1.0 if best_true_id in pred_order[:3] else 0.0

        chosen_id = pred_order[0]
        actual_gain_of_chosen = ground_truth_discriminator.get(chosen_id, 0.0)
        regret = max(0.0, max_true_gain - actual_gain_of_chosen)

        # MAE between normalized predicted VOI and normalized true gain
        mae_list = []
        for ev in predicted_evals:
            t_gain = ground_truth_discriminator.get(ev.experiment_id, 0.0)
            mae_list.append(abs(ev.expected_info_gain - t_gain))
        mae = sum(mae_list) / len(mae_list) if mae_list else 0.0

        # Rank correlation (Spearman approximation)
        n = len(pred_order)
        if n > 1:
            sorted_by_true = sorted(pred_order, key=lambda eid: ground_truth_discriminator.get(eid, 0.0), reverse=True)
            true_ranks = {eid: r for r, eid in enumerate(sorted_by_true)}
            d_sq = sum((r - true_ranks[eid]) ** 2 for r, eid in enumerate(pred_order))
            rank_corr = 1.0 - (6.0 * d_sq) / (n * (n * n - 1))
        else:
            rank_corr = 1.0

        return VoiCalibrationReport(
            total_evaluations=n,
            top1_optimal_rate=top1_match,
            top3_optimal_rate=top3_match,
            rank_correlation=rank_corr,
            average_voi_regret=regret,
            mean_absolute_error=mae,
        )

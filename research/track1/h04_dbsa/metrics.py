"""Evaluation metrics for schema matching.

Calculates Precision, Recall, F1, Top-1/Top-3 Accuracy, MRR,
and top-2 score margins (ambiguity analysis).
"""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

import numpy as np

from research.track1.h04_dbsa.contracts import (
    ColumnMatchGroundTruth,
    MatchPrediction,
    ProblemEvaluationResult,
    SchemaMatchingProblem,
)


def evaluate_predictions(
    problem: SchemaMatchingProblem,
    predictions: List[MatchPrediction],
    matcher_name: str,
    latency_ms: float,
) -> ProblemEvaluationResult:
    """Evaluate predictions against ground truth for a single problem."""
    gt_map: Dict[str, Optional[str]] = {
        gt.source_column: gt.target_column for gt in problem.ground_truth
    }

    tp = 0
    fp = 0
    fn = 0
    tn = 0

    top1_correct = 0
    top3_correct = 0
    rr_sum = 0.0
    evaluated_targets = 0

    margins_correct: List[float] = []
    margins_incorrect: List[float] = []

    pred_by_col = {p.source_column: p for p in predictions}

    for sc, expected_tc in gt_map.items():
        pred = pred_by_col.get(sc)
        predicted_tc = pred.target_column if pred else None
        margin = pred.top2_margin if pred else 0.0

        if expected_tc is not None:
            # Positive ground truth match exists
            evaluated_targets += 1
            if predicted_tc == expected_tc:
                tp += 1
                margins_correct.append(margin)
            else:
                if predicted_tc is not None:
                    fp += 1
                else:
                    fn += 1
                margins_incorrect.append(margin)

            # Ranking metrics across candidate scores
            if pred and pred.candidate_scores:
                sorted_candidates = sorted(
                    pred.candidate_scores.items(), key=lambda x: x[1], reverse=True
                )
                ranked_col_names = [c[0] for c in sorted_candidates]
                if ranked_col_names and ranked_col_names[0] == expected_tc:
                    top1_correct += 1
                if expected_tc in ranked_col_names[:3]:
                    top3_correct += 1
                if expected_tc in ranked_col_names:
                    rank = ranked_col_names.index(expected_tc) + 1
                    rr_sum += 1.0 / rank
                else:
                    rr_sum += 0.0
        else:
            # Ground truth is UNMATCHED
            if predicted_tc is None:
                tn += 1
                margins_correct.append(margin)
            else:
                fp += 1
                margins_incorrect.append(margin)

    precision = float(tp / (tp + fp)) if (tp + fp) > 0 else (1.0 if fn == 0 else 0.0)
    recall = float(tp / (tp + fn)) if (tp + fn) > 0 else 1.0
    f1 = float((2 * precision * recall) / (precision + recall)) if (precision + recall) > 0 else 0.0

    top1_acc = float(top1_correct / evaluated_targets) if evaluated_targets > 0 else 1.0
    top3_acc = float(top3_correct / evaluated_targets) if evaluated_targets > 0 else 1.0
    mrr = float(rr_sum / evaluated_targets) if evaluated_targets > 0 else 1.0

    mean_margin_corr = float(np.mean(margins_correct)) if margins_correct else 0.0
    mean_margin_incorr = float(np.mean(margins_incorrect)) if margins_incorrect else 0.0

    return ProblemEvaluationResult(
        problem_id=problem.problem_id,
        domain=problem.domain,
        perturbation=problem.perturbation.value,
        split=problem.split,
        matcher_name=matcher_name,
        precision=precision,
        recall=recall,
        f1=f1,
        top1_accuracy=top1_acc,
        top3_accuracy=top3_acc,
        mrr=mrr,
        mean_margin_correct=mean_margin_corr,
        mean_margin_incorrect=mean_margin_incorr,
        latency_ms=latency_ms,
        total_source_columns=len(problem.source_table.columns),
        matched_predictions=sum(1 for p in predictions if p.target_column is not None),
        ground_truth_matches=evaluated_targets,
        true_positives=tp,
        false_positives=fp,
        false_negatives=fn,
        true_negatives_unmatched=tn,
    )


def aggregate_results(
    results: List[ProblemEvaluationResult],
) -> Dict[str, Any]:
    """Aggregate evaluation results across problems."""
    if not results:
        return {}

    n = len(results)
    return {
        "n_problems": n,
        "precision": float(np.mean([r.precision for r in results])),
        "recall": float(np.mean([r.recall for r in results])),
        "f1": float(np.mean([r.f1 for r in results])),
        "top1_accuracy": float(np.mean([r.top1_accuracy for r in results])),
        "top3_accuracy": float(np.mean([r.top3_accuracy for r in results])),
        "mrr": float(np.mean([r.mrr for r in results])),
        "mean_margin_correct": float(np.mean([r.mean_margin_correct for r in results])),
        "mean_margin_incorrect": float(np.mean([r.mean_margin_incorrect for r in results])),
        "latency_ms_per_problem": float(np.mean([r.latency_ms for r in results])),
        "total_columns_evaluated": sum(r.total_source_columns for r in results),
        "total_true_positives": sum(r.true_positives for r in results),
        "total_false_positives": sum(r.false_positives for r in results),
        "total_false_negatives": sum(r.false_negatives for r in results),
    }

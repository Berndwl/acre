"""Comprehensive evaluation metrics for schema matching including bootstrap intervals,
FMEM, unmatched accuracy, and ambiguous case isolation.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from research.track1_v2.h04_dbsa_v2.contracts import (
    MatchPrediction,
    ProblemEvaluationResult,
    SchemaMatchingProblem,
)


def evaluate_predictions(
    problem: SchemaMatchingProblem,
    predictions: List[MatchPrediction],
    matcher_name: str,
    latencies: Dict[str, float],
) -> ProblemEvaluationResult:
    gt_map: Dict[str, Optional[str]] = {
        gt.source_column: gt.target_column for gt in problem.ground_truth
    }
    ambiguous_set = {
        gt.source_column for gt in problem.ground_truth if gt.is_relationally_ambiguous
    }

    tp = 0
    fp = 0
    fn = 0
    tn_unmatched = 0
    fp_unmatched = 0

    top1_correct = 0
    top3_correct = 0
    rr_sum = 0.0
    evaluated_targets = 0

    ambiguous_correct = 0
    ambiguous_total = len(ambiguous_set)

    margins_correct: List[float] = []
    margins_incorrect: List[float] = []

    pred_by_col = {p.source_column: p for p in predictions}
    all_correct = True

    for sc, expected_tc in gt_map.items():
        pred = pred_by_col.get(sc)
        predicted_tc = pred.target_column if pred else None
        margin = pred.top2_margin if pred else 0.0

        if expected_tc is not None:
            evaluated_targets += 1
            if predicted_tc == expected_tc:
                tp += 1
                margins_correct.append(margin)
                if sc in ambiguous_set:
                    ambiguous_correct += 1
            else:
                all_correct = False
                if predicted_tc is not None:
                    fp += 1
                else:
                    fn += 1
                margins_incorrect.append(margin)

            if pred and pred.candidate_scores:
                sorted_cands = sorted(pred.candidate_scores.items(), key=lambda x: x[1], reverse=True)
                ranked_names = [c[0] for c in sorted_cands]
                if ranked_names and ranked_names[0] == expected_tc:
                    top1_correct += 1
                if expected_tc in ranked_names[:3]:
                    top3_correct += 1
                if expected_tc in ranked_names:
                    rank = ranked_names.index(expected_tc) + 1
                    rr_sum += 1.0 / rank
        else:
            # Ground truth is UNMATCHED
            if predicted_tc is None:
                tn_unmatched += 1
                margins_correct.append(margin)
            else:
                all_correct = False
                fp_unmatched += 1
                margins_incorrect.append(margin)

    precision = float(tp / (tp + fp)) if (tp + fp) > 0 else (1.0 if fn == 0 else 0.0)
    recall = float(tp / (tp + fn)) if (tp + fn) > 0 else 1.0
    f1 = float((2 * precision * recall) / (precision + recall)) if (precision + recall) > 0 else 0.0

    top1_acc = float(top1_correct / evaluated_targets) if evaluated_targets > 0 else 1.0
    top3_acc = float(top3_correct / evaluated_targets) if evaluated_targets > 0 else 1.0
    mrr = float(rr_sum / evaluated_targets) if evaluated_targets > 0 else 1.0

    unmatched_gold = sum(1 for gt in problem.ground_truth if gt.target_column is None)
    unmatched_pred = sum(1 for p in predictions if p.target_column is None)
    unmatched_prec = float(tn_unmatched / unmatched_pred) if unmatched_pred > 0 else None
    unmatched_rec = float(tn_unmatched / unmatched_gold) if unmatched_gold > 0 else None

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
        full_mapping_exact_match=all_correct,
        top1_accuracy=top1_acc,
        top3_accuracy=top3_acc,
        mrr=mrr,
        unmatched_precision=unmatched_prec,
        unmatched_recall=unmatched_rec,
        mean_margin_correct=mean_margin_corr,
        mean_margin_incorrect=mean_margin_incorr,
        latency_feature_ms=latencies.get("feature_ms", 0.0),
        latency_embedding_ms=latencies.get("embedding_ms", 0.0),
        latency_scoring_ms=latencies.get("scoring_ms", 0.0),
        latency_assignment_ms=latencies.get("assignment_ms", 0.0),
        total_latency_ms=latencies.get("total_ms", 0.0),
        total_source_columns=len(problem.source_table.columns),
        true_positives=tp,
        false_positives=fp,
        false_negatives=fn,
        true_negatives_unmatched=tn_unmatched,
        false_positives_unmatched=fp_unmatched,
        relationally_ambiguous_correct=ambiguous_correct,
        relationally_ambiguous_total=ambiguous_total,
    )


def compute_bootstrap_ci(
    values: Sequence[float],
    n_bootstraps: int = 1000,
    ci: float = 0.95,
    seed: int = 42,
) -> Tuple[float, float]:
    """Compute empirical non-parametric bootstrap confidence interval."""
    if not values:
        return 0.0, 0.0
    rng = np.random.default_rng(seed)
    arr = np.array(values)
    boot_means = []
    n = len(arr)
    for _ in range(n_bootstraps):
        sample = rng.choice(arr, size=n, replace=True)
        boot_means.append(float(np.mean(sample)))
    alpha = (1.0 - ci) / 2.0
    low = float(np.percentile(boot_means, alpha * 100))
    high = float(np.percentile(boot_means, (1.0 - alpha) * 100))
    return low, high


def aggregate_results(
    results: List[ProblemEvaluationResult],
    seed: int = 42,
) -> Dict[str, Any]:
    """Aggregate evaluation metrics across problem results."""
    if not results:
        return {}

    n = len(results)
    f1_list = [r.f1 for r in results]
    f1_ci_low, f1_ci_high = compute_bootstrap_ci(f1_list, seed=seed)

    ambig_corr = sum(r.relationally_ambiguous_correct for r in results)
    ambig_tot = sum(r.relationally_ambiguous_total for r in results)
    ambig_f1 = float(ambig_corr / ambig_tot) if ambig_tot > 0 else 1.0

    return {
        "n_problems": n,
        "macro_f1": float(np.mean(f1_list)),
        "f1_ci_95": [f1_ci_low, f1_ci_high],
        "precision": float(np.mean([r.precision for r in results])),
        "recall": float(np.mean([r.recall for r in results])),
        "fmem_rate": float(np.mean([1.0 if r.full_mapping_exact_match else 0.0 for r in results])),
        "top1_accuracy": float(np.mean([r.top1_accuracy for r in results])),
        "top3_accuracy": float(np.mean([r.top3_accuracy for r in results])),
        "mrr": float(np.mean([r.mrr for r in results])),
        "relationally_ambiguous_f1": ambig_f1,
        "mean_margin_correct": float(np.mean([r.mean_margin_correct for r in results])),
        "mean_margin_incorrect": float(np.mean([r.mean_margin_incorrect for r in results])),
        "latency_feature_ms": float(np.mean([r.latency_feature_ms for r in results])),
        "latency_embedding_ms": float(np.mean([r.latency_embedding_ms for r in results])),
        "latency_scoring_ms": float(np.mean([r.latency_scoring_ms for r in results])),
        "latency_assignment_ms": float(np.mean([r.latency_assignment_ms for r in results])),
        "latency_total_ms": float(np.mean([r.total_latency_ms for r in results])),
        "total_columns_evaluated": sum(r.total_source_columns for r in results),
        "total_true_positives": sum(r.true_positives for r in results),
        "total_false_positives": sum(r.false_positives for r in results),
        "total_false_negatives": sum(r.false_negatives for r in results),
    }

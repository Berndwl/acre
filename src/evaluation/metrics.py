"""
Comprehensive Evaluation Metrics for Contrastive Lattice Deduction.

Computes:
1. Exact Viable-Set Accuracy (all-or-nothing set match)
2. Micro & Macro Candidate Precision, Recall, F1
3. Singleton / Final Hypothesis Accuracy
4. Contradiction Detection Accuracy (Bottom State)
5. Uncertainty Calibration (Brier Score, Expected Calibration Error)
6. Subgroup breakdowns across Deduction Depth and Candidate Count.
"""

from __future__ import annotations
import torch
import numpy as np
from typing import Dict, Any, List, Optional


def compute_metrics(
    pred_viabilities: np.ndarray,      # [N, max_K] in [0, 1]
    target_viabilities: np.ndarray,    # [N, max_K] in {0, 1}
    candidate_masks: np.ndarray,       # [N, max_K] bool
    pred_contradictions: np.ndarray,   # [N] in [0, 1]
    target_contradictions: np.ndarray, # [N] in {0, 1}
    depths: Optional[np.ndarray] = None,
    candidate_counts: Optional[np.ndarray] = None,
    threshold: float = 0.5,
) -> Dict[str, Any]:
    """
    Computes all benchmark metrics over evaluation predictions.
    """
    N, max_K = pred_viabilities.shape

    exact_set_matches = []
    singleton_matches = []
    singleton_totals = 0

    tp_total, fp_total, fn_total = 0, 0, 0
    brier_scores = []
    all_confidences = []
    all_accuracies = []

    # Per-sample loops
    for i in range(N):
        mask = candidate_masks[i]
        p_v = pred_viabilities[i][mask]
        t_v = target_viabilities[i][mask]

        pred_binary = (p_v >= threshold).astype(int)
        target_binary = (t_v >= 0.5).astype(int)

        # 1. Exact Set Match
        is_exact = np.array_equal(pred_binary, target_binary)
        exact_set_matches.append(float(is_exact))

        # 2. Singleton Hypothesis Accuracy
        if target_binary.sum() == 1:
            singleton_totals += 1
            true_idx = np.argmax(target_binary)
            pred_idx = np.argmax(p_v)
            if pred_idx == true_idx and pred_binary[pred_idx] == 1 and pred_binary.sum() == 1:
                singleton_matches.append(1.0)
            else:
                singleton_matches.append(0.0)

        # 3. Precision / Recall / F1 components
        tp = np.logical_and(pred_binary == 1, target_binary == 1).sum()
        fp = np.logical_and(pred_binary == 1, target_binary == 0).sum()
        fn = np.logical_and(pred_binary == 0, target_binary == 1).sum()

        tp_total += tp
        fp_total += fp
        fn_total += fn

        # 4. Calibration (Brier Score)
        brier = np.mean((p_v - t_v) ** 2)
        brier_scores.append(brier)

        # Collect for ECE
        all_confidences.extend(p_v.tolist())
        all_accuracies.extend((pred_binary == target_binary).astype(float).tolist())

    # Aggregate Precision, Recall, F1
    prec = tp_total / max(tp_total + fp_total, 1)
    rec = tp_total / max(tp_total + fn_total, 1)
    f1 = 2 * prec * rec / max(prec + rec, 1e-9)

    # Contradiction metrics
    pred_contra_bin = (pred_contradictions >= threshold).astype(int)
    target_contra_bin = (target_contradictions >= 0.5).astype(int)
    contra_acc = float(np.mean(pred_contra_bin == target_contra_bin))

    # Expected Calibration Error (ECE) with 10 bins
    ece = compute_ece(np.array(all_confidences), np.array(all_accuracies), n_bins=10)

    results: Dict[str, Any] = {
        "exact_set_accuracy": float(np.mean(exact_set_matches)) if exact_set_matches else 0.0,
        "candidate_precision": float(prec),
        "candidate_recall": float(rec),
        "candidate_f1": float(f1),
        "singleton_accuracy": float(np.mean(singleton_matches)) if singleton_matches else 0.0,
        "contradiction_accuracy": contra_acc,
        "brier_score": float(np.mean(brier_scores)) if brier_scores else 0.0,
        "ece": float(ece),
        "num_samples": N,
    }

    # Breakdown by reasoning depth
    if depths is not None and len(depths) == N:
        unique_depths = sorted(list(set(depths)))
        depth_breakdown = {}
        for d in unique_depths:
            d_idx = np.where(depths == d)[0]
            d_exact = [exact_set_matches[idx] for idx in d_idx]
            depth_breakdown[int(d)] = {
                "exact_set_accuracy": float(np.mean(d_exact)),
                "count": len(d_idx),
            }
        results["depth_breakdown"] = depth_breakdown

    # Breakdown by candidate count
    if candidate_counts is not None and len(candidate_counts) == N:
        unique_counts = sorted(list(set(candidate_counts)))
        count_breakdown = {}
        for c in unique_counts:
            c_idx = np.where(candidate_counts == c)[0]
            c_exact = [exact_set_matches[idx] for idx in c_idx]
            count_breakdown[int(c)] = {
                "exact_set_accuracy": float(np.mean(c_exact)),
                "count": len(c_idx),
            }
        results["candidate_count_breakdown"] = count_breakdown

    return results


def compute_ece(confidences: np.ndarray, accuracies: np.ndarray, n_bins: int = 10) -> float:
    """Computes Expected Calibration Error."""
    if len(confidences) == 0:
        return 0.0

    bin_boundaries = np.linspace(0, 1, n_bins + 1)
    ece = 0.0
    n = len(confidences)

    for i in range(n_bins):
        bin_lower = bin_boundaries[i]
        bin_upper = bin_boundaries[i + 1]

        in_bin = (confidences > bin_lower) & (confidences <= bin_upper)
        prop_in_bin = np.mean(in_bin)

        if prop_in_bin > 0:
            accuracy_in_bin = np.mean(accuracies[in_bin])
            avg_confidence_in_bin = np.mean(confidences[in_bin])
            ece += np.abs(avg_confidence_in_bin - accuracy_in_bin) * prop_in_bin

    return float(ece)

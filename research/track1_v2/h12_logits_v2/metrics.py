"""
metrics.py - Evaluation, Conformal Calibration, and Statistical Testing for H12 v2

Provides:
- Split Conformal Prediction (inductive conformal calibration on calibration split)
- Naive Credible Set (cumulative softmax mass >= 0.90) comparison
- Accuracy and Decision Correctness
- ECE (Expected Calibration Error) and Brier Score
- Paired Bootstrap 95% Confidence Intervals for Non-Inferiority
- Latency percentiles (p50, p90, p95, p99) and speedup ratios
- Candidate permutation invariance metrics
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Sequence, Tuple
import numpy as np


def compute_conformal_threshold(
    calibration_probs: List[Dict[str, float]],
    calibration_golds: List[str],
    alpha: float = 0.10,
) -> float:
    """
    Computes Split Conformal Prediction threshold q_hat.
    Non-conformity score: s_i = 1 - p_i(y_i).
    q_hat = Quantile(scores, ceil((n + 1) * (1 - alpha)) / n).
    """
    n = len(calibration_probs)
    if n == 0:
        return 1.0

    scores = []
    for probs, gold in zip(calibration_probs, calibration_golds):
        gold_prob = probs.get(gold, 0.0)
        # Non-conformity score is 1 - p(true_class)
        score = 1.0 - gold_prob
        scores.append(score)

    scores = np.sort(np.array(scores, dtype=np.float64))
    # Standard conformal quantile index: ceil((n + 1) * (1 - alpha)) / n
    # Clipped to 1.0 to avoid out-of-bounds
    quantile_level = min(1.0, math.ceil((n + 1) * (1.0 - alpha)) / n)
    # Using method='higher' or standard empirical quantile
    q_hat = float(np.quantile(scores, quantile_level, method="higher"))
    return q_hat


def get_conformal_set(
    probs: Dict[str, float],
    q_hat: float,
) -> List[str]:
    """
    Prediction set C(x) = { y in Y : 1 - p(y) <= q_hat } = { y : p(y) >= 1 - q_hat }.
    If the set is empty (e.g. extremely strict threshold), fallback to argmax.
    """
    tau = max(0.0, 1.0 - q_hat)
    pred_set = [c for c, p in probs.items() if p >= tau]
    if not pred_set and probs:
        # Fallback to top-1 if threshold excludes everything
        top_cand = max(probs.items(), key=lambda kv: kv[1])[0]
        pred_set = [top_cand]
    return sorted(pred_set)


def get_credible_set(
    probs: Dict[str, float],
    mass_target: float = 0.90,
) -> List[str]:
    """
    Naive Credible Mass Set: Sort candidates by probability descending,
    accumulate until cumulative mass >= mass_target.
    This does NOT provide distribution-free finite-sample coverage guarantees.
    """
    sorted_cands = sorted(probs.items(), key=lambda kv: kv[1], reverse=True)
    accum = 0.0
    pred_set = []
    for cand, p in sorted_cands:
        pred_set.append(cand)
        accum += p
        if accum >= mass_target:
            break
    return sorted(pred_set)


def wilson_score_interval(
    successes: int,
    total: int,
    confidence: float = 0.95,
) -> Tuple[float, float]:
    """
    Computes the Wilson score interval for a binomial proportion.
    """
    if total == 0:
        return (0.0, 0.0)

    # For 95% confidence, z ~= 1.95996
    z = 1.959963984540054
    if confidence == 0.90:
        z = 1.6448536269514722
    elif confidence == 0.99:
        z = 2.5758293035489004

    p = successes / total
    denom = 1.0 + (z**2) / total
    center = (p + (z**2) / (2.0 * total)) / denom
    half_width = (z * math.sqrt((p * (1.0 - p) / total) + ((z**2) / (4.0 * (total**2))))) / denom

    lower = max(0.0, center - half_width)
    upper = min(1.0, center + half_width)
    return (float(lower), float(upper))


def compute_ece(
    confidences: Sequence[float],
    correctness: Sequence[bool],
    n_bins: int = 10,
) -> float:
    """
    Expected Calibration Error with equal-width confidence bins in [0, 1].
    ECE = sum_{b} (|B_b| / N) * |acc(B_b) - conf(B_b)|
    """
    if not confidences or len(confidences) != len(correctness):
        return 0.0

    n = len(confidences)
    bin_boundaries = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0

    for i in range(n_bins):
        low, high = bin_boundaries[i], bin_boundaries[i + 1]
        if i == n_bins - 1:
            indices = [j for j, c in enumerate(confidences) if low <= c <= high]
        else:
            indices = [j for j, c in enumerate(confidences) if low <= c < high]

        if indices:
            bin_acc = sum(1.0 for j in indices if correctness[j]) / len(indices)
            bin_conf = sum(confidences[j] for j in indices) / len(indices)
            ece += (len(indices) / n) * abs(bin_acc - bin_conf)

    return float(ece)


def compute_brier_score(
    prob_dicts: Sequence[Dict[str, float]],
    gold_labels: Sequence[str],
) -> float:
    """
    Multi-class Brier score: mean of sum_{c} (p_c - 1(y=c))^2
    """
    if not prob_dicts or len(prob_dicts) != len(gold_labels):
        return 0.0

    total_sq_err = 0.0
    for probs, gold in zip(prob_dicts, gold_labels):
        all_cands = set(probs.keys())
        all_cands.add(gold)
        sq_err = 0.0
        for c in all_cands:
            p = probs.get(c, 0.0)
            target = 1.0 if c == gold else 0.0
            sq_err += (p - target) ** 2
        total_sq_err += sq_err

    return float(total_sq_err / len(prob_dicts))


def paired_bootstrap_difference_ci(
    scores_a: Sequence[float],
    scores_b: Sequence[float],
    n_bootstraps: int = 5000,
    confidence: float = 0.95,
    seed: int = 42,
) -> Tuple[float, float, float]:
    """
    Computes paired bootstrap difference: mean(scores_a - scores_b).
    Returns (observed_diff, ci_lower, ci_upper).
    """
    if len(scores_a) != len(scores_b) or len(scores_a) == 0:
        return (0.0, 0.0, 0.0)

    arr_a = np.array(scores_a, dtype=np.float64)
    arr_b = np.array(scores_b, dtype=np.float64)
    diffs = arr_a - arr_b
    observed_diff = float(np.mean(diffs))

    rng = np.random.default_rng(seed)
    n = len(diffs)
    boot_diffs = []
    for _ in range(n_bootstraps):
        sample_idx = rng.integers(0, n, size=n)
        boot_diffs.append(np.mean(diffs[sample_idx]))

    alpha = 1.0 - confidence
    ci_lower = float(np.percentile(boot_diffs, 100.0 * (alpha / 2.0)))
    ci_upper = float(np.percentile(boot_diffs, 100.0 * (1.0 - alpha / 2.0)))

    return (observed_diff, ci_lower, ci_upper)


def compute_latency_summary(latencies_ms: Sequence[float]) -> Dict[str, float]:
    """Computes summary percentiles and stats for latency in milliseconds."""
    if not latencies_ms:
        return {"p50": 0.0, "p90": 0.0, "p95": 0.0, "p99": 0.0, "mean": 0.0, "min": 0.0, "max": 0.0}

    arr = np.array(latencies_ms, dtype=np.float64)
    return {
        "p50": float(np.percentile(arr, 50)),
        "p90": float(np.percentile(arr, 90)),
        "p95": float(np.percentile(arr, 95)),
        "p99": float(np.percentile(arr, 99)),
        "mean": float(np.mean(arr)),
        "min": float(np.min(arr)),
        "max": float(np.max(arr)),
    }

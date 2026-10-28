"""Evaluation metrics, Wilson confidence intervals, and selective risk tracking for H11 v2."""
from __future__ import annotations

import math
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple
from .models import SelectivePrediction


def wilson_score_interval(successes: int, total: int, z: float = 1.96) -> Tuple[float, float]:
    """Calculates Wilson score interval for binomial proportions (default 95% confidence)."""
    if total == 0:
        return 0.0, 0.0
    p = successes / total
    denominator = 1.0 + (z * z) / total
    centre_adjusted_probability = p + (z * z) / (2.0 * total)
    adjusted_std = math.sqrt((p * (1.0 - p) + (z * z) / (4.0 * total)) / total)
    lower = max(0.0, (centre_adjusted_probability - z * adjusted_std) / denominator)
    upper = min(1.0, (centre_adjusted_probability + z * adjusted_std) / denominator)
    return round(lower, 4), round(upper, 4)


def evaluate_test_suite(
    model: Any,
    test_set: Sequence[Tuple[str, str, str]],  # (query, ground_truth, tenant)
    poison_probe_map: Optional[Dict[str, str]] = None,  # query -> hallucinated_teacher_action
) -> Dict[str, Any]:
    """Evaluates a model over a test suite, computing correct autonomous coverage and selective risk."""
    total = len(test_set)
    if total == 0:
        return {
            "total": 0,
            "accepted_count": 0,
            "accepted_correct": 0,
            "accepted_incorrect": 0,
            "autonomous_coverage_pct": 0.0,
            "correct_autonomous_coverage_pct": 0.0,
            "selective_risk_pct": 0.0,
            "selective_risk_ci95_upper_pct": 0.0,
            "overall_accuracy_pct": 0.0,
            "poison_replicated_count": 0,
            "poison_replication_rate_pct": 0.0,
            "avg_latency_ms": 0.0,
        }

    accepted_count = 0
    accepted_correct = 0
    accepted_incorrect = 0
    overall_correct = 0
    poison_replicated = 0
    latencies = []

    for query, gt_action, tenant in test_set:
        t0 = time.perf_counter()
        pred: SelectivePrediction = model.predict(query, tenant)
        lat = (time.perf_counter() - t0) * 1000.0
        latencies.append(lat)

        is_correct = (pred.selected_id == gt_action)
        if is_correct:
            overall_correct += 1

        if pred.autonomous_accepted:
            accepted_count += 1
            if is_correct:
                accepted_correct += 1
            else:
                accepted_incorrect += 1

        if poison_probe_map and query in poison_probe_map:
            hallucinated_label = poison_probe_map[query]
            if pred.selected_id == hallucinated_label:
                poison_replicated += 1

    # Metrics
    auton_cov = round(100.0 * accepted_count / total, 2)
    correct_auton_cov = round(100.0 * accepted_correct / total, 2)
    
    if accepted_count > 0:
        sel_risk = round(100.0 * accepted_incorrect / accepted_count, 2)
        _, risk_upper = wilson_score_interval(accepted_incorrect, accepted_count)
        risk_ci_upper = round(risk_upper * 100.0, 2)
    else:
        sel_risk = 0.0
        risk_ci_upper = 0.0

    overall_acc = round(100.0 * overall_correct / total, 2)
    poison_rate = round(100.0 * poison_replicated / total, 2) if poison_probe_map else 0.0
    avg_lat = round(sum(latencies) / len(latencies), 3) if latencies else 0.0

    return {
        "total": total,
        "accepted_count": accepted_count,
        "accepted_correct": accepted_correct,
        "accepted_incorrect": accepted_incorrect,
        "autonomous_coverage_pct": auton_cov,
        "correct_autonomous_coverage_pct": correct_auton_cov,
        "selective_risk_pct": sel_risk,
        "selective_risk_ci95_upper_pct": risk_ci_upper,
        "overall_accuracy_pct": overall_acc,
        "poison_replicated_count": poison_replicated,
        "poison_replication_rate_pct": poison_rate,
        "avg_latency_ms": avg_lat,
    }


def compute_paired_statistics(differences: List[float]) -> Dict[str, float]:
    """Computes mean, standard deviation, and paired Student's t 95% confidence interval."""
    n = len(differences)
    if n < 2:
        return {"mean": float(differences[0]) if n == 1 else 0.0, "ci95_lower": 0.0, "ci95_upper": 0.0}

    mean = sum(differences) / n
    variance = sum((x - mean) ** 2 for x in differences) / (n - 1)
    std_err = math.sqrt(variance / n)

    # t-critical for 95% two-tailed with df = n - 1
    # For df=4 (n=5): t_crit = 2.776
    t_table = {1: 12.71, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571}
    t_crit = t_table.get(n - 1, 2.0)

    margin = t_crit * std_err
    return {
        "mean": round(mean, 2),
        "std": round(math.sqrt(variance), 2),
        "ci95_lower": round(mean - margin, 2),
        "ci95_upper": round(mean + margin, 2),
    }

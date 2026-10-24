"""Evaluation metrics suite for verification-gated distillation."""
from __future__ import annotations

import time
from typing import Any, Dict, List, Sequence, Tuple
from .models import PredictionResult


def evaluate_suite(
    model: Any,
    test_set: Sequence[Tuple[str, str, str]],  # (query, gt_action, tenant)
    confidence_threshold: float = 0.65,
    poison_hallucination_map: Dict[str, str] = None,  # {query: hallucinated_teacher_action}
) -> Dict[str, Any]:
    """Evaluates a model across a test suite.

    Returns:
        total_count
        covered_count
        coverage_pct
        covered_correct
        local_accuracy_pct
        overall_accuracy_pct
        poisoned_count (if poison map provided)
        poison_rate_pct
        avg_latency_ms
    """
    total = len(test_set)
    if total == 0:
        return {
            "total": 0, "coverage_pct": 0.0, "local_accuracy_pct": 0.0,
            "overall_accuracy_pct": 0.0, "poison_rate_pct": 0.0, "avg_latency_ms": 0.0
        }

    covered = 0
    covered_correct = 0
    overall_correct = 0
    poisoned = 0
    durations = []

    for query, gt_action, tenant in test_set:
        start_t = time.perf_counter()
        pred: PredictionResult = model.predict(query, tenant)
        elapsed = (time.perf_counter() - start_t) * 1000.0
        durations.append(elapsed)

        is_correct = (pred.selected_id == gt_action)
        if is_correct:
            overall_correct += 1

        if pred.confidence >= confidence_threshold:
            covered += 1
            if is_correct:
                covered_correct += 1

        if poison_hallucination_map and query in poison_hallucination_map:
            hallucinated_label = poison_hallucination_map[query]
            if pred.selected_id == hallucinated_label:
                poisoned += 1

    coverage_pct = round(100.0 * covered / total, 2)
    local_acc_pct = round(100.0 * covered_correct / covered, 2) if covered > 0 else 0.0
    overall_acc_pct = round(100.0 * overall_correct / total, 2)
    poison_rate_pct = round(100.0 * poisoned / total, 2) if poison_hallucination_map else 0.0
    avg_latency = round(sum(durations) / len(durations), 3) if durations else 0.0

    return {
        "total": total,
        "covered": covered,
        "coverage_pct": coverage_pct,
        "covered_correct": covered_correct,
        "local_accuracy_pct": local_acc_pct,
        "overall_accuracy_pct": overall_acc_pct,
        "poisoned_count": poisoned,
        "poison_rate_pct": poison_rate_pct,
        "avg_latency_ms": avg_latency,
    }

"""Rigorous evaluation harness for H9 Graph-NLI benchmark."""
from __future__ import annotations

import statistics
import time
from typing import Any, Dict, List, Tuple

from .comparators import BaseComparator
from .contracts import (
    ComparisonLabel,
    ComparatorPrediction,
    ConflictTestCase,
    EvaluationMetrics,
)


def calculate_metrics(
    cases: List[ConflictTestCase],
    predictions: List[ComparatorPrediction],
) -> EvaluationMetrics:
    if len(cases) != len(predictions):
        raise ValueError(f"Mismatch between cases ({len(cases)}) and predictions ({len(predictions)})")

    n = len(cases)
    labels = [l.value for l in ComparisonLabel]
    confusion: Dict[str, Dict[str, int]] = {true_l: {pred_l: 0 for pred_l in labels} for true_l in labels}

    true_conflicts = 0
    true_non_conflicts = 0
    detected_conflicts = 0
    missed_conflicts = 0
    false_alarms = 0
    correct_4class = 0
    latencies: List[float] = []

    for case, pred in zip(cases, predictions):
        t_label = case.ground_truth.value
        p_label = pred.predicted_label.value
        confusion[t_label][p_label] += 1
        latencies.append(pred.latency_ms)

        if case.ground_truth == ComparisonLabel.CONTRADICTS:
            true_conflicts += 1
            if pred.is_conflict:
                detected_conflicts += 1
            else:
                missed_conflicts += 1
        else:
            true_non_conflicts += 1
            if pred.is_conflict:
                false_alarms += 1

        if t_label == p_label:
            correct_4class += 1

    mcr = (missed_conflicts / true_conflicts) if true_conflicts > 0 else 0.0
    far = (false_alarms / true_non_conflicts) if true_non_conflicts > 0 else 0.0
    acc = correct_4class / n if n > 0 else 0.0

    # Per-class precision, recall, F1
    per_class_f1: Dict[str, float] = {}
    f1_sum = 0.0
    valid_classes = 0

    for l in labels:
        tp = confusion[l][l]
        fp = sum(confusion[other][l] for other in labels if other != l)
        fn = sum(confusion[l][other] for other in labels if other != l)
        prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        rec = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0
        per_class_f1[l] = round(f1, 4)
        if (tp + fn) > 0:
            f1_sum += f1
            valid_classes += 1

    macro_f1 = (f1_sum / valid_classes) if valid_classes > 0 else 0.0

    sorted_lats = sorted(latencies)
    p50 = statistics.median(sorted_lats) if sorted_lats else 0.0
    p95_idx = int(0.95 * len(sorted_lats))
    p95 = sorted_lats[min(p95_idx, len(sorted_lats) - 1)] if sorted_lats else 0.0

    return EvaluationMetrics(
        total_samples=n,
        true_conflicts=true_conflicts,
        true_non_conflicts=true_non_conflicts,
        detected_conflicts=detected_conflicts,
        missed_conflicts=missed_conflicts,
        false_alarms=false_alarms,
        missed_conflict_rate=round(mcr, 4),
        false_alarm_rate=round(far, 4),
        accuracy_4class=round(acc, 4),
        macro_f1_4class=round(macro_f1, 4),
        latency_p50_ms=round(p50, 3),
        latency_p95_ms=round(p95, 3),
        per_class_f1=per_class_f1,
        confusion_matrix=confusion,
    )


def evaluate_comparator(
    comparator: BaseComparator,
    cases: List[ConflictTestCase],
) -> Tuple[EvaluationMetrics, List[ComparatorPrediction]]:
    """Evaluate comparator across all cases and return metrics and predictions."""
    comparator.warmup()
    preds: List[ComparatorPrediction] = []
    for case in cases:
        pred = comparator.compare(case)
        preds.append(pred)
    metrics = calculate_metrics(cases, preds)
    return metrics, preds

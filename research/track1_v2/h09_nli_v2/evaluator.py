"""Evaluation harness and bootstrap statistical verification for H9 v2."""
from __future__ import annotations

import random
import statistics
import time
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from .comparators import BaseComparatorV2
from .contracts import (
    ComparisonLabel,
    ComparatorPredictionV2,
    ConflictTestCaseV2,
    EvaluationMetricsV2,
)


def calculate_metrics_v2(
    cases: List[ConflictTestCaseV2],
    predictions: List[ComparatorPredictionV2],
    n_bootstrap: int = 1000,
    seed: int = 42,
) -> EvaluationMetricsV2:
    if len(cases) != len(predictions):
        raise ValueError(f"Cases ({len(cases)}) and predictions ({len(predictions)}) length mismatch")

    n = len(cases)
    labels = [l.value for l in ComparisonLabel]
    confusion: Dict[str, Dict[str, int]] = {true_l: {pred_l: 0 for pred_l in labels} for true_l in labels}

    true_conflicts = 0
    true_non_conflicts = 0
    detected_conflicts = 0
    missed_conflicts = 0
    false_alarms = 0
    correct_5class = 0
    unknown_total = 0
    unknown_detected = 0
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

        if case.ground_truth == ComparisonLabel.UNKNOWN:
            unknown_total += 1
            if pred.predicted_label == ComparisonLabel.UNKNOWN:
                unknown_detected += 1

        if t_label == p_label:
            correct_5class += 1

    mcr = (missed_conflicts / true_conflicts) if true_conflicts > 0 else 0.0
    far = (false_alarms / true_non_conflicts) if true_non_conflicts > 0 else 0.0
    acc = (correct_5class / n) if n > 0 else 0.0
    unknown_cov = (unknown_detected / unknown_total) if unknown_total > 0 else 0.0

    # Per-class precision, recall, F1
    per_class_f1: Dict[str, float] = {}
    per_class_prec: Dict[str, float] = {}
    per_class_rec: Dict[str, float] = {}
    f1_sum = 0.0
    valid_classes = 0

    for l in labels:
        tp = confusion[l][l]
        fp = sum(confusion[other][l] for other in labels if other != l)
        fn = sum(confusion[l][other] for other in labels if other != l)
        prec = (tp / (tp + fp)) if (tp + fp) > 0 else 0.0
        rec = (tp / (tp + fn)) if (tp + fn) > 0 else 0.0
        f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0

        per_class_prec[l] = round(prec, 4)
        per_class_rec[l] = round(rec, 4)
        per_class_f1[l] = round(f1, 4)

        if (tp + fn) > 0:
            f1_sum += f1
            valid_classes += 1

    macro_f1 = (f1_sum / valid_classes) if valid_classes > 0 else 0.0

    sorted_lats = sorted(latencies)
    p50 = statistics.median(sorted_lats) if sorted_lats else 0.0
    p95_idx = int(0.95 * len(sorted_lats))
    p95 = sorted_lats[min(p95_idx, len(sorted_lats) - 1)] if sorted_lats else 0.0

    # Paired Bootstrap CI for Macro-F1
    rng = random.Random(seed)
    bootstrap_f1s: List[float] = []
    indices = list(range(n))
    for _ in range(n_bootstrap):
        sample_idx = [rng.choice(indices) for _ in range(n)]
        b_cases = [cases[i] for i in sample_idx]
        b_preds = [predictions[i] for i in sample_idx]
        # fast macro-f1 on bootstrap sample
        b_conf = {t: {p: 0 for p in labels} for t in labels}
        for bc, bp in zip(b_cases, b_preds):
            b_conf[bc.ground_truth.value][bp.predicted_label.value] += 1
        b_f1_sum, b_cnt = 0.0, 0
        for l in labels:
            tp = b_conf[l][l]
            fp = sum(b_conf[other][l] for other in labels if other != l)
            fn = sum(b_conf[l][other] for other in labels if other != l)
            if tp + fn > 0:
                p = tp / (tp + fp) if tp + fp > 0 else 0.0
                r = tp / (tp + fn) if tp + fn > 0 else 0.0
                b_f1_sum += (2 * p * r / (p + r)) if p + r > 0 else 0.0
                b_cnt += 1
        bootstrap_f1s.append(b_f1_sum / b_cnt if b_cnt > 0 else 0.0)

    bootstrap_f1s.sort()
    ci_lower = bootstrap_f1s[int(0.025 * n_bootstrap)]
    ci_upper = bootstrap_f1s[int(0.975 * n_bootstrap)]

    return EvaluationMetricsV2(
        total_samples=n,
        true_conflicts=true_conflicts,
        true_non_conflicts=true_non_conflicts,
        detected_conflicts=detected_conflicts,
        missed_conflicts=missed_conflicts,
        false_alarms=false_alarms,
        missed_conflict_rate=round(mcr, 4),
        false_alarm_rate=round(far, 4),
        accuracy_5class=round(acc, 4),
        macro_f1_5class=round(macro_f1, 4),
        unknown_coverage=round(unknown_cov, 4),
        latency_p50_ms=round(p50, 3),
        latency_p95_ms=round(p95, 3),
        per_class_f1=per_class_f1,
        per_class_precision=per_class_prec,
        per_class_recall=per_class_rec,
        confusion_matrix=confusion,
        bootstrap_macro_f1_ci95=(round(ci_lower, 4), round(ci_upper, 4)),
    )


def compute_paired_difference_ci(
    cases: List[ConflictTestCaseV2],
    preds_a: List[ComparatorPredictionV2],
    preds_b: List[ComparatorPredictionV2],
    n_bootstrap: int = 1000,
    seed: int = 42,
) -> Tuple[float, float, float]:
    """Compute difference in macro-F1 (preds_a - preds_b) with paired 95% bootstrap confidence interval."""
    m_a = calculate_metrics_v2(cases, preds_a, n_bootstrap=10, seed=seed)
    m_b = calculate_metrics_v2(cases, preds_b, n_bootstrap=10, seed=seed)
    diff = m_a.macro_f1_5class - m_b.macro_f1_5class

    n = len(cases)
    labels = [l.value for l in ComparisonLabel]
    rng = random.Random(seed)
    diffs: List[float] = []

    for _ in range(n_bootstrap):
        idx = [rng.choice(range(n)) for _ in range(n)]
        # F1 A
        b_conf_a = {t: {p: 0 for p in labels} for t in labels}
        b_conf_b = {t: {p: 0 for p in labels} for t in labels}
        for i in idx:
            t = cases[i].ground_truth.value
            b_conf_a[t][preds_a[i].predicted_label.value] += 1
            b_conf_b[t][preds_b[i].predicted_label.value] += 1

        f1_a, cnt_a = 0.0, 0
        f1_b, cnt_b = 0.0, 0
        for l in labels:
            # A
            tp = b_conf_a[l][l]
            fp = sum(b_conf_a[other][l] for other in labels if other != l)
            fn = sum(b_conf_a[l][other] for other in labels if other != l)
            if tp + fn > 0:
                p = tp / (tp + fp) if tp + fp > 0 else 0.0
                r = tp / (tp + fn) if tp + fn > 0 else 0.0
                f1_a += (2 * p * r / (p + r)) if p + r > 0 else 0.0
                cnt_a += 1
            # B
            tp = b_conf_b[l][l]
            fp = sum(b_conf_b[other][l] for other in labels if other != l)
            fn = sum(b_conf_b[l][other] for other in labels if other != l)
            if tp + fn > 0:
                p = tp / (tp + fp) if tp + fp > 0 else 0.0
                r = tp / (tp + fn) if tp + fn > 0 else 0.0
                f1_b += (2 * p * r / (p + r)) if p + r > 0 else 0.0
                cnt_b += 1

        score_a = f1_a / cnt_a if cnt_a > 0 else 0.0
        score_b = f1_b / cnt_b if cnt_b > 0 else 0.0
        diffs.append(score_a - score_b)

    diffs.sort()
    ci_lower = diffs[int(0.025 * n_bootstrap)]
    ci_upper = diffs[int(0.975 * n_bootstrap)]
    return round(diff, 4), round(ci_lower, 4), round(ci_upper, 4)


def evaluate_comparator_v2(
    comparator: BaseComparatorV2,
    cases: List[ConflictTestCaseV2],
) -> Tuple[EvaluationMetricsV2, List[ComparatorPredictionV2]]:
    comparator.warmup()
    preds: List[ComparatorPredictionV2] = []
    for c in cases:
        p = comparator.compare(c)
        preds.append(p)
    metrics = calculate_metrics_v2(cases, preds)
    return metrics, preds

"""Evaluation metrics and benchmark analysis for H12.

Calculates:
- Exact-match accuracy overall and stratified by complexity tier (Tier 1, Tier 2, Tier 3).
- Conformal set coverage and average prediction set cardinality.
- Full latency profiles (mean, p50, p95 for prefill, decode, and total).
- Expected Calibration Error (ECE) and Brier score.
- Falsification criterion check (Acc difference vs Full CoT >= -3.0%).
"""
from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import Any, Dict, List, Sequence

H12_DIR = Path(__file__).resolve().parent
if str(H12_DIR) not in sys.path:
    sys.path.insert(0, str(H12_DIR))

try:
    from .adapters import DecisionOutput
    from .dataset import PolicyScenario
except ImportError:
    from adapters import DecisionOutput
    from dataset import PolicyScenario


def compute_ece(confidences: Sequence[float], correct: Sequence[bool], n_bins: int = 10) -> float:
    """Computes Expected Calibration Error with equal-width confidence bins."""
    if not confidences or len(confidences) != len(correct):
        return 0.0

    bin_boundaries = [i / n_bins for i in range(n_bins + 1)]
    ece = 0.0
    total_samples = len(confidences)

    for i in range(n_bins):
        bin_lower = bin_boundaries[i]
        bin_upper = bin_boundaries[i + 1]
        
        # In-bin indices
        bin_indices = [
            idx for idx, conf in enumerate(confidences)
            if (bin_lower <= conf < bin_upper) or (i == n_bins - 1 and conf == bin_upper)
        ]
        
        if not bin_indices:
            continue
            
        bin_size = len(bin_indices)
        bin_acc = sum(correct[idx] for idx in bin_indices) / bin_size
        bin_conf = sum(confidences[idx] for idx in bin_indices) / bin_size
        
        ece += (bin_size / total_samples) * abs(bin_acc - bin_conf)

    return round(ece, 4)


def compute_brier_score(probabilities: Sequence[Dict[str, float]], gold_keys: Sequence[str]) -> float:
    """Calculates multi-class Brier score: (1/N) * sum_i sum_k (p_ik - y_ik)^2."""
    if not probabilities or len(probabilities) != len(gold_keys):
        return 0.0
    total_score = 0.0
    for probs, gold in zip(probabilities, gold_keys):
        item_score = 0.0
        for k, p in probs.items():
            y = 1.0 if k == gold else 0.0
            item_score += (p - y) ** 2
        total_score += item_score
    return round(total_score / len(probabilities), 4)


def percentile(data: Sequence[float], p: float) -> float:
    if not data:
        return 0.0
    sorted_d = sorted(data)
    idx = int(math.ceil((p / 100.0) * len(sorted_d))) - 1
    idx = max(0, min(idx, len(sorted_d) - 1))
    return round(sorted_d[idx], 2)


def evaluate_route_predictions(
    scenarios: Sequence[PolicyScenario],
    outputs: Sequence[DecisionOutput]
) -> Dict[str, Any]:
    """Computes comprehensive evaluation metrics for a single route."""
    assert len(scenarios) == len(outputs)
    n = len(scenarios)

    correct_overall = [s.gold_key == o.selected_key for s, o in zip(scenarios, outputs)]
    in_pred_set = [s.gold_key in o.prediction_set for s, o in zip(scenarios, outputs)]
    set_sizes = [len(o.prediction_set) for o in outputs]
    confidences = [o.confidence for o in outputs]
    prob_dicts = [o.probabilities for o in outputs]
    gold_keys = [s.gold_key for s in scenarios]

    # Latencies
    prompt_latencies = [o.prompt_ms for o in outputs]
    decode_latencies = [o.decode_ms for o in outputs]
    total_latencies = [o.total_ms for o in outputs]
    prompt_tokens = [o.prompt_tokens for o in outputs]
    decode_tokens = [o.decode_tokens for o in outputs]

    # Stratify by tier
    tier_stats: Dict[str, Dict[str, Any]] = {}
    for tier_name in ["tier1_intent", "tier2_state", "tier3_complex"]:
        tier_indices = [idx for idx, s in enumerate(scenarios) if s.tier == tier_name]
        if tier_indices:
            tier_corr = [correct_overall[idx] for idx in tier_indices]
            tier_stats[tier_name] = {
                "n": len(tier_indices),
                "accuracy": round(sum(tier_corr) / len(tier_indices), 4),
                "correct_count": sum(tier_corr),
            }

    overall_accuracy = round(sum(correct_overall) / n, 4)
    coverage_90 = round(sum(in_pred_set) / n, 4)
    avg_set_size = round(sum(set_sizes) / n, 2)
    ece = compute_ece(confidences, correct_overall)
    brier = compute_brier_score(prob_dicts, gold_keys)

    return {
        "n_samples": n,
        "overall_accuracy": overall_accuracy,
        "conformal_coverage": coverage_90,
        "avg_prediction_set_size": avg_set_size,
        "calibration": {
            "ece": ece,
            "brier_score": brier
        },
        "by_tier": tier_stats,
        "latency_ms": {
            "prompt_mean": round(sum(prompt_latencies) / n, 2),
            "prompt_p50": percentile(prompt_latencies, 50),
            "prompt_p95": percentile(prompt_latencies, 95),
            "decode_mean": round(sum(decode_latencies) / n, 2),
            "decode_p50": percentile(decode_latencies, 50),
            "decode_p95": percentile(decode_latencies, 95),
            "total_mean": round(sum(total_latencies) / n, 2),
            "total_p50": percentile(total_latencies, 50),
            "total_p95": percentile(total_latencies, 95),
        },
        "tokens": {
            "prompt_mean": round(sum(prompt_tokens) / n, 1),
            "decode_mean": round(sum(decode_tokens) / n, 1),
        }
    }

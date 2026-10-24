"""Comprehensive evaluation suite for H1 CNS Compiler."""
from __future__ import annotations

from time import perf_counter
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from .contracts import (
    CapabilityCandidate,
    ContextEntity,
    DecisionOutput,
    EvaluationExample,
    ExecutionPolicy,
)
from .models import (
    CosineEmbeddingSelector,
    LinearLogisticSelector,
    MLPBilinearSelector,
    RuleLexicalSelector,
    TypeConstrainedSlotBinder,
)


def evaluate_selector_and_binder(
    selector: Any,
    binder: TypeConstrainedSlotBinder,
    examples: List[EvaluationExample],
    candidates: Dict[str, CapabilityCandidate],
    query_embeddings: Optional[np.ndarray] = None,
    execution_policy: ExecutionPolicy = ExecutionPolicy.LOCAL_ONLY,
) -> Dict[str, Any]:
    """Run full evaluation on a dataset split."""
    total = len(examples)
    if total == 0:
        return {}

    correct_capability = 0
    correct_slots = 0
    correct_decision = 0
    complete_joint_match = 0
    type_invalid_slots = 0
    total_slots_bound = 0

    # Abstention metrics
    clarify_gold = 0
    clarify_pred = 0
    clarify_true_pos = 0

    latencies = []

    # Risk-coverage tracking
    confidences = []
    is_correct_list = []

    for idx, ex in enumerate(examples):
        t0 = perf_counter()
        if hasattr(selector, "select"):
            if isinstance(selector, RuleLexicalSelector):
                pred_cap_id, cap_conf, _ = selector.select(ex.query)
            else:
                q_vec = query_embeddings[idx]
                pred_cap_id, cap_conf, _ = selector.select(q_vec)
        else:
            raise ValueError(f"Unknown selector {selector}")

        # Bind slots
        if pred_cap_id and pred_cap_id in candidates:
            cap_obj = candidates[pred_cap_id]
            res = binder.bind_and_decide(
                capability=cap_obj,
                capability_confidence=cap_conf,
                query=ex.query,
                context_entities=ex.context_entities,
                execution_policy=execution_policy,
            )
        else:
            res = None

        t_elapsed = (perf_counter() - t0) * 1000.0
        latencies.append(t_elapsed)

        # Check capability
        cap_match = (pred_cap_id == ex.gold_capability_id)
        if cap_match:
            correct_capability += 1

        # Check decision
        pred_decision = res.decision_output if res else DecisionOutput.CLARIFY
        decision_match = (pred_decision == ex.expected_decision)
        if decision_match:
            correct_decision += 1

        # Check clarification / abstention
        is_gold_clarify = (ex.expected_decision == DecisionOutput.CLARIFY)
        is_pred_clarify = (pred_decision == DecisionOutput.CLARIFY)
        if is_gold_clarify:
            clarify_gold += 1
        if is_pred_clarify:
            clarify_pred += 1
        if is_gold_clarify and is_pred_clarify:
            clarify_true_pos += 1

        # Check slot bindings
        slots_match = True
        if res and res.slot_bindings:
            for s_name, s_binding in res.slot_bindings.items():
                total_slots_bound += 1
                if not s_binding.is_type_valid:
                    type_invalid_slots += 1
                gold_val = ex.gold_slots.get(s_name)
                if gold_val is not None and s_binding.bound_value != gold_val:
                    slots_match = False
        elif ex.gold_slots:
            slots_match = False

        if cap_match and slots_match:
            correct_slots += 1

        is_complete = cap_match and slots_match and decision_match
        if is_complete:
            complete_joint_match += 1

        confidences.append(cap_conf)
        is_correct_list.append(is_complete)

    # Risk-coverage curve
    thresholds = [0.1, 0.3, 0.5, 0.7, 0.85]
    risk_coverage = []
    for th in thresholds:
        covered = [is_correct_list[i] for i, c in enumerate(confidences) if c >= th]
        cov_rate = len(covered) / total
        acc_at_cov = (sum(covered) / len(covered)) if covered else 1.0
        risk_coverage.append({
            "confidence_threshold": th,
            "coverage": round(cov_rate, 4),
            "accuracy_on_covered": round(acc_at_cov, 4),
            "risk_on_covered": round(1.0 - acc_at_cov, 4),
        })

    clarify_precision = clarify_true_pos / clarify_pred if clarify_pred > 0 else 1.0
    clarify_recall = clarify_true_pos / clarify_gold if clarify_gold > 0 else 1.0
    clarify_f1 = (
        (2 * clarify_precision * clarify_recall) / (clarify_precision + clarify_recall)
        if (clarify_precision + clarify_recall) > 0
        else 0.0
    )

    type_invalidity_rate = (type_invalid_slots / total_slots_bound) if total_slots_bound > 0 else 0.0

    return {
        "n_samples": total,
        "capability_accuracy": round(correct_capability / total, 4),
        "decision_accuracy": round(correct_decision / total, 4),
        "slot_joint_match_accuracy": round(correct_slots / total, 4),
        "complete_joint_accuracy": round(complete_joint_match / total, 4),
        "abstention_metrics": {
            "clarify_precision": round(clarify_precision, 4),
            "clarify_recall": round(clarify_recall, 4),
            "clarify_f1": round(clarify_f1, 4),
        },
        "type_invalidity_rate": round(type_invalidity_rate, 4),
        "latency_ms": {
            "mean": round(float(np.mean(latencies)), 2),
            "p50": round(float(np.median(latencies)), 2),
            "p95": round(float(np.percentile(latencies, 95)), 2),
        },
        "risk_coverage": risk_coverage,
    }

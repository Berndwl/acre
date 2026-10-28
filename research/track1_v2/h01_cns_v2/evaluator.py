"""True complete-match evaluator and statistical metrics for H1 v2."""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from .contracts import (
    CapabilityCandidate,
    DecisionOutput,
    EvaluationExample,
    ExecutionPolicy,
)
from .models import (
    ACREChoiceRouteSelector,
    BilinearCandidateSelector,
    CosineEmbeddingSelector,
    LinearLogisticSelector,
    LocalGenerativeSelector,
    MLPSelector,
    RuleLexicalSelector,
    TypeConstrainedSlotBinder,
)


def evaluate_pipeline(
    selector: Any,
    binder: TypeConstrainedSlotBinder,
    examples: List[EvaluationExample],
    candidates: Dict[str, CapabilityCandidate],
    query_embeddings: Optional[np.ndarray] = None,
    embedding_latencies: Optional[List[float]] = None,
    execution_policy: ExecutionPolicy = ExecutionPolicy.LOCAL_ONLY,
    active_candidate_ids: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Run rigorous evaluation across all examples in a split."""
    total = len(examples)
    if total == 0:
        return {}

    correct_cap = 0
    correct_decision = 0
    correct_slots = 0
    complete_task_match = 0

    type_invalid_count = 0
    enum_invalid_count = 0
    total_slots_evaluated = 0

    # Abstention / Clarification
    clarify_gold = 0
    clarify_pred = 0
    clarify_tp = 0

    lat_emb = []
    lat_sel = []
    lat_bin = []
    lat_e2e = []

    confidences = []
    correct_flags = []

    for idx, ex in enumerate(examples):
        t_emb = embedding_latencies[idx] if embedding_latencies is not None else 0.0
        lat_emb.append(t_emb)

        # 1. Run Selector
        if hasattr(selector, "select_and_bind"):
            pred_cap_id, pred_dec_gen, res_gen_args, t_sel = selector.select_and_bind(ex.query, ex.context_entities)
            conf = 1.0 if pred_cap_id else 0.0
        elif isinstance(selector, (CosineEmbeddingSelector, ACREChoiceRouteSelector, BilinearCandidateSelector)):
            q_vec = query_embeddings[idx] if query_embeddings is not None else np.zeros(256, dtype=np.float32)
            pred_cap_id, conf, _, t_sel = selector.select(q_vec, active_candidate_ids=active_candidate_ids)
            res_gen_args = None
            pred_dec_gen = None
        elif isinstance(selector, (LinearLogisticSelector, MLPSelector)):
            q_vec = query_embeddings[idx] if query_embeddings is not None else np.zeros(256, dtype=np.float32)
            pred_cap_id, conf, _, t_sel = selector.select(q_vec)
            res_gen_args = None
            pred_dec_gen = None
        elif hasattr(selector, "select"):
            pred_cap_id, conf, _, t_sel = selector.select(ex.query)
            res_gen_args = None
            pred_dec_gen = None
        else:
            raise ValueError(f"Unknown selector type {type(selector)}")

        lat_sel.append(t_sel)

        # 2. Run Slot Binder / Schema Validation
        if isinstance(selector, LocalGenerativeSelector):
            # Evaluate generative output directly against schema
            t_bin = 0.5
            lat_bin.append(t_bin)
            pred_decision = pred_dec_gen or DecisionOutput.CLARIFY
            slot_bindings = {}
            if pred_cap_id and pred_cap_id in candidates:
                cap_obj = candidates[pred_cap_id]
                for s in cap_obj.slots:
                    val = res_gen_args.get(s.name) if res_gen_args else None
                    is_t_valid = (
                        (s.type == "integer" and isinstance(val, int))
                        or (s.type == "string" and isinstance(val, str))
                        or (val is None and not s.required)
                    )
                    is_e_valid = (not s.allowed_values or str(val) in s.allowed_values) if val is not None else True
                    slot_bindings[s.name] = {
                        "val": val,
                        "type_valid": is_t_valid,
                        "enum_valid": is_e_valid,
                        "is_missing": (val is None and s.required),
                    }
        else:
            if pred_cap_id and pred_cap_id in candidates:
                cap_obj = candidates[pred_cap_id]
                res, t_bin = binder.bind_and_decide(
                    capability=cap_obj,
                    capability_confidence=conf,
                    query=ex.query,
                    context_entities=ex.context_entities,
                    execution_policy=execution_policy,
                )
                lat_bin.append(t_bin)
                pred_decision = res.decision_output
                slot_bindings = res.slot_bindings
            else:
                lat_bin.append(0.0)
                pred_decision = DecisionOutput.CLARIFY
                slot_bindings = {}

        total_e2e = t_emb + t_sel + lat_bin[-1]
        lat_e2e.append(total_e2e)

        # 3. Evaluate criteria
        cap_ok = (pred_cap_id == ex.gold_capability_id)
        if cap_ok:
            correct_cap += 1

        dec_ok = (pred_decision == ex.expected_decision)
        if dec_ok:
            correct_decision += 1

        is_gold_clarify = (ex.expected_decision == DecisionOutput.CLARIFY)
        is_pred_clarify = (pred_decision == DecisionOutput.CLARIFY)
        if is_gold_clarify:
            clarify_gold += 1
        if is_pred_clarify:
            clarify_pred += 1
        if is_gold_clarify and is_pred_clarify:
            clarify_tp += 1

        # Check slots
        slots_ok = True
        if pred_decision == DecisionOutput.EXECUTE:
            if not cap_ok or not slot_bindings:
                slots_ok = False
            else:
                for s_name, g_val in ex.gold_slots.items():
                    total_slots_evaluated += 1
                    b = slot_bindings.get(s_name)
                    if b is None:
                        slots_ok = False
                        continue
                    if isinstance(b, dict):
                        b_val = b["val"]
                        t_val = b["type_valid"]
                        e_val = b["enum_valid"]
                    else:
                        b_val = b.bound_value
                        t_val = b.is_type_valid
                        e_val = b.is_enum_valid

                    if not t_val:
                        type_invalid_count += 1
                    if not e_val:
                        enum_invalid_count += 1

                    if b_val != g_val or not t_val or not e_val:
                        slots_ok = False
        else:
            # If expected decision is CLARIFY or ESCALATE and model matched that decision, slot match is satisfied
            slots_ok = dec_ok

        if cap_ok and slots_ok:
            correct_slots += 1

        is_complete = cap_ok and dec_ok and slots_ok
        if is_complete:
            complete_task_match += 1

        confidences.append(conf)
        correct_flags.append(is_complete)

    # Abstention metrics
    prec_clarify = clarify_tp / clarify_pred if clarify_pred > 0 else 1.0
    rec_clarify = clarify_tp / clarify_gold if clarify_gold > 0 else 1.0
    f1_clarify = (2 * prec_clarify * rec_clarify / (prec_clarify + rec_clarify)) if (prec_clarify + rec_clarify) > 0 else 0.0

    # Coverage-Risk Curve & Calibration at error risk <= 2%
    thresholds = [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.85, 0.9]
    coverage_risk = []
    cov_at_2pct_risk = 0.0

    for th in thresholds:
        covered = [correct_flags[i] for i, c in enumerate(confidences) if c >= th]
        cov = len(covered) / total
        if covered:
            err_rate = 1.0 - (sum(covered) / len(covered))
        else:
            err_rate = 0.0
        coverage_risk.append({
            "threshold": th,
            "coverage": round(cov, 4),
            "selective_risk": round(err_rate, 4),
        })
        if err_rate <= 0.02 and cov > cov_at_2pct_risk:
            cov_at_2pct_risk = cov

    # Latency percentiles
    p50_e2e = float(np.percentile(lat_e2e, 50))
    p95_e2e = float(np.percentile(lat_e2e, 95))
    under_75ms_pct = float(np.mean([1.0 if t < 75.0 else 0.0 for t in lat_e2e]) * 100.0)

    type_inval_rate = (type_invalid_count / total_slots_evaluated) if total_slots_evaluated > 0 else 0.0
    enum_inval_rate = (enum_invalid_count / total_slots_evaluated) if total_slots_evaluated > 0 else 0.0

    return {
        "n_samples": total,
        "capability_accuracy": round(correct_cap / total, 4),
        "decision_accuracy": round(correct_decision / total, 4),
        "slot_joint_match_accuracy": round(correct_slots / total, 4),
        "complete_task_accuracy": round(complete_task_match / total, 4),
        "coverage_at_2pct_risk": round(cov_at_2pct_risk, 4),
        "type_invalidity_rate": round(type_inval_rate, 4),
        "enum_invalidity_rate": round(enum_inval_rate, 4),
        "abstention_metrics": {
            "clarify_precision": round(prec_clarify, 4),
            "clarify_recall": round(rec_clarify, 4),
            "clarify_f1": round(f1_clarify, 4),
        },
        "latency_breakdown_ms": {
            "embedding_mean": round(float(np.mean(lat_emb)), 2),
            "selector_mean": round(float(np.mean(lat_sel)), 2),
            "binder_mean": round(float(np.mean(lat_bin)), 2),
            "e2e_p50": round(p50_e2e, 2),
            "e2e_p95": round(p95_e2e, 2),
            "under_75ms_percentage": round(under_75ms_pct, 1),
        },
        "coverage_risk_curve": coverage_risk,
        "_correct_flags": correct_flags,
    }


def compute_paired_bootstrap_ci(flags_a: List[bool], flags_b: List[bool], n_bootstraps: int = 1000, seed: int = 42) -> Tuple[float, float, float]:
    """Compute paired difference and 95% bootstrap confidence interval."""
    rng = np.random.RandomState(seed)
    n = len(flags_a)
    diffs = np.array(flags_a, dtype=float) - np.array(flags_b, dtype=float)
    mean_diff = float(np.mean(diffs))

    boot_diffs = []
    for _ in range(n_bootstraps):
        idx = rng.randint(0, n, size=n)
        boot_diffs.append(np.mean(diffs[idx]))

    ci_lower = float(np.percentile(boot_diffs, 2.5))
    ci_upper = float(np.percentile(boot_diffs, 97.5))
    return round(mean_diff, 4), round(ci_lower, 4), round(ci_upper, 4)

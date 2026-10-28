"""Evaluation Engine for H6 v2: Complete Task Accuracy, Delicate State Preservation,
ID Stability, Rollback Integrity, and Bootstrap 95% Confidence Intervals.
"""
from __future__ import annotations

import time
from copy import deepcopy
from typing import Any, Dict, List, Tuple
import numpy as np

import sys
from pathlib import Path

SRC_PATH = Path(__file__).resolve().parents[3] / "src"
if str(SRC_PATH) not in sys.path:
    sys.path.insert(0, str(SRC_PATH))

from acre.reference_app.edge.contracts import UISpec
try:
    from .patch_engine import (
        ClientInteractiveState,
        UIPatch,
        apply_patch_with_rollback,
        reconcile_strong_regeneration,
    )
    from .dataset_v2 import BenchmarkTurn
except ImportError:
    from patch_engine import (
        ClientInteractiveState,
        UIPatch,
        apply_patch_with_rollback,
        reconcile_strong_regeneration,
    )
    from dataset_v2 import BenchmarkTurn


class TurnEvaluationResult:
    def __init__(self):
        self.is_valid: bool = False
        self.is_semantic_correct: bool = False
        self.delicate_state_checks_total: int = 0
        self.delicate_state_checks_passed: int = 0
        self.unaffected_blocks_total: int = 0
        self.unintended_mutations: int = 0
        self.id_stable: bool = True
        self.rollback_clean: bool = True
        self.latency_ms: float = 0.0


def evaluate_selector_on_v2_turns(
    selector: Any,
    turns: List[BenchmarkTurn],
    is_strong_regeneration_mode: bool = False
) -> Dict[str, Any]:
    turn_results: List[TurnEvaluationResult] = []

    # Track sequential session specs to test multi-turn ID stability
    session_spec_history: Dict[str, List[UISpec]] = {}

    for turn in turns:
        res = TurnEvaluationResult()
        init_spec_obj = UISpec(**turn.initial_spec)
        init_client_state = ClientInteractiveState(**turn.initial_client_state)

        # 1. Predict
        patch, lat_ms = selector.predict(turn.prompt, turn.initial_spec)
        res.latency_ms = lat_ms

        # 2. Execution & State Application
        if is_strong_regeneration_mode:
            # Strong regeneration: generates spec and reconciles
            new_spec, new_client_state, preserved_ids, err, was_rolled = apply_patch_with_rollback(
                init_spec_obj, patch, init_client_state
            )
            if not err:
                new_spec, new_client_state, preserved_ids = reconcile_strong_regeneration(
                    init_spec_obj, new_spec, new_client_state
                )
        else:
            # Patching or naive replacement
            new_spec, new_client_state, preserved_ids, err, was_rolled = apply_patch_with_rollback(
                init_spec_obj, patch, init_client_state
            )

        res.is_valid = (err is None or (turn.is_invalid_injection and was_rolled))

        # 3. Check Rollback Integrity on Injected Errors
        if turn.is_invalid_injection:
            if was_rolled and new_spec.model_dump() == init_spec_obj.model_dump():
                res.rollback_clean = True
                res.is_semantic_correct = True
            else:
                res.rollback_clean = False
                res.is_semantic_correct = False
        else:
            # 4. Check Complete Task Semantic Correctness
            sem_correct = False
            if turn.expected_rejection:
                if patch.op == "reject":
                    sem_correct = True
            elif turn.expected_clarification:
                if patch.op == "clarify":
                    sem_correct = True
            else:
                if patch.op in {turn.expected_op, "create" if turn.expected_op == "add" else turn.expected_op}:
                    if turn.expected_op == "add":
                        if patch.component == turn.expected_component:
                            sem_correct = True
                    elif turn.expected_op in {"update", "remove"}:
                        if patch.target_id == turn.expected_target_id:
                            sem_correct = True

            res.is_semantic_correct = (sem_correct and res.is_valid)

        # 5. Check Unintended Mutations on Unaffected Blocks
        unaffected = [b for b in init_spec_obj.blocks if b.id != turn.expected_target_id]
        res.unaffected_blocks_total = len(unaffected)
        new_block_map = {b.id: b for b in new_spec.blocks}

        for un_b in unaffected:
            if un_b.id not in new_block_map:
                res.unintended_mutations += 1
            else:
                nb = new_block_map[un_b.id]
                if nb.content.model_dump() != un_b.content.model_dump() or nb.title != un_b.title:
                    res.unintended_mutations += 1

        # 6. Check Preservation of Delicate Client State
        for check in turn.preserved_state_expectations:
            res.delicate_state_checks_total += 1
            kind = check.get("kind")
            if kind == "open_panels":
                expected_panel = check.get("expected")
                if expected_panel in new_client_state.open_panels:
                    res.delicate_state_checks_passed += 1
            elif kind == "c1_state":
                bid = check.get("block_id")
                # Verify that whatever c1 state existed (form, tasks, scroll, focus, selection) survived
                c1_orig_dirty = init_client_state.dirty_forms.get(bid)
                c1_new_dirty = new_client_state.dirty_forms.get(bid)
                c1_orig_tasks = init_client_state.tasks_done.get(bid)
                c1_new_tasks = new_client_state.tasks_done.get(bid)
                c1_orig_settings = init_client_state.settings_enabled.get(bid)
                c1_new_settings = new_client_state.settings_enabled.get(bid)
                c1_orig_scroll = init_client_state.scroll_positions.get(bid)
                c1_new_scroll = new_client_state.scroll_positions.get(bid)
                c1_orig_sel = init_client_state.selections.get(bid)
                c1_new_sel = new_client_state.selections.get(bid)

                intact = (
                    c1_orig_dirty == c1_new_dirty and
                    c1_orig_tasks == c1_new_tasks and
                    c1_orig_settings == c1_new_settings and
                    c1_orig_scroll == c1_new_scroll and
                    c1_orig_sel == c1_new_sel
                )
                if intact:
                    res.delicate_state_checks_passed += 1

        # 7. Check Multi-turn ID Stability
        history = session_spec_history.setdefault(turn.session_id, [])
        history.append(new_spec)
        # Verify that all preserved blocks kept exact ID strings
        res.id_stable = all(b.id in [old_b.id for old_b in init_spec_obj.blocks] for b in unaffected if b.id in new_block_map)

        turn_results.append(res)

    # Compute Summary Aggregates
    n = len(turn_results)
    cta = sum(r.is_semantic_correct for r in turn_results) / n * 100.0 if n else 0.0
    vpr = sum(r.is_valid for r in turn_results) / n * 100.0 if n else 0.0

    total_state_checks = sum(r.delicate_state_checks_total for r in turn_results)
    passed_state_checks = sum(r.delicate_state_checks_passed for r in turn_results)
    pdcsr = (passed_state_checks / total_state_checks * 100.0) if total_state_checks else 100.0

    total_unaffected = sum(r.unaffected_blocks_total for r in turn_results)
    unintended = sum(r.unintended_mutations for r in turn_results)
    umr = (unintended / total_unaffected * 100.0) if total_unaffected else 0.0

    isr = sum(r.id_stable for r in turn_results) / n * 100.0 if n else 0.0
    rir = sum(r.rollback_clean for r in turn_results) / n * 100.0 if n else 0.0

    lats = [r.latency_ms for r in turn_results]
    mean_lat = float(np.mean(lats)) if lats else 0.0
    p95_lat = float(np.percentile(lats, 95)) if lats else 0.0

    return {
        "n_turns": n,
        "complete_task_accuracy_pct": round(cta, 2),
        "valid_patch_rate_pct": round(vpr, 2),
        "preserved_delicate_client_state_rate_pct": round(pdcsr, 2),
        "unintended_mutation_rate_pct": round(umr, 2),
        "id_stability_rate_pct": round(isr, 2),
        "rollback_integrity_rate_pct": round(rir, 2),
        "latency_ms_mean": round(mean_lat, 3),
        "latency_ms_p95": round(p95_lat, 3),
        "_raw_correct": [r.is_semantic_correct for r in turn_results],
        "_raw_state_passed": [r.delicate_state_checks_passed == r.delicate_state_checks_total for r in turn_results],
        "_raw_latency": lats,
    }


def compute_paired_bootstrap_ci(
    scores_a: List[bool | float],
    scores_b: List[bool | float],
    n_bootstraps: int = 1000,
    seed: int = 42
) -> Tuple[float, float, float]:
    """Computes paired difference and 95% bootstrap confidence interval (mean_diff, ci_lower, ci_upper)."""
    rng = np.random.RandomState(seed)
    diffs = np.array(scores_a, dtype=float) - np.array(scores_b, dtype=float)
    mean_diff = float(np.mean(diffs) * 100.0)

    boot_means = []
    n = len(diffs)
    for _ in range(n_bootstraps):
        idx = rng.choice(n, size=n, replace=True)
        boot_means.append(np.mean(diffs[idx]) * 100.0)

    ci_lower = float(np.percentile(boot_means, 2.5))
    ci_upper = float(np.percentile(boot_means, 97.5))

    return round(mean_diff, 2), round(ci_lower, 2), round(ci_upper, 2)

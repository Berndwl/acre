"""Comprehensive Benchmark Evaluator for Incremental UI Patches.

Calculates:
- Valid Patch Rate (VPR)
- Semantic Patch Accuracy (SPA)
- Preserved UI State Rate (PUSR)
- Unintended Mutation Rate (UMR / USER)
- Ambiguity Disambiguation Correctness (ADC)
- Unsupported Request Rejection Rate (URR)
- Latency (mean, p95)
"""
from __future__ import annotations

import time
from typing import Any, Dict, List, Tuple
import numpy as np

try:
    from .patch_protocol import UIPatch, UserInteractionState, apply_patch_to_spec
    from .dataset import BenchmarkEpisode
except ImportError:
    from patch_protocol import UIPatch, UserInteractionState, apply_patch_to_spec
    from dataset import BenchmarkEpisode
import sys
from pathlib import Path

SRC_PATH = Path(__file__).resolve().parents[3] / "src"
if str(SRC_PATH) not in sys.path:
    sys.path.insert(0, str(SRC_PATH))

from acre.reference_app.edge.contracts import UISpec


class BenchmarkMetrics:
    def __init__(self):
        self.total: int = 0
        self.valid_count: int = 0
        self.semantic_correct_count: int = 0
        self.unintended_mutation_count: int = 0
        self.total_unaffected_blocks: int = 0
        self.state_checks_total: int = 0
        self.state_checks_passed: int = 0
        self.ambig_episodes: int = 0
        self.ambig_correct: int = 0
        self.unsup_episodes: int = 0
        self.unsup_correct: int = 0
        self.latencies_ms: List[float] = []

    def compute(self) -> Dict[str, Any]:
        vpr = (self.valid_count / self.total * 100.0) if self.total else 0.0
        spa = (self.semantic_correct_count / self.total * 100.0) if self.total else 0.0
        pusr = (self.state_checks_passed / self.state_checks_total * 100.0) if self.state_checks_total else 100.0
        umr = (self.unintended_mutation_count / self.total_unaffected_blocks * 100.0) if self.total_unaffected_blocks else 0.0
        adc = (self.ambig_correct / self.ambig_episodes * 100.0) if self.ambig_episodes else 100.0
        urr = (self.unsup_correct / self.unsup_episodes * 100.0) if self.unsup_episodes else 100.0
        mean_lat = float(np.mean(self.latencies_ms)) if self.latencies_ms else 0.0
        p95_lat = float(np.percentile(self.latencies_ms, 95)) if self.latencies_ms else 0.0

        return {
            "n_episodes": self.total,
            "valid_patch_rate_pct": round(vpr, 2),
            "semantic_patch_accuracy_pct": round(spa, 2),
            "preserved_ui_state_rate_pct": round(pusr, 2),
            "unintended_mutation_rate_pct": round(umr, 2),
            "disambiguation_correctness_pct": round(adc, 2),
            "unsupported_rejection_rate_pct": round(urr, 2),
            "latency_ms_mean": round(mean_lat, 3),
            "latency_ms_p95": round(p95_lat, 3),
        }


def evaluate_selector_on_episodes(selector: Any, episodes: List[BenchmarkEpisode]) -> Dict[str, Any]:
    metrics = BenchmarkMetrics()

    for ep in episodes:
        metrics.total += 1
        spec_dict = ep.initial_spec
        init_spec = UISpec(**spec_dict)
        init_user_state = UserInteractionState(**ep.initial_user_state) if ep.initial_user_state else UserInteractionState()

        # Predict patch
        patch, lat_ms = selector.predict(ep.prompt, spec_dict)
        metrics.latencies_ms.append(lat_ms)

        # 1. Check validity of patch application
        new_spec, new_user_state, preserved_ids, err = apply_patch_to_spec(init_spec, patch, init_user_state)
        is_valid = (err is None)
        if is_valid:
            metrics.valid_count += 1

        # 2. Check semantic correctness
        sem_correct = False
        if ep.expected_rejection:
            metrics.unsup_episodes += 1
            if patch.op == "reject":
                sem_correct = True
                metrics.unsup_correct += 1
        elif ep.expected_clarification:
            metrics.ambig_episodes += 1
            if patch.op == "clarify":
                sem_correct = True
                metrics.ambig_correct += 1
        else:
            if patch.op == ep.expected_op:
                if ep.scenario_type in {"update_single", "update_disambiguated", "remove"}:
                    if patch.target_id == ep.expected_target_id:
                        sem_correct = True
                else:
                    # add / create
                    if patch.component == ep.expected_component:
                        sem_correct = True

            if ep.scenario_type == "update_disambiguated":
                metrics.ambig_episodes += 1
                if sem_correct:
                    metrics.ambig_correct += 1

        if sem_correct and is_valid:
            metrics.semantic_correct_count += 1

        # 3. Check unintended mutations on unaffected blocks
        unaffected_initial = [b for b in init_spec.blocks if b.id != ep.expected_target_id]
        metrics.total_unaffected_blocks += len(unaffected_initial)
        
        # Check if any unaffected block was lost or mutated
        new_block_map = {b.id: b for b in new_spec.blocks}
        for un_b in unaffected_initial:
            if un_b.id not in new_block_map:
                # Unaffected block was dropped!
                metrics.unintended_mutation_count += 1
            else:
                nb = new_block_map[un_b.id]
                if nb.content.model_dump() != un_b.content.model_dump() or nb.title != un_b.title:
                    metrics.unintended_mutation_count += 1

        # 4. Check UI user state preservation
        for check in ep.preserved_state_checks:
            metrics.state_checks_total += 1
            bid = check["block_id"]
            key = check["key"]
            expected_val = check["expected"]
            actual_val = new_user_state.state_by_block.get(bid, {}).get(key)
            if actual_val == expected_val:
                metrics.state_checks_passed += 1

    return metrics.compute()

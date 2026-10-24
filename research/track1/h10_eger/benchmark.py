"""Comprehensive benchmarking suite for H10 Active Clarification selectors."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Tuple

import numpy as np

from .contracts import ClarificationTask, ResolutionStatus, SimulationResult
from .dataset_generator import generate_task_dataset, split_dataset
from .oracle import (
    AdversarialInconsistentUserOracle,
    NoisyUserOracle,
    UserOracle,
)
from .selectors import (
    AblationNoConstraintsSelector,
    AblationNoDependenciesSelector,
    BaseQuestionSelector,
    CostAwareEGERSelector,
    EGERCalibratedSelector,
    EGERSelector,
    FixedOrderSelector,
    MostUncertainSelector,
    SymbolicCoverageSelector,
)
from .simulator import ClarificationSimulator


def compute_ci95(values: List[float]) -> Tuple[float, float, float]:
    """Returns mean, lower 95% CI, upper 95% CI."""
    if not values:
        return 0.0, 0.0, 0.0
    arr = np.array(values, dtype=np.float64)
    mean = float(np.mean(arr))
    if len(arr) < 2:
        return mean, mean, mean
    std_err = float(np.std(arr, ddof=1) / math.sqrt(len(arr)))
    ci_margin = 1.96 * std_err
    return round(mean, 4), round(mean - ci_margin, 4), round(mean + ci_margin, 4)


class BenchmarkHarness:
    def __init__(self, max_turns: int = 5):
        self.simulator = ClarificationSimulator(max_turns=max_turns)
        form_layout_order = [
            "vendor",
            "store_id",
            "jurisdiction",
            "fiscal_year",
            "vendor_vat",
            "tax_regime",
            "iban",
            "payment_method",
            "terminal_id",
            "renewal_terms",
            "filing_code",
            "doc_type",
        ]
        self.selectors: Dict[str, BaseQuestionSelector] = {
            "FixedOrder_FormLayout": FixedOrderSelector(static_order=form_layout_order),
            "FixedOrder_Alphabetical": FixedOrderSelector(),
            "MostUncertain": MostUncertainSelector(),
            "SymbolicCoverage_GBS": SymbolicCoverageSelector(),
            "EGER_Uniform": EGERSelector(use_calibrated=False, name="EGER_Uniform"),
            "EGER_Calibrated": EGERSelector(use_calibrated=True, name="EGER_Calibrated"),
            "CostAware_VoI": CostAwareEGERSelector(use_calibrated=True),
            "Ablation_NoDependencies": AblationNoDependenciesSelector(),
            "Ablation_NoConstraints": AblationNoConstraintsSelector(),
        }


    def evaluate_selector_on_tasks(
        self,
        selector: BaseQuestionSelector,
        tasks: List[ClarificationTask],
        oracle_cls: type = UserOracle,
        **oracle_kwargs: Any,
    ) -> List[SimulationResult]:
        results = []
        for task in tasks:
            oracle = oracle_cls(task, **oracle_kwargs)
            res = self.simulator.run_task(task, selector, oracle)
            results.append(res)
        return results

    def aggregate_metrics(
        self, results: List[SimulationResult]
    ) -> Dict[str, Any]:
        n = len(results)
        if n == 0:
            return {}

        turns_resolved = [r.turns for r in results if r.status == ResolutionStatus.RESOLVED]
        costs_resolved = [r.total_cost for r in results if r.status == ResolutionStatus.RESOLVED]
        
        all_turns = [r.turns for r in results]
        all_costs = [r.total_cost for r in results]
        all_irrelevant = [r.irrelevant_questions for r in results]
        all_redundant = [r.redundant_questions for r in results]

        mean_turns, ci_low_turns, ci_high_turns = compute_ci95(all_turns)
        mean_cost, ci_low_cost, ci_high_cost = compute_ci95(all_costs)
        mean_irrelevant, _, _ = compute_ci95(all_irrelevant)
        mean_redundant, _, _ = compute_ci95(all_redundant)

        resolved_count = sum(1 for r in results if r.status == ResolutionStatus.RESOLVED)
        correct_count = sum(1 for r in results if r.is_correct)
        premature_count = sum(1 for r in results if r.status == ResolutionStatus.PREMATURE_EXECUTION)
        abstained_count = sum(1 for r in results if r.status == ResolutionStatus.ABSTAINED_INCONSISTENCY)
        budget_exceeded_count = sum(1 for r in results if r.status == ResolutionStatus.BUDGET_EXCEEDED)

        return {
            "n_tasks": n,
            "resolution_rate": round(resolved_count / n, 4),
            "accuracy_rate": round(correct_count / n, 4),
            "premature_execution_rate": round(premature_count / n, 4),
            "abstained_inconsistency_rate": round(abstained_count / n, 4),
            "budget_exceeded_rate": round(budget_exceeded_count / n, 4),
            "mean_turns": mean_turns,
            "ci95_turns": [ci_low_turns, ci_high_turns],
            "mean_turns_resolved_only": round(float(np.mean(turns_resolved)), 4) if turns_resolved else None,
            "mean_cost": mean_cost,
            "ci95_cost": [ci_low_cost, ci_high_cost],
            "mean_cost_resolved_only": round(float(np.mean(costs_resolved)), 4) if costs_resolved else None,
            "mean_irrelevant_questions": mean_irrelevant,
            "mean_redundant_questions": mean_redundant,
        }

    def run_full_suite(
        self, n_samples: int = 200, seed: int = 42
    ) -> Dict[str, Any]:
        tasks = generate_task_dataset(n_samples=n_samples, seed=seed)
        splits = split_dataset(tasks)
        test_tasks = splits["test"]

        report: Dict[str, Any] = {
            "splits": {k: len(v) for k, v in splits.items()},
            "test_comparisons": {},
            "noisy_comparisons": {},
            "adversarial_ood_comparisons": {},
        }

        # 1. Main test benchmark (Cooperative)
        for name, selector in self.selectors.items():
            res = self.evaluate_selector_on_tasks(selector, test_tasks, UserOracle)
            report["test_comparisons"][name] = self.aggregate_metrics(res)

        # Baseline references for percentage reduction
        fixed_form_turns = report["test_comparisons"]["FixedOrder_FormLayout"]["mean_turns"]
        fixed_alpha_turns = report["test_comparisons"]["FixedOrder_Alphabetical"]["mean_turns"]
        uncert_turns = report["test_comparisons"]["MostUncertain"]["mean_turns"]
        fixed_form_cost = report["test_comparisons"]["FixedOrder_FormLayout"]["mean_cost"]
        uncert_cost = report["test_comparisons"]["MostUncertain"]["mean_cost"]

        for name, metrics in report["test_comparisons"].items():
            turns = metrics["mean_turns"]
            cost = metrics["mean_cost"]
            metrics["turn_reduction_vs_fixed_form_pct"] = round((fixed_form_turns - turns) / fixed_form_turns * 100.0, 2)
            metrics["turn_reduction_vs_fixed_alpha_pct"] = round((fixed_alpha_turns - turns) / fixed_alpha_turns * 100.0, 2)
            metrics["turn_reduction_vs_uncertain_pct"] = round((uncert_turns - turns) / uncert_turns * 100.0, 2)
            metrics["cost_reduction_vs_fixed_form_pct"] = round((fixed_form_cost - cost) / fixed_form_cost * 100.0, 2)
            metrics["cost_reduction_vs_uncertain_pct"] = round((uncert_cost - cost) / uncert_cost * 100.0, 2)


        # 2. Noisy Oracle evaluation (test tasks)
        for name, selector in self.selectors.items():
            res = self.evaluate_selector_on_tasks(
                selector, test_tasks, NoisyUserOracle, unknown_prob=0.15, noise_prob=0.05, seed=seed
            )
            report["noisy_comparisons"][name] = self.aggregate_metrics(res)

        # 3. Adversarial / Inconsistent evaluation
        # Generate 50 adversarial OOD tasks
        adv_tasks = generate_task_dataset(n_samples=50, seed=seed + 999)
        for name, selector in self.selectors.items():
            res = self.evaluate_selector_on_tasks(
                selector, adv_tasks, AdversarialInconsistentUserOracle, contradiction_turn=2
            )
            report["adversarial_ood_comparisons"][name] = self.aggregate_metrics(res)

        return report

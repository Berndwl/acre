"""Benchmark harness for H10 v2 Active Clarification."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Tuple

import numpy as np
from scipy import stats

from .calibrator import CandidateCalibrator
from .contracts import ClarificationTask, ResolutionStatus, SimulationResult
from .dataset_loader import build_grouped_dataset
from .oracle import (
    AdversarialInconsistentUserOracle,
    NoisyUserOracle,
    RefusalUserOracle,
    UserOracle,
)
from .question_selectors import (
    BaseQuestionSelector,
    CostAwareEGERSelector,
    DependencyAwareOrderSelector,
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


def compute_paired_diff(
    base_values: List[float], method_values: List[float]
) -> Dict[str, Any]:
    """Computes paired difference (base - method) with 95% confidence interval and t-test."""
    n = len(base_values)
    if n == 0 or n != len(method_values):
        return {"mean_diff": 0.0, "ci95": [0.0, 0.0], "p_value": 1.0, "pct_reduction": 0.0}

    diffs = np.array(base_values, dtype=np.float64) - np.array(method_values, dtype=np.float64)
    mean_diff = float(np.mean(diffs))
    base_mean = float(np.mean(base_values))

    std_err = float(np.std(diffs, ddof=1) / math.sqrt(n)) if n > 1 else 0.0
    ci_margin = 1.96 * std_err

    pct_red = (mean_diff / base_mean * 100.0) if abs(base_mean) > 1e-6 else 0.0
    if n > 1:
        s = float(np.std(diffs, ddof=1))
        if s > 1e-9:
            p_val = float(stats.ttest_1samp(diffs, 0.0).pvalue)
        elif abs(mean_diff) > 1e-9:
            # Deterministic non-zero difference across all pairs
            p_val = 0.0
        else:
            p_val = 1.0
    else:
        p_val = 1.0

    return {

        "mean_diff": round(mean_diff, 4),
        "ci95": [round(mean_diff - ci_margin, 4), round(mean_diff + ci_margin, 4)],
        "p_value": round(p_val, 6),
        "pct_reduction": round(pct_red, 2),
    }


class BenchmarkHarnessV2:
    def __init__(self, max_turns: int = 5):
        self.simulator = ClarificationSimulator(max_turns=max_turns)
        self.calibrator = CandidateCalibrator()

        form_layout_order = [
            "vendor", "store_id", "jurisdiction", "fiscal_year", "vendor_vat",
            "tax_regime", "iban", "payment_method", "terminal_id", "renewal_terms",
            "filing_code", "doc_type", "product_name", "brand", "price", "availability"
        ]

        self.selectors: Dict[str, BaseQuestionSelector] = {
            "FixedOrder_FormLayout": FixedOrderSelector(static_order=form_layout_order, name="FixedOrder_FormLayout"),
            "FixedOrder_Alphabetical": FixedOrderSelector(name="FixedOrder_Alphabetical"),
            "FixedOrder_DependencyAware": DependencyAwareOrderSelector(),
            "MostUncertain": MostUncertainSelector(use_calibrated=True),
            "SymbolicCoverage_GBS": SymbolicCoverageSelector(),
            "EGER_Uniform": EGERSelector(use_calibrated=False, name="EGER_Uniform"),
            "EGER_LearnedCalibrated": EGERSelector(use_calibrated=True, name="EGER_LearnedCalibrated"),
            "CostAware_VoI": CostAwareEGERSelector(use_calibrated=True),
        }

    def train_calibrator(self, train_tasks: List[ClarificationTask]) -> None:
        self.calibrator.fit(train_tasks)

    def prepare_tasks(self, tasks: List[ClarificationTask], mode: str = "learned_calibrated") -> None:
        for t in tasks:
            self.calibrator.calibrate_task_candidates(t, mode=mode)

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

        turns_resolved = [r.turns for r in results if r.status == ResolutionStatus.RESOLVED and r.is_correct]
        costs_resolved = [r.total_cost for r in results if r.status == ResolutionStatus.RESOLVED and r.is_correct]

        all_turns = [r.turns for r in results]
        all_costs = [r.total_cost for r in results]
        all_irrelevant = [r.irrelevant_questions for r in results]
        all_redundant = [r.redundant_questions for r in results]

        mean_turns, ci_low_turns, ci_high_turns = compute_ci95(all_turns)
        mean_cost, ci_low_cost, ci_high_cost = compute_ci95(all_costs)
        mean_irrel, _, _ = compute_ci95(all_irrelevant)
        mean_redund, _, _ = compute_ci95(all_redundant)

        resolved_count = sum(1 for r in results if r.status == ResolutionStatus.RESOLVED)
        correct_count = sum(1 for r in results if r.is_correct)
        premature_count = sum(1 for r in results if r.status == ResolutionStatus.PREMATURE_EXECUTION)
        abstained_count = sum(1 for r in results if r.status in {ResolutionStatus.ABSTAINED_INCONSISTENCY, ResolutionStatus.ABSTAINED_REFUSAL})
        budget_exceeded_count = sum(1 for r in results if r.status == ResolutionStatus.BUDGET_EXCEEDED)

        accuracy_rate = round(correct_count / n, 4)
        mean_cost_per_correct = round(mean_cost / accuracy_rate, 4) if accuracy_rate > 0.0 else None

        return {
            "n_tasks": n,
            "resolution_rate": round(resolved_count / n, 4),
            "accuracy_rate": accuracy_rate,
            "premature_execution_rate": round(premature_count / n, 4),
            "abstained_inconsistency_rate": round(abstained_count / n, 4),
            "budget_exceeded_rate": round(budget_exceeded_count / n, 4),
            "mean_turns": mean_turns,
            "ci95_turns": [ci_low_turns, ci_high_turns],
            "raw_turns_list": all_turns,
            "mean_turns_resolved_only": round(float(np.mean(turns_resolved)), 4) if turns_resolved else None,
            "mean_cost": mean_cost,
            "ci95_cost": [ci_low_cost, ci_high_cost],
            "raw_cost_list": all_costs,
            "mean_cost_resolved_only": round(float(np.mean(costs_resolved)), 4) if costs_resolved else None,
            "cost_per_correctly_resolved_task": mean_cost_per_correct,
            "mean_irrelevant_questions": mean_irrel,
            "mean_redundant_questions": mean_redund,
        }

    def run_full_evaluation(
        self, n_synthetic: int = 200, seed: int = 42
    ) -> Dict[str, Any]:
        splits, adv_tasks = build_grouped_dataset(n_synthetic=n_synthetic, seed=seed)
        train_tasks = splits["train"]
        test_tasks = splits["test"]

        # Train calibrator on train split
        self.train_calibrator(train_tasks)

        # Prepare candidates with genuinely calibrated probabilities
        self.prepare_tasks(train_tasks, mode="learned_calibrated")
        self.prepare_tasks(test_tasks, mode="learned_calibrated")
        self.prepare_tasks(adv_tasks, mode="learned_calibrated")

        report: Dict[str, Any] = {
            "splits": {k: len(v) for k, v in splits.items()},
            "test_comparisons": {},
            "paired_analysis": {},
            "claims_evaluation": {},
            "noisy_comparisons": {},
            "adversarial_ood_comparisons": {},
            "refusal_comparisons": {},
        }

        # 1. Main test evaluation (Cooperative)
        raw_results: Dict[str, List[SimulationResult]] = {}
        for name, selector in self.selectors.items():
            res = self.evaluate_selector_on_tasks(selector, test_tasks, UserOracle)
            raw_results[name] = res
            report["test_comparisons"][name] = self.aggregate_metrics(res)

        # 2. Paired analysis against Baselines
        dep_aware_costs = report["test_comparisons"]["FixedOrder_DependencyAware"]["raw_cost_list"]
        form_costs = report["test_comparisons"]["FixedOrder_FormLayout"]["raw_cost_list"]
        alpha_costs = report["test_comparisons"]["FixedOrder_Alphabetical"]["raw_cost_list"]
        gbs_costs = report["test_comparisons"]["SymbolicCoverage_GBS"]["raw_cost_list"]

        for name, m in report["test_comparisons"].items():
            c_list = m["raw_cost_list"]
            m["paired_vs_dependency_aware"] = compute_paired_diff(dep_aware_costs, c_list)
            m["paired_vs_form_layout"] = compute_paired_diff(form_costs, c_list)
            m["paired_vs_alphabetical"] = compute_paired_diff(alpha_costs, c_list)
            m["paired_vs_gbs"] = compute_paired_diff(gbs_costs, c_list)

        # 3. Evaluate Claim A and Claim B
        # Best simple baseline between DependencyAware and Alphabetical
        dep_aware_mean_cost = report["test_comparisons"]["FixedOrder_DependencyAware"]["mean_cost"]
        alpha_mean_cost = report["test_comparisons"]["FixedOrder_Alphabetical"]["mean_cost"]
        best_simple_name = "FixedOrder_DependencyAware" if dep_aware_mean_cost <= alpha_mean_cost else "FixedOrder_Alphabetical"
        best_simple_cost = min(dep_aware_mean_cost, alpha_mean_cost)

        voi_cost = report["test_comparisons"]["CostAware_VoI"]["mean_cost"]
        voi_acc = report["test_comparisons"]["CostAware_VoI"]["accuracy_rate"]
        best_simple_acc = report["test_comparisons"][best_simple_name]["accuracy_rate"]

        claim_a_reduction = round((best_simple_cost - voi_cost) / best_simple_cost * 100.0, 2)
        claim_a_acc_diff = round(voi_acc - best_simple_acc, 4)
        claim_a_supported = (claim_a_reduction >= 20.0) and (claim_a_acc_diff >= -0.02)

        # Claim B: EGER_LearnedCalibrated vs SymbolicCoverage_GBS
        gbs_mean_cost = report["test_comparisons"]["SymbolicCoverage_GBS"]["mean_cost"]
        eger_cal_mean_cost = report["test_comparisons"]["EGER_LearnedCalibrated"]["mean_cost"]
        gbs_acc = report["test_comparisons"]["SymbolicCoverage_GBS"]["accuracy_rate"]
        eger_cal_acc = report["test_comparisons"]["EGER_LearnedCalibrated"]["accuracy_rate"]

        claim_b_reduction = round((gbs_mean_cost - eger_cal_mean_cost) / gbs_mean_cost * 100.0, 2)
        claim_b_acc_diff = round(eger_cal_acc - gbs_acc, 4)
        claim_b_supported = (claim_b_reduction >= 10.0) and (claim_b_acc_diff >= -0.01)

        report["claims_evaluation"] = {
            "claim_a": {
                "description": "CostAware_VoI achieves >= 20.0% lower cognitive cost than the best simple baseline with accuracy difference >= -0.02",
                "best_simple_baseline": best_simple_name,
                "best_simple_cost": best_simple_cost,
                "voi_cost": voi_cost,
                "reduction_pct": claim_a_reduction,
                "accuracy_difference": claim_a_acc_diff,
                "supported": claim_a_supported,
            },
            "claim_b": {
                "description": "EGER_LearnedCalibrated achieves >= 10.0% lower cognitive cost than SymbolicCoverage_GBS without quality loss",
                "gbs_cost": gbs_mean_cost,
                "eger_learned_calibrated_cost": eger_cal_mean_cost,
                "reduction_pct": claim_b_reduction,
                "accuracy_difference": claim_b_acc_diff,
                "supported": claim_b_supported,
            },
        }

        # 4. Stress tests (Noisy, Adversarial OOD, Refusal)
        for name in ["FixedOrder_DependencyAware", "SymbolicCoverage_GBS", "EGER_LearnedCalibrated", "CostAware_VoI"]:
            selector = self.selectors[name]
            # Noisy
            res_noisy = self.evaluate_selector_on_tasks(selector, test_tasks, NoisyUserOracle, unknown_prob=0.15, noise_prob=0.05, seed=seed)
            report["noisy_comparisons"][name] = self.aggregate_metrics(res_noisy)

            # Adversarial OOD
            res_adv = self.evaluate_selector_on_tasks(selector, adv_tasks, AdversarialInconsistentUserOracle, contradiction_turn=2)
            report["adversarial_ood_comparisons"][name] = self.aggregate_metrics(res_adv)

            # Refusal
            res_refusal = self.evaluate_selector_on_tasks(selector, test_tasks[:20], RefusalUserOracle)
            report["refusal_comparisons"][name] = self.aggregate_metrics(res_refusal)

        return report

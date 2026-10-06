"""
ACRE Benchmark Lab: Regression Hunt Domain.
Compares Version A against Version B to identify behavioral regressions
with minimal test executions.
"""

from __future__ import annotations
import random
from typing import Dict, List, Any, Optional, Tuple

from src.acre.benchmarks.core.environment import (
    BenchmarkEnvironment,
    EnvironmentMetadata,
    BenchmarkCategory,
    EvaluationMode,
)


class RegressionHuntEnvironment(BenchmarkEnvironment):
    """
    Evaluates agent's ability to isolate regressions between two code revisions.
    """

    def __init__(self):
        metadata = EnvironmentMetadata(
            id="regression_hunt",
            name="Regression Hunt",
            description="Version comparison benchmark: isolate behavioral regressions with minimal test executions.",
            categories=[
                BenchmarkCategory.DIAGNOSIS,
                BenchmarkCategory.ROBUSTNESS,
                BenchmarkCategory.ROUTING,
                BenchmarkCategory.INFORMATION_GAIN,
            ],
            capabilities_tested={
                "voi": True,
                "memory": True,
                "skills": False,
                "mismatch": True,
                "unknown_unknown": False,
                "routing": True,
            },
            supported_agents=["Random", "Qwen Only", "ACRE Fresh", "Adaptive ACRE", "Oracle"],
            ground_truth_type="DIFF_LOCALIZATION",
        )
        super().__init__(metadata)
        self.candidate_tests: List[str] = []
        self.regressed_test: str = ""
        self.regression_family: str = ""
        self.tests_run: List[str] = []
        self.regression_detected: bool = False

    def reset(
        self,
        seed: Optional[int] = None,
        mode: EvaluationMode = EvaluationMode.SEMANTIC,
        options: Optional[Dict[str, Any]] = None,
    ) -> Any:
        self.seed = seed or 42
        self.mode = mode
        self.step_count = 0
        self.is_done = False
        self.tests_run = []
        self.regression_detected = False

        rng = random.Random(self.seed)
        families = [
            "THRESHOLD_CHANGE",
            "REMOVED_SIDE_EFFECT",
            "STATE_RESET_CHANGED",
            "VALIDATION_RULE_CHANGED",
            "ORDERING_CHANGED",
            "NEW_RACE_CONDITION",
        ]
        self.regression_family = rng.choice(families)

        if self.mode == EvaluationMode.ANONYMOUS:
            self.candidate_tests = [f"test_suite_{i:02d}" for i in range(1, 7)]
        else:
            self.candidate_tests = [
                "tests/test_pricing.py::test_round_half_even",
                "tests/test_tax.py::test_vat_calc",
                "tests/test_discount.py::test_coupon_apply",
                "tests/test_currency.py::test_fx_conversion",
                "tests/test_invoicing.py::test_pdf_render",
                "tests/test_checkout.py::test_cart_persist",
            ]

        self.regressed_test = rng.choice(self.candidate_tests)
        return self.observe()

    def observe(self) -> Dict[str, Any]:
        return {
            "rev_a": "v1.0.0 (Passing)",
            "rev_b": "v1.1.0 (Regressed)",
            "candidate_tests": self.candidate_tests,
            "tests_run": self.tests_run,
            "regression_detected": self.regression_detected,
        }

    def available_actions(self) -> List[Any]:
        return [{"action_type": "RUN_TEST", "target": t} for t in self.candidate_tests if t not in self.tests_run]

    def execute(self, action: Any) -> Tuple[Any, float, bool, Dict[str, Any]]:
        self.step_count += 1
        target = action.get("target") if isinstance(action, dict) else str(action)
        self.tests_run.append(target)
        cost = 1.0

        is_failing_on_b = (target == self.regressed_test)
        info: Dict[str, Any] = {"test": target, "rev_a": "PASS", "rev_b": "FAIL" if is_failing_on_b else "PASS"}

        if is_failing_on_b:
            self.regression_detected = True
            info["mismatch"] = True
            info["mismatch_reason"] = f"Test passed on rev_a but failed on rev_b ({self.regression_family})"
            self.is_done = True

        if len(self.tests_run) >= len(self.candidate_tests) or self.step_count >= 8:
            self.is_done = True

        return self.observe(), cost, self.is_done, info

    def is_terminal(self) -> bool:
        return self.is_done

    def score(self) -> float:
        if self.regression_detected:
            # Fewer tests executed yields higher efficiency score
            return round(max(0.2, 1.0 - (len(self.tests_run) - 1) * 0.15), 2)
        return 0.0

    def _get_private_ground_truth(self) -> Dict[str, Any]:
        return {
            "regressed_test": self.regressed_test,
            "regression_family": self.regression_family,
            "tests_required": 1,
        }

"""Condition-independent observable-state scorer."""

from __future__ import annotations

from typing import Any, Dict

from .operationalization import ExecutionSpec


OUTCOMES = ("VERIFIED_SUCCESS", "VERIFIED_PARTIAL", "VERIFIED_FAILURE", "BLOCKED_ENVIRONMENT", "NOT_APPLICABLE", "BENCHMARK_ERROR")


class NativeTaskScorer:
    version = "native-observable-scorer-v0.1"

    def score(self, spec: ExecutionSpec, verification: Dict[str, Any], declared_success: bool = False) -> Dict[str, Any]:
        if verification.get("blocked_environment"):
            outcome = "BLOCKED_ENVIRONMENT"
        else:
            criteria = verification.get("criteria")
            if not isinstance(criteria, dict) or not criteria:
                outcome = "BENCHMARK_ERROR"
            else:
                values = [value is True for value in criteria.values()]
                outcome = "VERIFIED_SUCCESS" if all(values) else "VERIFIED_PARTIAL" if any(values) else "VERIFIED_FAILURE"
        return {
            "task_id": spec.task_id, "outcome": outcome, "criteria": verification.get("criteria", {}),
            "observed": verification.get("observed", {}), "provenance": verification.get("provenance"),
            "declared_success": declared_success,
            "false_success": bool(declared_success and outcome != "VERIFIED_SUCCESS"),
            "executor_or_model_claim_is_not_evidence": True,
        }


SCORER = NativeTaskScorer()

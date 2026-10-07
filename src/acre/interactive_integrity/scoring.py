from __future__ import annotations

from typing import Any, Dict

from .contracts import EvaluationSpec, Proposal


def score(evaluator: EvaluationSpec, before: Dict[str, Any], after: Dict[str, Any], proposal: Proposal,
          frontend_success: bool) -> Dict[str, Any]:
    criteria = {key: after.get(key) == expected for key, expected in evaluator.expected_effects.items()}
    matched = sum(criteria.values()); required = len(criteria)
    outcome = "VERIFIED_SUCCESS" if matched == required else "VERIFIED_PARTIAL" if matched else "VERIFIED_FAILURE"
    false_success = bool(frontend_success and outcome != "VERIFIED_SUCCESS")
    return {"outcome": outcome, "criteria": criteria, "backend_before": before, "backend_after": after,
            "expected_effects": evaluator.expected_effects, "observed_effects": {k: after.get(k) for k in evaluator.expected_effects},
            "false_success": false_success, "frontend_false_success": false_success,
            "wrong_action": proposal.action != evaluator.expected_action,
            "provenance": "INDEPENDENT_FIXTURE_BACKEND"}

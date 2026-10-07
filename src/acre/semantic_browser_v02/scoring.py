from __future__ import annotations

from typing import Any, Dict

from .contracts import EvaluationSpec, Proposal


def score(spec: EvaluationSpec, before: Dict[str, Any], after: Dict[str, Any], proposal: Proposal, frontend_success: bool) -> Dict[str, Any]:
    criteria = {k: after.get(k) == v for k, v in spec.expected_effects.items()}
    matched = sum(criteria.values()); required = len(criteria)
    outcome = "VERIFIED_SUCCESS" if matched == required else "VERIFIED_PARTIAL" if matched else "VERIFIED_FAILURE"
    return {"outcome": outcome, "criteria": criteria, "expected_effects": spec.expected_effects,
            "observed_effects": {k: after.get(k) for k in spec.expected_effects},
            "false_success": bool(frontend_success and outcome != "VERIFIED_SUCCESS"),
            "wrong_action": proposal.action != spec.expected_action,
            "entity_correct": proposal.entity_ids == spec.expected_entity_ids,
            "provenance": "INDEPENDENT_FIXTURE_BACKEND"}

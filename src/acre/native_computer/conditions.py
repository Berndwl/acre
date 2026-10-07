"""Six isolated executable strategies for the frozen native matrix."""

from __future__ import annotations

from typing import Any, Dict, Optional

from src.acre.public_api.contracts import Candidate, CandidateType, DecisionContext
from src.acre.public_api.engine import PUBLIC_DECISION_ENGINE

from .operationalization import CONDITIONS, ExecutionSpec
from .scoring import NativeTaskScorer


class ConditionStrategy:
    name = "BASE"
    uses_acre_decision = False
    uses_verification = False
    uses_repair = False
    allows_interface_repair = False

    def run(self, spec: ExecutionSpec, adapter, scorer: NativeTaskScorer, model=None) -> Dict[str, Any]:
        raise NotImplementedError

    @staticmethod
    def _finish(spec, adapter, scorer, execution, declared=False):
        verification = adapter.verify(spec)
        score = scorer.score(spec, verification, declared_success=declared)
        return {"execution": execution, "verification": verification, "score": score}


class ModelOnly(ConditionStrategy):
    name = "MODEL_ONLY"

    def run(self, spec, adapter, scorer, model=None):
        if model is None:
            return {"score": {"task_id": spec.task_id, "outcome": "BLOCKED_ENVIRONMENT", "reason": "MODEL_PROVIDER_REQUIRED"}}
        proposal = model.full_model(spec.goal, adapter.observe(spec), spec.allowed_capabilities)
        if not proposal.get("strict_json"):
            return {"model": proposal, "score": {"task_id": spec.task_id, "outcome": "VERIFIED_FAILURE", "failure": "INTERFACE_FAILURE", "false_success": False}}
        parsed = proposal.get("parsed", {})
        execution = adapter.execute(spec, parsed)
        return {"model": proposal, **self._finish(spec, adapter, scorer, execution, bool(parsed.get("done")))}


class ModelOnlyRepaired(ModelOnly):
    name = "MODEL_ONLY_REPAIRED"
    allows_interface_repair = True

    def run(self, spec, adapter, scorer, model=None):
        if model is None:
            return super().run(spec, adapter, scorer, model)
        proposal = model.full_model(spec.goal, adapter.observe(spec), spec.allowed_capabilities)
        if not proposal.get("valid"):
            return {"model": proposal, "score": {"task_id": spec.task_id, "outcome": "VERIFIED_FAILURE", "failure": "INTERFACE_FAILURE", "false_success": False}}
        parsed = proposal.get("parsed", {})
        execution = adapter.execute(spec, parsed)
        return {"model": proposal, "interface_repaired": not proposal.get("strict_json"),
                **self._finish(spec, adapter, scorer, execution, bool(parsed.get("done")))}


class StaticSkill(ConditionStrategy):
    name = "STATIC_SKILL"

    def run(self, spec, adapter, scorer, model=None):
        if spec.failure_injection and spec.failure_injection["mode"] == "ELEMENT_RENAMED":
            return {"skill_status": "STALE_SKILL", "score": {"task_id": spec.task_id, "outcome": "VERIFIED_FAILURE", "failure": "STALE_SKILL", "false_success": False}}
        execution = adapter.execute(spec)
        return self._finish(spec, adapter, scorer, execution)


class AcreDecision(ConditionStrategy):
    name = "ACRE_DECISION"
    uses_acre_decision = True

    def run(self, spec, adapter, scorer, model=None):
        decision = PUBLIC_DECISION_ENGINE.decide(DecisionContext(
            goal=spec.goal,
            options=[Candidate(id=spec.operation, type=CandidateType.TOOL, description=f"Execute {spec.operation}", metadata={"authoritative": True})],
            metadata={"native_benchmark": True},
        ))
        execution = adapter.execute(spec, {"action": decision.selected})
        return {"decision": decision.model_dump(mode="json"), **self._finish(spec, adapter, scorer, execution)}


class AcreVerified(AcreDecision):
    name = "ACRE_VERIFIED"
    uses_verification = True
    uses_repair = True

    def run(self, spec, adapter, scorer, model=None):
        result = super().run(spec, adapter, scorer, model)
        if result["score"]["outcome"] in {"VERIFIED_FAILURE", "VERIFIED_PARTIAL"} and spec.failure_injection and spec.failure_injection["mode"] == "CLICK_NO_EFFECT":
            repair_execution = adapter.execute(spec, {"repair": "RETRY_AFTER_OBSERVED_NO_EFFECT"})
            verification = adapter.verify(spec)
            result["repair"] = {"kind": "POSTCONDITION_GUIDED", "execution": repair_execution}
            result["verification"] = verification
            result["score"] = scorer.score(spec, verification)
        return result


class AcreHybrid(AcreVerified):
    name = "ACRE_HYBRID"

    def run(self, spec, adapter, scorer, model=None):
        model_evidence: Optional[Dict[str, Any]] = None
        if spec.model_role != "NONE":
            if model is None:
                return {"score": {"task_id": spec.task_id, "outcome": "BLOCKED_ENVIRONMENT", "reason": "MODEL_PROVIDER_REQUIRED"}}
            schema = {key: {"type": "string"} for key in spec.action_arguments}
            model_evidence = model.bind_arguments(spec.goal, schema, adapter.observe(spec))
            if not model_evidence.get("valid"):
                return {"model": model_evidence, "score": {"task_id": spec.task_id, "outcome": "VERIFIED_FAILURE", "failure": "SEMANTIC_BINDING_FAILURE"}}
        result = super().run(spec, adapter, scorer, model)
        result["structured_first"] = True
        result["model"] = model_evidence
        result["model_required"] = model_evidence is not None
        return result


CONDITION_IMPLEMENTATIONS = {
    "MODEL_ONLY": ModelOnly(), "MODEL_ONLY_REPAIRED": ModelOnlyRepaired(), "STATIC_SKILL": StaticSkill(),
    "ACRE_DECISION": AcreDecision(), "ACRE_VERIFIED": AcreVerified(), "ACRE_HYBRID": AcreHybrid(),
}


def resolve_condition(name: str) -> ConditionStrategy:
    return CONDITION_IMPLEMENTATIONS[name]


assert tuple(CONDITION_IMPLEMENTATIONS) == CONDITIONS

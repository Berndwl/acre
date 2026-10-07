"""Generic verified-action runtime with a controlled observable world adapter."""

from __future__ import annotations

import hashlib
import json
from copy import deepcopy
from threading import RLock
from time import perf_counter
from typing import Any, Dict, Iterable, List, Optional
from uuid import uuid4

from src.acre.capability_lab.contracts import Capability
from src.acre.capability_lab.registry import CAPABILITY_REGISTRY
from src.acre.public_api.engine import PUBLIC_DECISION_ENGINE

from .contracts import ActionStatus, Effect, VerificationPlan, VerifiedAction, utc_now


class ObservableFixtureWorld:
    """A deterministic, controlled system that separates writes from observations."""

    def __init__(self) -> None:
        self.state: Dict[str, Any] = {}
        self.versions: Dict[str, int] = {}
        self.pending: Dict[str, List[Effect]] = {}
        self.idempotency: Dict[str, Dict[str, Any]] = {}
        self.side_effect_counts: Dict[str, int] = {}
        self._lock = RLock()

    def seed(self, values: Dict[str, Any]) -> None:
        with self._lock:
            self.state.update(deepcopy(values))

    def observe(self, keys: Iterable[str], source: str = "fixture.read_back") -> Dict[str, Any]:
        with self._lock:
            return {key: deepcopy(self.state.get(key)) for key in keys}

    def settle(self, action_id: str) -> None:
        with self._lock:
            for effect in self.pending.pop(action_id, []):
                self.state[effect.key] = deepcopy(effect.expected)

    def execute(self, action: VerifiedAction, effects: Optional[List[Effect]] = None) -> Dict[str, Any]:
        scenario = action.metadata.get("scenario", "HAPPY")
        if action.idempotency_supported and action.idempotency_key in self.idempotency:
            return {**deepcopy(self.idempotency[action.idempotency_key]), "deduplicated": True}
        if scenario in {"EXECUTION_REJECTED", "VALIDATION_FAILURE"}:
            return {"accepted": False, "success": False, "error": scenario, "verified": True}
        selected = effects if effects is not None else action.expected_effects
        if scenario in {"EXECUTOR_FALSE_SUCCESS", "OUTCOME_UNKNOWN_NOT_APPLIED"}:
            selected = []
        elif scenario == "PARTIAL_SUCCESS" and selected:
            selected = selected[:-1]
        if scenario == "DELAYED_EFFECT":
            self.pending[action.action_id] = deepcopy(selected)
        else:
            for effect in selected:
                self.state[effect.key] = deepcopy(effect.expected)
                self.side_effect_counts[effect.key] = self.side_effect_counts.get(effect.key, 0) + 1
        result = {
            "accepted": True,
            "success": scenario not in {"OUTCOME_UNKNOWN_APPLIED", "OUTCOME_UNKNOWN_NOT_APPLIED"},
            "response_lost": scenario in {"OUTCOME_UNKNOWN_APPLIED", "OUTCOME_UNKNOWN_NOT_APPLIED", "DUPLICATE_RISK"},
            "reported_verified": scenario == "EXECUTOR_FALSE_SUCCESS",
            "scenario": scenario,
        }
        if action.idempotency_supported and action.idempotency_key:
            self.idempotency[action.idempotency_key] = deepcopy(result)
        return result


class VerifiedActionRuntime:
    version = "verified-action-runtime-v0.1"

    def __init__(self, world: Optional[ObservableFixtureWorld] = None) -> None:
        self.world = world or ObservableFixtureWorld()
        self.actions: Dict[str, VerifiedAction] = {}
        self._lock = RLock()

    @staticmethod
    def _idempotency(decision_id: Optional[str], capability_id: str, arguments: Dict[str, Any]) -> str:
        payload = json.dumps({"decision": decision_id, "capability": capability_id, "arguments": arguments}, sort_keys=True)
        return "idem_" + hashlib.sha256(payload.encode()).hexdigest()[:24]

    @staticmethod
    def _preconditions(capability: Capability, supplied: Optional[List[Dict[str, Any]]]) -> List[Dict[str, Any]]:
        if supplied is not None:
            return deepcopy(supplied)
        return [{"id": key, "key": key, "expected": True, "status": "UNKNOWN"} for key in capability.preconditions]

    @staticmethod
    def _effects(capability: Capability, supplied: Optional[List[Dict[str, Any]]]) -> List[Effect]:
        definitions = supplied if supplied is not None else capability.expected_effects
        if not definitions:
            definitions = [{"key": f"{capability.id}.completed", "expected": True}]
        return [Effect(key=item["key"], expected=item.get("expected", item.get("value", True)), required=item.get("required", True)) for item in definitions]

    def check_preconditions(self, capability: Capability, preconditions: List[Dict[str, Any]], observed_state: Dict[str, Any]) -> Dict[str, Any]:
        self.world.seed(observed_state)
        rows = []
        for item in preconditions:
            key = item.get("key", item["id"])
            actual = self.world.observe([key]).get(key)
            expected = item.get("expected", True)
            status = "SATISFIED" if actual == expected else "UNKNOWN" if actual is None else "UNSATISFIED"
            rows.append({**item, "actual": actual, "status": status})
        missing = [row["id"] for row in rows if row["status"] != "SATISFIED"]
        return {"ready": not missing, "preconditions": rows, "missing": missing}

    def prepare(
        self,
        capability_id: str,
        arguments: Dict[str, Any],
        decision_id: Optional[str] = None,
        goal_id: Optional[str] = None,
        observed_state: Optional[Dict[str, Any]] = None,
        preconditions: Optional[List[Dict[str, Any]]] = None,
        expected_effects: Optional[List[Dict[str, Any]]] = None,
        verification: Optional[Dict[str, Any]] = None,
        idempotency_key: Optional[str] = None,
        authorized: bool = False,
        dry_run: bool = False,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> VerifiedAction:
        capability = CAPABILITY_REGISTRY.get(capability_id)
        if capability is None:
            raise KeyError(capability_id)
        plan_data = {"strategy": "NONE" if capability.side_effect_class == "READ_ONLY" else "READ_BACK", "strength": "NONE" if capability.side_effect_class == "READ_ONLY" else "DIRECT", **capability.verification, **(verification or {})}
        plan = VerificationPlan(**{key: value for key, value in plan_data.items() if key in VerificationPlan.__dataclass_fields__})
        metadata = metadata or {}
        supports_idempotency = bool(metadata["idempotency_supported"]) if "idempotency_supported" in metadata else bool(capability.idempotency.get("supported", False))
        action = VerifiedAction(
            action_id="act_" + uuid4().hex,
            decision_id=decision_id,
            goal_id=goal_id,
            capability_id=capability_id,
            arguments=deepcopy(arguments),
            side_effect_class=capability.side_effect_class,
            preconditions=self._preconditions(capability, preconditions),
            expected_effects=self._effects(capability, expected_effects),
            verification_plan=plan,
            idempotency_key=idempotency_key or self._idempotency(decision_id, capability_id, arguments),
            idempotency_supported=supports_idempotency,
            reversibility=deepcopy(capability.reversibility),
            metadata={**metadata, "dry_run": dry_run},
        )
        action.transition(ActionStatus.PREPARING)
        checked = self.check_preconditions(capability, action.preconditions, observed_state or {})
        action.preconditions = checked["preconditions"]
        if capability.side_effect_class == "HIGH_IMPACT" and not authorized:
            action.transition(ActionStatus.BLOCKED_AUTHORIZATION, "Explicit authorization is required.")
        elif not checked["ready"]:
            action.transition(ActionStatus.BLOCKED_PRECONDITION, "One or more registered preconditions are not satisfied.")
        else:
            action.transition(ActionStatus.READY, "Prepared without execution.")
        with self._lock:
            self.actions[action.action_id] = action
        return action

    def get(self, action_id: str) -> VerifiedAction:
        try:
            return self.actions[action_id]
        except KeyError as exc:
            raise KeyError(action_id) from exc

    def execute(self, action_id: str, authorized: bool = False) -> VerifiedAction:
        action = self.get(action_id)
        if action.metadata.get("dry_run"):
            return action
        if action.status == ActionStatus.BLOCKED_AUTHORIZATION.value and authorized:
            action.transition(ActionStatus.READY, "Authorization supplied.")
        if action.status != ActionStatus.READY.value:
            raise ValueError(f"Action is not READY: {action.status}")
        action.transition(ActionStatus.EXECUTING)
        result = self.world.execute(action)
        action.execution_result = {key: value for key, value in result.items() if key != "verified"}
        action.executed_at = utc_now()
        if result.get("response_lost"):
            action.transition(ActionStatus.EXECUTION_OUTCOME_UNKNOWN, "The request may have executed; verify before retrying.")
        else:
            action.transition(ActionStatus.EXECUTED_UNVERIFIED, "Executor response is not verification evidence.")
        return action

    def verify(self, action_id: str, settle: bool = True) -> VerifiedAction:
        started = perf_counter()
        action = self.get(action_id)
        action.transition(ActionStatus.VERIFYING)
        if settle and action.verification_plan.settling_window_ms > 0:
            action.transition(ActionStatus.WAITING_FOR_EFFECT, "Waiting within the configured settling window.")
            self.world.settle(action.action_id)
        keys = [effect.key for effect in action.expected_effects]
        actual = self.world.observe(keys, "fixture.independent_read")
        action.observation_count += 1
        action.observed_effects = actual
        matched = 0
        required = 0
        for effect in action.expected_effects:
            effect.actual = actual.get(effect.key)
            effect.verified = effect.actual == effect.expected
            effect.verified_by = "fixture.independent_read"
            effect.observed_at = utc_now()
            if effect.required:
                required += 1
                matched += int(effect.verified)
        action.verified_at = utc_now()
        if required == matched:
            action.transition(ActionStatus.VERIFIED_SUCCESS, "All required observable effects match.")
        elif matched:
            action.transition(ActionStatus.VERIFIED_PARTIAL, "Only part of the required state transition is observable.")
        else:
            action.transition(ActionStatus.VERIFIED_FAILURE, "No required observable effect matches.")
        if action.decision_id and PUBLIC_DECISION_ENGINE.has_decision(action.decision_id):
            action.metadata["decision_result"] = PUBLIC_DECISION_ENGINE.record_result(action.decision_id, {
                "status": "SUCCESS" if action.status == ActionStatus.VERIFIED_SUCCESS.value else "FAILURE",
                "observed_effect": deepcopy(actual),
                "provenance": "VERIFIED_CURRENT_RESULT",
                "action_id": action.action_id,
            })
        action.metadata["verification_latency_ms"] = action.metadata.get("verification_latency_ms", 0.0) + (perf_counter() - started) * 1000
        return action

    def repair(self, action_id: str, prepare_only: bool = True) -> Dict[str, Any]:
        action = self.get(action_id)
        if action.repair_count >= int(action.metadata.get("repair_budget", 2)):
            action.transition(ActionStatus.FAILED_REPAIR_BUDGET, "Repair budget exhausted.")
            return {"status": action.status, "next": {"mode": "ABSTAIN"}}
        missing = [effect for effect in action.expected_effects if not effect.verified]
        if not missing:
            return {"status": action.status, "next": {"mode": "NO_ACTION"}}
        signature = hashlib.sha256(json.dumps([(effect.key, effect.actual) for effect in missing], sort_keys=True).encode()).hexdigest()
        if action.repair_history and action.repair_history[-1].get("signature") == signature:
            action.transition(ActionStatus.ABSTAINED, "NO_PROGRESS")
            return {"status": action.status, "cause": "NO_PROGRESS", "next": {"mode": "ABSTAIN"}}
        mode = "CHECK_PRECONDITION" if action.status == ActionStatus.BLOCKED_PRECONDITION.value else "REPAIR_MISSING_EFFECTS" if action.status == ActionStatus.VERIFIED_PARTIAL.value else "VERIFY_BEFORE_RETRY" if action.status == ActionStatus.EXECUTION_OUTCOME_UNKNOWN.value else "RETRY"
        action.repair_count += 1
        action.repair_history.append({"signature": signature, "mode": mode, "effects": [effect.key for effect in missing], "at": utc_now()})
        action.transition(ActionStatus.REPAIR_REQUIRED, f"Repair targets {len(missing)} failed effect(s).")
        if not prepare_only and mode not in {"CHECK_PRECONDITION", "VERIFY_BEFORE_RETRY"}:
            action.transition(ActionStatus.REPAIRING)
            previous = action.metadata.get("scenario")
            previous_key = action.idempotency_key
            action.metadata["scenario"] = "HAPPY"
            # A targeted repair is a new mutation intent and therefore gets a
            # derived key; replaying the original action keeps the original key.
            if action.idempotency_supported and action.idempotency_key:
                action.idempotency_key = f"{action.idempotency_key}:repair:{action.repair_count}"
            action.execution_result = self.world.execute(action, missing)
            action.idempotency_key = previous_key
            action.metadata["scenario"] = previous
            self.verify(action_id)
        return {"status": action.status, "cause": mode, "target_effects": [effect.key for effect in missing], "next": {"mode": mode}, "action": action.to_dict()}

    def rollback(self, action_id: str) -> VerifiedAction:
        action = self.get(action_id)
        if not action.reversibility.get("supported"):
            raise ValueError("Rollback is not registered for this capability")
        for effect in action.expected_effects:
            self.world.state.pop(effect.key, None)
        action.transition(ActionStatus.ROLLED_BACK)
        return action


VERIFIED_ACTION_RUNTIME = VerifiedActionRuntime()

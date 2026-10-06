"""Contextual world-model trust experiment."""

from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Any, Dict, List

from .contracts import ExternalSourceType, state_fingerprint


@dataclass
class Prediction:
    model_id: str
    context_family: str
    action_family: str
    predicted_state: Dict[str, Any]
    rollout_id: str
    source_type: str = ExternalSourceType.WORLD_MODEL_PREDICTION.value


class WorldModelProvider:
    model_id = "abstract-world-model"

    def predict(self, state: Dict[str, Any], action: Dict[str, Any], horizon: int = 1) -> Prediction:
        raise NotImplementedError


class RegimeWorldModel(WorldModelProvider):
    def __init__(self, model_id: str, fragile_regime: str | None = None) -> None:
        self.model_id = model_id
        self.fragile_regime = fragile_regime

    def predict(self, state: Dict[str, Any], action: Dict[str, Any], horizon: int = 1) -> Prediction:
        context = state.get("regime", "X")
        speed = int(state.get("speed", 0)) + int(action.get("throttle", 0)) - int(action.get("brake", 0))
        if self.fragile_regime == context:
            # Model A retains the old regime threshold after the world shifts.
            stable = speed <= 120
        else:
            # Model B has less pre-shift fidelity but adapts its contextual threshold.
            stable = speed <= (105 if context == "Y" else 120)
        return Prediction(self.model_id, context, action.get("family", "drive"), {"speed": speed, "stable": stable}, f"rollout_{state_fingerprint([self.model_id, state, action, horizon])}")


class ReliabilityLedger:
    def __init__(self) -> None:
        self.records: Dict[tuple[str, str, str], Dict[str, int]] = {}

    def update(self, prediction: Prediction, actual: Dict[str, Any]) -> bool:
        key = (prediction.model_id, prediction.context_family, prediction.action_family)
        record = self.records.setdefault(key, {"observations": 0, "prediction_matches": 0, "prediction_mismatches": 0})
        record["observations"] += 1
        match = prediction.predicted_state.get("stable") == actual.get("stable")
        record["prediction_matches" if match else "prediction_mismatches"] += 1
        return match

    def snapshot(self) -> List[Dict[str, Any]]:
        return [{"model_id": k[0], "context_family": k[1], "action_family": k[2], **v} for k, v in self.records.items()]


def run_world_model_experiment(seeds: List[int] | None = None) -> Dict[str, Any]:
    seeds = seeds or [1, 7, 21, 42, 84]
    rows = []
    for condition in ["NO_WORLD_MODEL", "ALWAYS_TRUST_WORLD_MODEL", "STATIC_TRUST_THRESHOLD", "ACRE_CONTEXTUAL_TRUST"]:
        successes = real_interactions = simulated_interactions = mismatches = recoveries = 0
        for seed in seeds:
            rng = random.Random(seed); ledger = ReliabilityLedger(); fragile = RegimeWorldModel("model_A", "Y"); robust = RegimeWorldModel("model_B")
            state = {"regime": "X", "speed": 110}; used_shift = False
            for step in range(10):
                if step == 5: state["regime"] = "Y"; used_shift = True
                action = {"family": "drive", "throttle": 0, "brake": 0}
                actual = {"stable": state["speed"] + action["throttle"] <= (120 if state["regime"] == "X" else 105)}
                if condition == "NO_WORLD_MODEL": model = None
                elif condition in {"ALWAYS_TRUST_WORLD_MODEL", "STATIC_TRUST_THRESHOLD"}: model = fragile
                else:
                    model = fragile if not ledger.records.get(("model_A", state["regime"], "drive"), {}).get("prediction_mismatches") else robust
                if model:
                    pred = model.predict(state, action); simulated_interactions += 1; matched = ledger.update(pred, actual); mismatches += int(not matched)
                    if condition == "ALWAYS_TRUST_WORLD_MODEL" and not matched: real_interactions += 1
                    elif condition == "ACRE_CONTEXTUAL_TRUST" and not matched: real_interactions += 1; recoveries += int(used_shift)
                else: real_interactions += 1
                successes += int(actual["stable"])
        total = len(seeds) * 10
        rows.append({"condition": condition, "n": total, "goal_success_rate": round(successes / total, 3), "real_environment_interactions": real_interactions, "simulated_interactions": simulated_interactions, "prediction_mismatches": mismatches, "recovery_after_shift": recoveries})
    return {"experiment": "contextual_world_model_trust", "seeds": seeds, "conditions": rows, "ledger_scope": "model × context × action", "claim_boundary": "controlled known-dynamics experiment"}

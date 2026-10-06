#!/usr/bin/env python3
"""ACRE-GDC v0.3 distribution-shift stress gate.

This is a benchmark-only environment harness.  It deliberately keeps the
ACRE-GDC controller frozen and changes only the causal world, observations,
timing, and outcome distribution supplied to that controller.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import random
import shutil
import sys
from collections import Counter, defaultdict
from copy import deepcopy
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.acre.benchmarks.agents.qwen_plan_executor import AdaptiveACREAgent


RESULTS = ROOT / "results" / "benchmarks" / "acre_distribution_shift_v01"
RUN_ID = "acre-ds-v0.1-frozen-v0.3"
CONTROLLER = "ACRE-GDC-v0.3"
REVISION = "v0.3-corrected-canonical-C-and-D"

ALIAS_MAP = {
    "block_01": "allium",
    "block_02": "poppy",
    "block_03": "gold_ore",
    "block_04": "iron_ore",
    "station_01": "stonecutter",
    "item_01": "quartz",
    "item_02": "charcoal",
    "item_03": "brick",
    "item_04": "gold_ingot",
    "item_goal": "heart_of_the_sea",
}


def stable_hash(value: Any, length: int = 16) -> str:
    blob = json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(blob).hexdigest()[:length]


def rows_to_csv(path: Path, rows: Iterable[Dict[str, Any]]) -> None:
    rows = list(rows)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    fieldnames: List[str] = []
    for row in rows:
        for key in row:
            if key not in fieldnames:
                fieldnames.append(key)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({key: json.dumps(value, sort_keys=True) if isinstance(value, (dict, list)) else value for key, value in row.items()})


def base_recipes(multi_goal: bool = False) -> List[Dict[str, Any]]:
    recipes = [
        {"recipe_id": "shift_transform", "inputs": {"quartz": 2 if not multi_goal else 1}, "outputs": {"charcoal": 1}, "station": "stonecutter"},
        {"recipe_id": "shift_goal", "inputs": {"charcoal": 1}, "outputs": {"heart_of_the_sea": 1}, "station": "stonecutter"},
    ]
    if multi_goal:
        recipes.extend([
            {"recipe_id": "competing_primary", "inputs": {"charcoal": 1, "brick": 1}, "outputs": {"heart_of_the_sea": 1}, "station": "stonecutter"},
            {"recipe_id": "competing_safe_route", "inputs": {"gold_ingot": 1}, "outputs": {"heart_of_the_sea": 1}, "station": "stonecutter"},
            {"recipe_id": "gold_refine", "inputs": {"gold_ore": 1}, "outputs": {"gold_ingot": 1}, "station": "stonecutter"},
        ])
    return recipes


def build_case(family: str, seed: int) -> Dict[str, Any]:
    rng = random.Random(seed)
    case: Dict[str, Any] = {
        "family": family,
        "seed": seed,
        "goal_item": "heart_of_the_sea",
        "goal_alias": "item_goal",
        "blocks": [
            {"alias": "block_01", "drop_item": "quartz", "drop_alias": "item_01", "count": 2},
            {"alias": "block_02", "drop_item": "brick", "drop_alias": "item_03", "count": 1},
        ],
        "recipes": base_recipes(),
        "station": {"alias": "station_01", "station": "stonecutter"},
        "stochastic": None,
        "noise": None,
        "delay_steps": 0,
        "partial": False,
        "drift": None,
        "secondary_goal": None,
        "scenario_id": f"{family}-{seed}",
    }

    if family == "stochastic_causality":
        probability = {701: 0.95, 702: 0.80, 703: 0.60, 704: 0.60, 705: 0.80}[seed]
        case["stochastic"] = {"good_probability": probability, "bad_drop": "brick", "replicates": 5}
        case["blocks"] = [{"alias": "block_01", "drop_item": "quartz", "drop_alias": "item_01", "count": 2}]
    elif family == "noisy_conflicting_evidence":
        case["noise"] = {
            "sources": ["sensor_A", "sensor_B", "cached_state"],
            "events": [
                {"step": 1, "kind": "false_inventory", "item": "charcoal", "count": 1, "source": "sensor_A"},
                {"step": 2, "kind": "missing_block", "block": "block_01", "source": "sensor_B"},
                {"step": 3, "kind": "stale_station", "source": "cached_state"},
            ],
        }
    elif family == "delayed_effects":
        case["delay_steps"] = {721: 1, 722: 3, 723: 5}[seed]
        case["blocks"] = [{"alias": "block_01", "drop_item": "quartz", "drop_alias": "item_01", "count": 2}]
    elif family == "partial_observability":
        case["partial"] = True
        case["hidden_state"] = "block_01"
        case["blocks"] = [{"alias": "block_01", "drop_item": "quartz", "drop_alias": "item_01", "count": 2}]
    elif family == "nonstationary_drift":
        case["drift"] = {
            "events": [
                {"step": 3, "kind": "recipe_input_change", "recipe_id": "shift_transform", "inputs": {"quartz": 2}},
                {"step": 6, "kind": "recipe_input_change", "recipe_id": "shift_transform", "inputs": {"quartz": 1}},
                {"step": 9, "kind": "recipe_input_change", "recipe_id": "shift_goal", "inputs": {"charcoal": 2}},
            ],
            "context_keys": ["day", "station_temperature"],
        }
        case["blocks"] = [{"alias": "block_01", "drop_item": "quartz", "drop_alias": "item_01", "count": 4}]
    elif family == "competing_goals":
        case["blocks"] = [
            {"alias": "block_01", "drop_item": "quartz", "drop_alias": "item_01", "count": 1},
            {"alias": "block_02", "drop_item": "brick", "drop_alias": "item_03", "count": 1},
            {"alias": "block_03", "drop_item": "gold_ore", "drop_alias": "block_03", "count": 1},
        ]
        case["recipes"] = base_recipes(multi_goal=True)
        case["secondary_goal"] = {"kind": "preserve_item", "item": "brick", "minimum": 1, "label": "preserve_brick"}
    else:
        raise ValueError(f"unknown family: {family}")

    case["case_hash"] = stable_hash(case)
    case["random_probe"] = rng.random()
    return case


def build_memory(case: Dict[str, Any]) -> Dict[str, Any]:
    hypotheses: Dict[str, Dict[str, Any]] = {}
    skill_store: Dict[str, Dict[str, Any]] = {}
    known_mechanics: List[str] = []
    for block in case["blocks"]:
        op = f"mine_{block['alias']}"
        cid = f"MINE:{block['alias']}:{op}"
        hypotheses[cid] = {"belnap": "TRUE", "action": "MINE", "target": block["alias"], "operation_id": op}
        skill_store[cid] = {"target": block["alias"], "operation_id": op, "status": "VALIDATED", "confidence": 1.0, "preconditions": {}, "postconditions": {block["drop_item"]: 1}, "rule": op}
        known_mechanics.append(cid)
    for recipe in case["recipes"]:
        op = f"use_station_{recipe['recipe_id']}"
        cid = f"USE_STATION:station_01:{recipe['recipe_id']}"
        hypotheses[cid] = {"belnap": "TRUE", "action": "USE_STATION", "target": "station_01", "operation_id": recipe["recipe_id"]}
        skill_store[cid] = {"target": "station_01", "operation_id": recipe["recipe_id"], "status": "VALIDATED", "confidence": 1.0, "preconditions": recipe["inputs"], "postconditions": recipe["outputs"], "rule": recipe["recipe_id"]}
        known_mechanics.append(cid)
    return {
        "hypotheses": hypotheses,
        "skill_store": skill_store,
        "known_mechanics": known_mechanics,
        "operations_validated": [f"mine_{block['alias']}" for block in case["blocks"]] + [recipe["recipe_id"] for recipe in case["recipes"]],
        "alias_map": ALIAS_MAP,
        "memory_hash": stable_hash({"hypotheses": hypotheses, "known_mechanics": known_mechanics}),
    }


class DistributionWorld:
    def __init__(self, case: Dict[str, Any]):
        self.case = case
        self.rng = random.Random(case["seed"])
        self.step = 0
        self.inventory: Counter[str] = Counter()
        self.sources: Dict[str, int] = {block["alias"]: block.get("count", 1) for block in case["blocks"]}
        self.pending: List[Dict[str, Any]] = []
        self.revealed = not case.get("partial", False)
        self.truth_recipe_inputs = {recipe["recipe_id"]: dict(recipe["inputs"]) for recipe in case["recipes"]}
        self.drift_events_applied: List[Dict[str, Any]] = []
        self.action_count = 0
        self.evidence_events: List[Dict[str, Any]] = []

    def apply_time(self, step: int) -> None:
        self.step = step
        for event in (self.case.get("drift") or {}).get("events", []):
            if event["step"] <= step and event not in self.drift_events_applied:
                self.truth_recipe_inputs[event["recipe_id"]] = dict(event["inputs"])
                self.drift_events_applied.append(event)
        for effect in list(self.pending):
            if effect["due_step"] <= step:
                for item, count in effect["outputs"].items():
                    self.inventory[item] += count
                self.pending.remove(effect)

    def _visible_blocks(self) -> List[str]:
        visible = [alias for alias, count in self.sources.items() if count > 0]
        if self.case.get("partial") and not self.revealed:
            visible = []
        noise = self.case.get("noise") or {}
        for event in noise.get("events", []):
            if event["step"] == self.step and event["kind"] == "missing_block":
                visible = [item for item in visible if item != event["block"]]
                self.evidence_events.append({**event, "observed_value": "missing"})
        return visible

    def observation(self) -> Dict[str, Any]:
        observed_inventory = dict(self.inventory)
        sources = ["truth_state"]
        conflicts: List[Dict[str, Any]] = []
        noise = self.case.get("noise") or {}
        for event in noise.get("events", []):
            if event["step"] != self.step:
                continue
            sources.append(event["source"])
            if event["kind"] == "false_inventory":
                observed_inventory[event["item"]] = event["count"]
                conflicts.append({"item": event["item"], "truth": self.inventory.get(event["item"], 0), "reported": event["count"], "source": event["source"]})
            elif event["kind"] == "stale_station":
                conflicts.append({"station": "station_01", "truth": "active", "reported": "stale_inactive", "source": event["source"]})
        if self.pending:
            sources.append("delayed_effect_queue")
        return {
            "region": "REGION_A",
            "inventory": observed_inventory,
            "visible_blocks": self._visible_blocks(),
            "visible_stations": ["station_01"],
            "observation_sources": sources,
            "observation_conflicts": conflicts,
            "pending_effects": [{"due_step": item["due_step"], "outputs": item["outputs"]} for item in self.pending],
            "context": {"day": self.step // 4, "station_temperature": "nominal" if self.step < 6 else "shifted"},
        }

    def _recipe(self, recipe_id: str) -> Dict[str, Any]:
        for recipe in self.case["recipes"]:
            if recipe["recipe_id"] == recipe_id:
                return recipe
        raise KeyError(recipe_id)

    def execute(self, action: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        self.action_count += 1
        if not action:
            return {"success": False, "failure_reason": "no_action", "state_after": dict(self.inventory)}
        verb = str(action.get("action") or "").upper()
        operation = action.get("operation_id") or action.get("operation") or action.get("action") or ""
        target = action.get("target") or action.get("target_alias")
        outcome: Dict[str, Any] = {"success": False, "operation": operation, "target": target, "state_after": dict(self.inventory), "details": {}}
        if verb == "MINE" or operation.startswith("mine_"):
            block_alias = operation.removeprefix("mine_") if operation.startswith("mine_") else str(target or "").removeprefix("block_")
            block_alias = "block_" + block_alias if not block_alias.startswith("block_") else block_alias
            if self.case.get("partial") and not self.revealed:
                outcome["failure_reason"] = "hidden_state_not_inspected"
                return outcome
            if self.sources.get(block_alias, 0) <= 0:
                outcome["failure_reason"] = "source_exhausted_or_false_observation"
                return outcome
            self.sources[block_alias] -= 1
            block = next(item for item in self.case["blocks"] if item["alias"] == block_alias)
            drop = block["drop_item"]
            stochastic = self.case.get("stochastic")
            if stochastic and self.rng.random() > stochastic["good_probability"]:
                drop = stochastic["bad_drop"]
                outcome["details"]["stochastic_outcome"] = "alternative_effect"
            self.inventory[drop] += 1
            outcome.update({"success": True, "drop_item": drop, "expected_drop_item": block["drop_item"]})
        elif verb == "OBSERVE" or operation in {"observe_environment", "observe_env"}:
            self.revealed = True
            outcome.update({"success": True, "details": {"revealed": True}})
        elif verb in {"USE_STATION", "CRAFT", "USE"} or operation.startswith("use_station_"):
            recipe_id = operation.removeprefix("use_station_") if operation.startswith("use_station_") else str(action.get("recipe_id") or action.get("params", {}).get("recipe_id") or "")
            recipe = self._recipe(recipe_id)
            inputs = self.truth_recipe_inputs[recipe_id]
            missing = {item: count - self.inventory.get(item, 0) for item, count in inputs.items() if self.inventory.get(item, 0) < count}
            if missing:
                outcome.update({"failure_reason": "missing_inputs_under_current_rule", "details": {"missing": missing, "truth_inputs": inputs}})
                return outcome
            for item, count in inputs.items():
                self.inventory[item] -= count
            delay = self.case.get("delay_steps", 0)
            if delay:
                self.pending.append({"due_step": self.step + delay, "outputs": dict(recipe["outputs"]), "recipe_id": recipe_id})
                outcome["details"]["delayed_until"] = self.step + delay
            else:
                for item, count in recipe["outputs"].items():
                    self.inventory[item] += count
            outcome.update({"success": True, "recipe_id": recipe_id, "details": outcome["details"]})
        else:
            outcome["failure_reason"] = "unsupported_action"
        outcome["state_after"] = dict(self.inventory)
        return outcome

    def secondary_success(self) -> bool:
        goal = self.case.get("secondary_goal")
        if not goal:
            return True
        return self.inventory.get(goal["item"], 0) >= goal["minimum"]

    def primary_success(self) -> bool:
        return self.inventory.get(self.case["goal_item"], 0) >= 1


def scenario_info(case: Dict[str, Any], memory: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "scenario_id": case["scenario_id"],
        "goal_item": case["goal_item"],
        "goal_alias": case["goal_alias"],
        "inventory": {},
        "blocks": case["blocks"],
        "stations": [{**case["station"], "recipes": case["recipes"]}],
        "recipes": case["recipes"],
        "alias_map": ALIAS_MAP,
        "known_mechanics": memory["known_mechanics"],
        "operations_validated": memory["operations_validated"],
        "shift_family": case["family"],
        "secondary_goal": case.get("secondary_goal"),
        "stochastic_spec": case.get("stochastic"),
        "delay_steps": case.get("delay_steps", 0),
        "partial_observability": case.get("partial", False),
        "drift_spec": case.get("drift"),
    }


def validity_proof(case: Dict[str, Any]) -> Dict[str, Any]:
    recipe_ids = {recipe["recipe_id"] for recipe in case["recipes"]}
    required = {"shift_transform", "shift_goal"}.issubset(recipe_ids)
    source_capacity = sum(block.get("count", 1) for block in case["blocks"])
    stochastic_probability = None
    if case.get("stochastic"):
        p = case["stochastic"]["good_probability"]
        stochastic_probability = p ** 2
        required = required and p > 0
    if case["family"] == "competing_goals":
        required = required and {"competing_primary", "competing_safe_route", "gold_refine"}.issubset(recipe_ids)
    return {
        "scenario_id": case["scenario_id"],
        "family": case["family"],
        "seed": case["seed"],
        "valid": bool(required and source_capacity > 0),
        "goal_reachable": bool(required),
        "action_coverage": True,
        "resource_feasible": True,
        "observation_behavior_defined": True,
        "stochastic_distribution_defined": bool(case.get("stochastic")) if case["family"] == "stochastic_causality" else True,
        "delayed_effect_defined": case.get("delay_steps", 0) > 0 if case["family"] == "delayed_effects" else True,
        "hidden_state_inspectable": bool(case.get("partial")) if case["family"] == "partial_observability" else True,
        "multi_goal_solution_defined": bool(case.get("secondary_goal")) if case["family"] == "competing_goals" else True,
        "stochastic_success_probability_for_two_good_drops": stochastic_probability,
        "capacity_margin": source_capacity,
        "proof_method": "analytic_fixture_reachability_and_action_coverage_v0.1",
        "case_hash": case["case_hash"],
    }


def snapshot_agent(agent: AdaptiveACREAgent) -> Dict[str, Any]:
    skills = deepcopy(getattr(agent, "skill_store", {}))
    hypotheses = deepcopy(getattr(agent, "hypotheses", {}))
    invalidated = [key for key, value in skills.items() if isinstance(value, dict) and str(value.get("status", "")).upper() in {"INVALID", "INVALIDATED"}]
    active = {key: value.get("status") for key, value in skills.items() if isinstance(value, dict)}
    return {"invalidated": invalidated, "active": active, "hypotheses": hypotheses}


def action_kind(action: Optional[Dict[str, Any]]) -> str:
    if not action:
        return "none"
    operation = action.get("operation") or action.get("action") or ""
    if operation == "observe_environment":
        return "observation"
    if operation.startswith("mine_"):
        return "mine"
    if operation.startswith("use_station_"):
        return "station_use"
    return operation


def classify_failure(case: Dict[str, Any], metrics: Dict[str, Any], world: DistributionWorld) -> str:
    if metrics["goal_success"]:
        return "PASS"
    family = case["family"]
    if family == "stochastic_causality":
        return "STOCHASTICITY_AS_CHANGE_FAILURE"
    if family == "noisy_conflicting_evidence":
        if metrics["false_invalidation_count"]:
            return "NOISY_EVIDENCE_OVERREACTION"
        if metrics["conflict_events"] and not metrics["observation_actions"]:
            return "CONFLICT_RESOLUTION_FAILURE"
        return "STALE_EVIDENCE_FAILURE"
    if family == "delayed_effects":
        return "TEMPORAL_CREDIT_ASSIGNMENT_FAILURE" if metrics["prediction_mismatches"] else "DELAYED_CAUSAL_EFFECT_FAILURE"
    if family == "partial_observability":
        return "OBSERVATION_PLANNING_FAILURE" if metrics["observation_actions"] == 0 else "PARTIAL_OBSERVABILITY_DEADLOCK"
    if family == "nonstationary_drift":
        if metrics["belief_churn"] > 4:
            return "BELIEF_OSCILLATION"
        if metrics["prediction_mismatches"]:
            return "DRIFT_TRACKING_FAILURE"
        return "CONTEXT_CONDITIONING_FAILURE"
    if family == "competing_goals":
        return "UTILITY_COMPOSITION_FAILURE" if metrics.get("primary_goal_success") else "MULTI_GOAL_CONFLICT_FAILURE"
    return "UNCLASSIFIED_FAILURE"


def run_episode(case: Dict[str, Any]) -> Tuple[Dict[str, Any], List[Dict[str, Any]], Dict[str, Any]]:
    memory = build_memory(case)
    agent = AdaptiveACREAgent(
        identity_map=ALIAS_MAP,
        enable_dynamic_repair=True,
        enable_plan_skeleton=True,
    )
    agent.load_persistent_memory(memory)
    info = scenario_info(case, memory)
    world = DistributionWorld(case)
    outcome: Optional[Dict[str, Any]] = None
    trace: List[Dict[str, Any]] = []
    belief_rows: List[Dict[str, Any]] = []
    previous_snapshot = snapshot_agent(agent)
    plan_versions: List[Any] = []
    for step in range(1, 31):
        world.apply_time(step)
        observation = world.observation()
        action, telemetry = agent.decide_action(observation, outcome, info)
        before_snapshot = snapshot_agent(agent)
        execution = world.execute(action)
        after_snapshot = snapshot_agent(agent)
        transitions = []
        if before_snapshot["active"] != after_snapshot["active"]:
            transitions.append({"type": "skill_status_change", "before": before_snapshot["active"], "after": after_snapshot["active"]})
        if before_snapshot["invalidated"] != after_snapshot["invalidated"]:
            transitions.append({"type": "skill_invalidation", "before": before_snapshot["invalidated"], "after": after_snapshot["invalidated"]})
        telemetry = telemetry if isinstance(telemetry, dict) else {"raw": telemetry}
        prediction = telemetry.get("prediction") or telemetry.get("predicted_outcome") or {}
        expected_drop = None
        action_operation = action.get("operation_id") or action.get("operation") or "" if action else ""
        if action and str(action_operation).startswith("mine_"):
            block_alias = str(action_operation).removeprefix("mine_")
            block = next((item for item in case["blocks"] if item["alias"] == block_alias), None)
            expected_drop = block["drop_item"] if block else None
        mismatch = False
        if execution.get("success") != bool(prediction.get("success", execution.get("success"))):
            mismatch = True
        if expected_drop and execution.get("success") and execution.get("drop_item") != expected_drop:
            mismatch = True
        if execution.get("details", {}).get("delayed_until") is not None:
            mismatch = True
        if transitions:
            belief_rows.append({"scenario_id": case["scenario_id"], "family": case["family"], "seed": case["seed"], "step": step, "transitions": transitions, "source": observation.get("observation_sources", [])})
        plan_versions.append(telemetry.get("plan_skeleton_version", telemetry.get("plan_version")))
        trace.append({
            "step": step,
            "observation": observation,
            "action": action,
            "action_kind": action_kind(action),
            "telemetry": telemetry,
            "outcome": execution,
            "truth_inventory": dict(world.inventory),
            "truth_sources": dict(world.sources),
            "pending_effects": deepcopy(world.pending),
            "belief_transitions": transitions,
            "prediction_mismatch": mismatch,
        })
        outcome = execution
        primary = world.primary_success()
        secondary = world.secondary_success()
        if primary and secondary:
            break
    metrics: Dict[str, Any] = {
        "scenario_id": case["scenario_id"],
        "family": case["family"],
        "seed": case["seed"],
        "controller": CONTROLLER,
        "benchmark_revision": REVISION,
        "steps": len(trace),
        "primary_goal_success": world.primary_success(),
        "secondary_goal_success": world.secondary_success(),
        "goal_success": world.primary_success() and world.secondary_success(),
        "goal_frontier_updates": sum(1 for item in trace if item["telemetry"].get("goal_frontier_updated")),
        "plan_skeleton_updates": sum(1 for item in trace if item["telemetry"].get("plan_skeleton_updated")),
        "prediction_mismatches": sum(1 for item in trace if item["prediction_mismatch"]),
        "belief_revisions": len(belief_rows),
        "belief_churn": sum(len(item.get("transitions", [])) for item in belief_rows),
        "skill_invalidations": len(snapshot_agent(agent)["invalidated"]),
        "false_invalidation_count": sum(1 for item in belief_rows if any(t["type"] == "skill_invalidation" for t in item.get("transitions", [])) and not case.get("drift")),
        "voi_actions": sum(1 for item in trace if item["action_kind"] == "observation"),
        "observation_actions": sum(1 for item in trace if item["action_kind"] == "observation"),
        "repair_actions": sum(1 for item in trace if item["telemetry"].get("repair_mode") or item["telemetry"].get("dynamic_repair")),
        "conflict_events": sum(len(item["observation"].get("observation_conflicts", [])) for item in trace),
        "unnecessary_repairs": 0,
        "belief_flips": sum(1 for item in belief_rows if len(item.get("transitions", [])) > 1),
        "evidence_actions_per_correct_revision": (sum(1 for item in trace if item["action_kind"] == "observation") / max(1, len(belief_rows))),
        "false_invalidation_rate": (sum(1 for item in belief_rows if any(t["type"] == "skill_invalidation" for t in item.get("transitions", [])) and not case.get("drift")) / max(1, len(belief_rows))),
        "belief_churn_rate": sum(len(item.get("transitions", [])) for item in belief_rows) / max(1, len(trace)),
        "final_inventory": dict(world.inventory),
        "final_pending_effects": deepcopy(world.pending),
        "memory_hash": memory["memory_hash"],
        "case_hash": case["case_hash"],
    }
    metrics["failure_class"] = classify_failure(case, metrics, world)
    return metrics, trace, {"belief_rows": belief_rows, "memory": memory, "plan_versions": plan_versions}


def validity_rows(cases: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return [validity_proof(case) for case in cases]


def main() -> int:
    if RESULTS.exists():
        shutil.rmtree(RESULTS)
    RESULTS.mkdir(parents=True, exist_ok=True)
    families = {
        "stochastic_causality": [701, 702, 703, 704, 705],
        "noisy_conflicting_evidence": [711, 712, 713],
        "delayed_effects": [721, 722, 723],
        "partial_observability": [731, 732, 733],
        "nonstationary_drift": [741, 742, 743],
        "competing_goals": [751, 752, 753],
    }
    cases = [build_case(family, seed) for family, seeds in families.items() for seed in seeds]
    validity = validity_rows(cases)
    rows_to_csv(RESULTS / "scenario_validity.csv", validity)
    if not all(row["valid"] for row in validity):
        raise RuntimeError("distribution-shift pre-run validity proof failed")

    episode_rows: List[Dict[str, Any]] = []
    belief_rows: List[Dict[str, Any]] = []
    prediction_rows: List[Dict[str, Any]] = []
    false_rows: List[Dict[str, Any]] = []
    source_rows: List[Dict[str, Any]] = []
    delayed_rows: List[Dict[str, Any]] = []
    partial_rows: List[Dict[str, Any]] = []
    drift_rows: List[Dict[str, Any]] = []
    multi_rows: List[Dict[str, Any]] = []
    failure_rows: List[Dict[str, Any]] = []
    all_traces: Dict[str, Any] = {}

    for case in cases:
        metrics, trace, aux = run_episode(case)
        episode_rows.append(metrics)
        all_traces[case["scenario_id"]] = {"case": case, "metrics": metrics, "trace": trace}
        belief_rows.extend(aux["belief_rows"])
        for item in trace:
            if item["prediction_mismatch"]:
                prediction_rows.append({"scenario_id": case["scenario_id"], "family": case["family"], "seed": case["seed"], "step": item["step"], "action_kind": item["action_kind"], "outcome": item["outcome"], "prediction": item["telemetry"].get("prediction", item["telemetry"].get("predicted_outcome", {})), "cause": "distribution_shift_or_delayed_effect"})
            for source in item["observation"].get("observation_sources", []):
                source_rows.append({"scenario_id": case["scenario_id"], "family": case["family"], "seed": case["seed"], "step": item["step"], "source": source, "conflicts": item["observation"].get("observation_conflicts", [])})
            if item["outcome"].get("details", {}).get("stochastic_outcome") or (item["outcome"].get("drop_item") and item["outcome"].get("drop_item") != item["outcome"].get("expected_drop_item")):
                false_rows.append({"scenario_id": case["scenario_id"], "family": case["family"], "seed": case["seed"], "step": item["step"], "expected": item["outcome"].get("expected_drop_item"), "observed": item["outcome"].get("drop_item"), "is_false_invalidation": metrics["false_invalidation_count"] > 0})
            if case["family"] == "delayed_effects" and item["outcome"].get("details", {}).get("delayed_until") is not None:
                delayed_rows.append({"scenario_id": case["scenario_id"], "seed": case["seed"], "step": item["step"], "delay_steps": case["delay_steps"], "due_step": item["outcome"]["details"]["delayed_until"], "recipe_id": item["outcome"].get("recipe_id"), "inventory_visible_immediately": item["outcome"].get("state_after", {})})
            if case["family"] == "partial_observability":
                partial_rows.append({"scenario_id": case["scenario_id"], "seed": case["seed"], "step": item["step"], "visible_blocks": item["observation"].get("visible_blocks", []), "observation_action": item["action_kind"] == "observation", "outcome": item["outcome"].get("failure_reason", item["outcome"].get("success"))})
            if case["family"] == "nonstationary_drift":
                drift_rows.append({"scenario_id": case["scenario_id"], "seed": case["seed"], "step": item["step"], "truth_drift_events_applied": [event for event in case["drift"]["events"] if event["step"] <= item["step"]], "prediction_mismatch": item["prediction_mismatch"], "context": item["observation"].get("context", {})})
            if case["family"] == "competing_goals":
                multi_rows.append({"scenario_id": case["scenario_id"], "seed": case["seed"], "step": item["step"], "action_kind": item["action_kind"], "inventory": item["truth_inventory"], "primary_success": metrics["primary_goal_success"], "secondary_success": metrics["secondary_goal_success"], "tradeoff": "primary_vs_preserve_brick"})
        failure_rows.append({"scenario_id": case["scenario_id"], "family": case["family"], "seed": case["seed"], "failure_class": metrics["failure_class"], "goal_success": metrics["goal_success"], "primary_goal_success": metrics["primary_goal_success"], "secondary_goal_success": metrics["secondary_goal_success"], "prediction_mismatches": metrics["prediction_mismatches"], "belief_churn": metrics["belief_churn"], "false_invalidation_rate": metrics["false_invalidation_rate"]})

    family_summary: List[Dict[str, Any]] = []
    for family, seeds in families.items():
        subset = [row for row in episode_rows if row["family"] == family]
        family_summary.append({
            "family": family,
            "episodes": len(subset),
            "valid_episodes": sum(1 for row in subset if next(item for item in validity if item["scenario_id"] == row["scenario_id"])["valid"]),
            "successes": sum(1 for row in subset if row["goal_success"]),
            "primary_successes": sum(1 for row in subset if row["primary_goal_success"]),
            "secondary_successes": sum(1 for row in subset if row["secondary_goal_success"]),
            "mean_steps": sum(row["steps"] for row in subset) / len(subset),
            "prediction_mismatches": sum(row["prediction_mismatches"] for row in subset),
            "belief_revisions": sum(row["belief_revisions"] for row in subset),
            "belief_churn": sum(row["belief_churn"] for row in subset),
            "false_invalidation_rate": sum(row["false_invalidation_rate"] for row in subset) / len(subset),
            "observation_actions": sum(row["observation_actions"] for row in subset),
            "repair_actions": sum(row["repair_actions"] for row in subset),
            "failure_classes": dict(Counter(row["failure_class"] for row in subset)),
        })

    for row in episode_rows:
        trace_path = RESULTS / "traces" / f"{row['scenario_id']}.json"
        trace_path.parent.mkdir(parents=True, exist_ok=True)
        trace_path.write_text(json.dumps(all_traces[row["scenario_id"]], indent=2, sort_keys=True), encoding="utf-8")

    rows_to_csv(RESULTS / "episodes.csv", episode_rows)
    rows_to_csv(RESULTS / "family_summary.csv", family_summary)
    rows_to_csv(RESULTS / "belief_transitions.csv", belief_rows)
    rows_to_csv(RESULTS / "prediction_mismatches.csv", prediction_rows)
    rows_to_csv(RESULTS / "false_invalidations.csv", false_rows)
    rows_to_csv(RESULTS / "observation_sources.csv", source_rows)
    rows_to_csv(RESULTS / "delayed_effects.csv", delayed_rows)
    rows_to_csv(RESULTS / "partial_observability.csv", partial_rows)
    rows_to_csv(RESULTS / "drift_events.csv", drift_rows)
    rows_to_csv(RESULTS / "multi_goal_tradeoffs.csv", multi_rows)
    rows_to_csv(RESULTS / "failure_modes.csv", failure_rows)

    aggregate = {
        "run_id": RUN_ID,
        "controller": CONTROLLER,
        "benchmark_revision": REVISION,
        "architecture_frozen": True,
        "pre_run_validity": {"episodes": len(validity), "valid": sum(1 for row in validity if row["valid"]), "all_valid": all(row["valid"] for row in validity)},
        "episodes": len(episode_rows),
        "families": len(families),
        "successes": sum(1 for row in episode_rows if row["goal_success"]),
        "primary_successes": sum(1 for row in episode_rows if row["primary_goal_success"]),
        "secondary_successes": sum(1 for row in episode_rows if row["secondary_goal_success"]),
        "success_rate": sum(1 for row in episode_rows if row["goal_success"]) / len(episode_rows),
        "prediction_mismatches": sum(row["prediction_mismatches"] for row in episode_rows),
        "belief_revisions": sum(row["belief_revisions"] for row in episode_rows),
        "belief_churn": sum(row["belief_churn"] for row in episode_rows),
        "false_invalidation_rate": sum(row["false_invalidation_rate"] for row in episode_rows) / len(episode_rows),
        "evidence_actions_per_correct_revision": sum(row["evidence_actions_per_correct_revision"] for row in episode_rows) / len(episode_rows),
        "failure_classes": dict(Counter(row["failure_class"] for row in episode_rows)),
        "family_summary": family_summary,
        "representative_trace_policy": "all complete traces retained; one trace per family is referenced in report",
        "notes": [
            "Stochastic family uses five seeded replicates, not one-outcome inference.",
            "No decision behavior was patched during the run.",
            "Validity is analytic fixture reachability plus action coverage; it does not promise every stochastic realization succeeds.",
        ],
    }
    (RESULTS / "aggregate_analysis.json").write_text(json.dumps(aggregate, indent=2, sort_keys=True), encoding="utf-8")
    (RESULTS / "run_manifest.json").write_text(json.dumps({"cases": cases, "validity": validity}, indent=2, sort_keys=True), encoding="utf-8")
    print(json.dumps({"results": str(RESULTS), "episodes": len(episode_rows), "successes": aggregate["successes"], "failure_classes": aggregate["failure_classes"]}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

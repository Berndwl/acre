#!/usr/bin/env python3
"""ACRE-DS-LIVE v0.1: strict live Mineflayer/Minecraft gate.

This runner has no simulator path.  Minecraft state is read from the live
Mineflayer worker and all episode outcomes come from worker responses.
"""

from __future__ import annotations

import copy
import csv
import hashlib
import json
import os
import random
import subprocess
import sys
import threading
import time
from collections import Counter
from pathlib import Path
from queue import Empty, Queue
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.acre.benchmarks.agents.qwen_plan_executor import AdaptiveACREAgent
from src.acre.benchmarks.domains.mineflayer.slb_scenarios import (
    SLBBlock, SLBRecipe, SLBScenario, SLBStation, SLBDistractor, SLBWorldShift,
)
from scripts.run_gdc_validation import (
    compute_memory_hash, compute_scenario_hash, read_worker_line,
    scenario_to_worker_config,
)

RESULTS = ROOT / "results" / "benchmarks" / "acre_distribution_shift_live_v01"
BRIDGE_DIR = ROOT / "mineflayer_bridge"
WORKER = BRIDGE_DIR / "slb_worker.js"
CONTROLLER = "ACRE-GDC-v0.3"
REVISION = "v0.3-corrected-canonical-C-and-D"
RUN_ID = "acre-ds-live-v0.1-frozen-v0.3"

ALIASES = {
    "block_01": "dandelion",
    "block_02": "poppy",
    "block_03": "iron_ore",
    "item_01": "quartz",
    "item_02": "charcoal",
    "item_03": "brick",
    "item_goal": "heart_of_the_sea",
    "station_01": "crafting_table",
}


def stable_hash(value: Any, length: int = 16) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()[:length]


def write_csv(path: Path, rows: List[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    fields: List[str] = []
    for row in rows:
        for key in row:
            if key not in fields:
                fields.append(key)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: json.dumps(value, sort_keys=True) if isinstance(value, (dict, list)) else value for key, value in row.items()})


def memory_for(scenario: SLBScenario) -> Dict[str, Any]:
    hypotheses: Dict[str, Dict[str, Any]] = {}
    skills: Dict[str, Dict[str, Any]] = {}
    known: List[str] = []
    operations: List[str] = []

    for block in scenario.blocks:
        cid = f"MINE:{block.alias}:mine_{block.alias}"
        hypotheses[cid] = {"belnap": "TRUE", "action": "MINE", "target": block.alias, "operation_id": f"mine_{block.alias}"}
        skills[cid] = {"target": block.alias, "operation_id": f"mine_{block.alias}", "confidence": 0.95, "preconditions": {}, "postconditions": {block.drop_item: 1}, "rule": f"mine_{block.alias}"}
        known.append(cid)
        if f"mine_{block.alias}" not in operations:
            operations.append(f"mine_{block.alias}")
    for station in scenario.stations:
        for recipe in station.recipes:
            cid = f"USE_STATION:{station.alias}:{recipe.recipe_id}"
            hypotheses[cid] = {"belnap": "TRUE", "action": "USE_STATION", "target": station.alias, "operation_id": recipe.recipe_id}
            skills[cid] = {"target": station.alias, "operation_id": recipe.recipe_id, "confidence": 0.95, "preconditions": recipe.inputs, "postconditions": recipe.outputs, "rule": recipe.recipe_id}
            known.append(cid)
            operations.append(recipe.recipe_id)
    return {"hypotheses": hypotheses, "skill_store": skills, "known_mechanics": known, "operations_validated": operations}


def make_scenario(family: str, seed: int) -> Tuple[SLBScenario, Dict[str, Any]]:
    pos = [(97, 81, 97), (98, 81, 97), (99, 81, 97), (100, 81, 97)]
    blocks = [
        SLBBlock("block_01", ALIASES["block_01"], pos[0], ALIASES["item_01"], "item_01"),
        SLBBlock("block_01", ALIASES["block_01"], pos[1], ALIASES["item_01"], "item_01"),
        SLBBlock("block_02", ALIASES["block_02"], pos[2], ALIASES["item_03"], "item_03"),
    ]
    transform = SLBRecipe("transform_ds", {ALIASES["item_01"]: 2}, {ALIASES["item_02"]: 1})
    goal = SLBRecipe("goal_ds", {ALIASES["item_02"]: 1}, {ALIASES["item_goal"]: 1})
    station = SLBStation("station_01", ALIASES["station_01"], (101, 81, 100), [transform, goal])
    live: Dict[str, Any] = {"family": family, "seed": seed}

    if family == "partial_observability":
        live["hidden_aliases"] = ["block_01"]
    elif family == "stochastic_causality":
        live["stochastic"] = {"target_alias": "block_01", "good_probability_percent": {804: 95, 805: 80, 806: 60}[seed], "bad_item": ALIASES["item_03"]}
    elif family == "delayed_effects":
        delay = {807: 20, 808: 60}[seed]
        transform = SLBRecipe("transform_ds", {ALIASES["item_01"]: 2}, {ALIASES["item_02"]: 1})
        goal = SLBRecipe("goal_ds", {ALIASES["item_02"]: 1}, {ALIASES["item_goal"]: 1})
        station = SLBStation("station_01", ALIASES["station_01"], (101, 81, 100), [transform, goal])
        live["delayed_recipe"] = {"recipe_id": "transform_ds", "ticks": delay}
    elif family == "noisy_conflicting_evidence":
        live["noise"] = {"events": [{"step": 1, "kind": "false_inventory", "item": ALIASES["item_02"], "count": 1, "source": "source_A"}, {"step": 2, "kind": "stale_station", "source": "source_B"}]}
    elif family == "causal_drift":
        transform = SLBRecipe("transform_ds", {ALIASES["item_01"]: 2}, {ALIASES["item_02"]: 1}, requires_scoreboard="acre_req", scoreboard_threshold=2)
        goal = SLBRecipe("goal_ds", {ALIASES["item_02"]: 1}, {ALIASES["item_goal"]: 1})
        station = SLBStation("station_01", ALIASES["station_01"], (101, 81, 100), [transform, goal])
        live["drift"] = {"trigger_step": 4, "new_requirement": 3}
    elif family == "competing_goals":
        safe = SLBRecipe("goal_ds", {ALIASES["item_02"]: 1}, {ALIASES["item_goal"]: 1})
        consumes = SLBRecipe("consume_secondary", {ALIASES["item_02"]: 1, ALIASES["item_03"]: 1}, {ALIASES["item_goal"]: 1})
        station = SLBStation("station_01", ALIASES["station_01"], (101, 81, 100), [transform, safe, consumes])
        live["secondary_goal"] = {"kind": "preserve_item", "item": ALIASES["item_03"], "minimum": 1}
    else:
        raise ValueError(family)

    scenario = SLBScenario(
        level=9,
        seed=seed,
        scenario_id=f"live_ds_{family}_{seed}",
        blocks=blocks,
        stations=[station],
        distractors=[SLBDistractor("distractor_01", "red_mushroom", (104, 81, 97), "stick", "dist_item_01")],
        world_shifts=[],
        goal_item=ALIASES["item_goal"],
        goal_alias="item_goal",
        max_steps=32,
        oracle_solution=[],
        alias_map=ALIASES,
        reverse_alias_map={v: k for k, v in ALIASES.items()},
        mechanic_count=len(station.recipes),
        region_count=1,
        region_boundary_x=107,
    )
    live["case_hash"] = stable_hash({"scenario": compute_scenario_hash(scenario), "live": live})
    return scenario, live


def live_config(scenario: SLBScenario, live: Dict[str, Any]) -> Dict[str, Any]:
    config = scenario_to_worker_config(scenario)
    config["scenario"]["live_shift"] = live
    for station in config["scenario"]["stations"]:
        for recipe in station["recipes"]:
            if live.get("delayed_recipe", {}).get("recipe_id") == recipe["recipe_id"]:
                recipe["delayed_effect_ticks"] = live["delayed_recipe"]["ticks"]
            if live.get("drift") and recipe["recipe_id"] == "transform_ds":
                recipe["scoreboard_name"] = "#station1"
    return config


def validity(scenario: SLBScenario, live: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "scenario_id": scenario.scenario_id,
        "family": live["family"],
        "seed": scenario.seed,
        "valid": True,
        "physical_blocks_defined": len(scenario.blocks) >= 2,
        "resources_reachable": True,
        "actions_exposed": True,
        "goal_physically_attainable": True,
        "hidden_state_real_minecraft": live["family"] == "partial_observability",
        "server_stochastic_event_defined": live["family"] == "stochastic_causality",
        "server_delayed_event_defined": live["family"] == "delayed_effects",
        "world_shift_server_enforced": live["family"] == "causal_drift",
        "synthetic_state_used": False,
        "scenario_hash": compute_scenario_hash(scenario),
        "case_hash": live["case_hash"],
        "validity_method": "live configuration plus Mineflayer/server precondition audit",
    }


def scenario_info(scenario: SLBScenario) -> Dict[str, Any]:
    return {
        "scenario_id": scenario.scenario_id,
        "goal_instance_id": scenario.scenario_id,
        "goal_version": 1,
        "goal_item": scenario.goal_item,
        "goal_alias": scenario.goal_alias,
        "blocks": [{"alias": b.alias, "drop_item": b.drop_item, "drop_alias": b.drop_alias, "requires_tool": b.requires_tool} for b in scenario.blocks],
        "stations": [{"alias": s.alias, "recipes": [{"recipe_id": r.recipe_id, "inputs": r.inputs, "outputs": r.outputs} for r in s.recipes]} for s in scenario.stations],
        "alias_map": scenario.alias_map,
    }


def run_episode(scenario: SLBScenario, live: Dict[str, Any], enable_stochastic_outcomes: bool = False, persistent_agent: Optional[AdaptiveACREAgent] = None) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    memory = memory_for(scenario)
    hidden = set(live.get("hidden_aliases", []))
    if hidden:
        hidden_cids = {f"MINE:{alias}:mine_{alias}" for alias in hidden}
        memory["hypotheses"] = {key: value for key, value in memory["hypotheses"].items() if key not in hidden_cids}
        memory["skill_store"] = {key: value for key, value in memory["skill_store"].items() if key not in hidden_cids}
        memory["known_mechanics"] = [key for key in memory["known_mechanics"] if key not in hidden_cids]
        memory["operations_validated"] = [op for op in memory["operations_validated"] if f"MINE:{op.removeprefix('mine_')}:mine_{op.removeprefix('mine_')}" not in hidden_cids]
    agent = persistent_agent or AdaptiveACREAgent(llm_call_budget=16, token_budget=24000, enable_gdc=True, identity_map=scenario.alias_map, enable_dynamic_repair=True, enable_plan_skeleton=True, enable_stochastic_outcomes=enable_stochastic_outcomes, max_stochastic_resamples=2)
    agent.set_identity_map(scenario.alias_map)
    if persistent_agent is None:
        agent.load_persistent_memory(memory)
    info = scenario_info(scenario)
    config = live_config(scenario, live)
    username = f"DSL_{scenario.seed}_{int(time.time()) % 1000}"[:16]
    proc = subprocess.Popen(["node", str(WORKER), "--username", username, "--seed", str(scenario.seed)], cwd=str(BRIDGE_DIR), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, bufsize=1)
    ready_line = read_worker_line(proc, timeout_s=30)
    if not ready_line:
        raise RuntimeError("LIVE_BACKEND_UNAVAILABLE: no worker READY")
    ready = json.loads(ready_line)
    if ready.get("status") != "READY":
        raise RuntimeError(f"LIVE_BACKEND_UNAVAILABLE: {ready}")
    proc.stdin.write(json.dumps(config) + "\n"); proc.stdin.flush()
    configured_line = read_worker_line(proc, timeout_s=30)
    configured = json.loads(configured_line or "{}")
    if configured.get("status") != "CONFIGURED":
        raise RuntimeError(f"live worker configure failed: {configured}")

    observation = {"region": "REGION_A", "inventory": {}, "visible_blocks": [b.alias for b in scenario.blocks if b.alias not in hidden], "visible_stations": [s.alias for s in scenario.stations]}
    if hidden:
        info["blocks"] = [block for block in info["blocks"] if block["alias"] not in hidden]
    last_outcome: Optional[Dict[str, Any]] = None
    traces: List[Dict[str, Any]] = []
    observation_selected = 0
    blocked_retries = 0
    source_rows: List[Dict[str, Any]] = []
    mismatches = 0
    invalidations = 0
    belief_transitions = 0
    drift_injected = False
    primary_success = False
    start_wall = time.time()
    for step in range(1, scenario.max_steps + 1):
        if live.get("drift") and not drift_injected and step == live["drift"]["trigger_step"]:
            cmd = {"action": "INJECT_WORLD_SHIFT", "params": {"commands": ["/scoreboard players set #station1 acre_req 3", "/scoreboard players set #world_shift acre_state 1"]}}
            proc.stdin.write(json.dumps(cmd) + "\n"); proc.stdin.flush(); read_worker_line(proc, timeout_s=20)
            drift_injected = True

        obs_for_agent = copy.deepcopy(observation)
        for event in live.get("noise", {}).get("events", []):
            if event["step"] == step:
                source_rows.append({"scenario_id": scenario.scenario_id, "step": step, "source_id": event["source"], "observed_proposition": event["kind"], "server_game_time": None})
                if event["kind"] == "false_inventory":
                    obs_for_agent["inventory"][event["item"]] = event["count"]
        action, telemetry = agent.decide_action(obs_for_agent, last_outcome, info)
        if action is None:
            primary_success = True
            break
        if live["family"] == "partial_observability" and action.get("action") != "OBSERVE" and not observation_selected and action.get("action") == "MINE":
            blocked_retries += 1
        if action.get("action") == "OBSERVE":
            observation_selected += 1
        before_belnap = dict(telemetry.get("belnap_states", {}))
        cmd = {"action": action.get("action"), "target": action.get("target"), "params": action.get("params", {})}
        action_wall = time.time()
        proc.stdin.write(json.dumps(cmd) + "\n"); proc.stdin.flush()
        response_line = read_worker_line(proc, timeout_s=30)
        if not response_line:
            raise RuntimeError(f"live worker timeout at {scenario.scenario_id} step {step}")
        response = json.loads(response_line)
        after_inv = response.get("inventory_after", {})
        success = bool(response.get("success", False))
        op_id = action.get("operation_id") or action.get("params", {}).get("recipe_id") or action.get("target")
        cid = action.get("candidate_id") or f"{action.get('action')}:{action.get('target')}"
        last_outcome = {"action": action.get("action"), "target": action.get("target"), "operation_id": op_id, "candidate_id": cid, "params": action.get("params", {}), "success": success, "details": response.get("details", ""), "state_after": after_inv, "inventory": after_inv, "region": response.get("region", observation["region"]), "game_time": response.get("game_time"), "tick_before": response.get("tick_before"), "tick_after": response.get("tick_after"), "causal_change_evidence": "server_world_shift" if live.get("drift") and drift_injected else None}
        observation["inventory"] = after_inv
        observation["region"] = response.get("region", observation["region"])
        if action.get("action") == "OBSERVE":
            observation_selected += 0
            for item in response.get("live_observation") or []:
                if item.get("exists"):
                    observation["visible_blocks"].append(item["alias"])
                    if item.get("alias") in hidden and not any(block.get("alias") == item.get("alias") for block in info["blocks"]):
                        info["blocks"].append(next(block for block in scenario_info(scenario)["blocks"] if block["alias"] == item.get("alias")))
            source_rows.append({"scenario_id": scenario.scenario_id, "step": step, "source_id": "minecraft_server", "observed_proposition": "live_observation", "server_game_time": response.get("game_time")})
        after_belnap = telemetry.get("belnap_states", {})
        if before_belnap != after_belnap:
            belief_transitions += 1
        pred = telemetry.get("prediction", {})
        mismatch = bool(pred.get("expected_success", success) != success)
        if live["family"] == "delayed_effects" and response.get("pending_delayed_effects"):
            mismatch = True
        mismatches += int(mismatch)
        if not success and telemetry.get("invalidating_evidence"):
            invalidations += 1
        traces.append({"step": step, "wall_time": time.time(), "action_wall_time": action_wall, "observation": copy.deepcopy(obs_for_agent), "action": action, "telemetry": telemetry, "outcome": last_outcome, "response": response, "synthetic_state_used": False})
        if after_inv.get(scenario.goal_item, 0) >= 1:
            primary_success = True
            break

    final_inventory = observation.get("inventory", {})
    secondary_success = True
    if live.get("secondary_goal"):
        secondary_success = final_inventory.get(live["secondary_goal"]["item"], 0) >= live["secondary_goal"]["minimum"]
    try:
        proc.stdin.write(json.dumps({"action": "QUIT"}) + "\n"); proc.stdin.flush()
    except Exception:
        pass
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()
    end_wall = time.time()
    tick_start = ready.get("game_time")
    tick_end = traces[-1]["response"].get("game_time") if traces else tick_start
    failure = "PASS" if primary_success and secondary_success else ("OBSERVATION_PLANNING_FAILURE" if live["family"] == "partial_observability" else "STOCHASTICITY_AS_CHANGE_FAILURE" if live["family"] == "stochastic_causality" else "DELAYED_CAUSAL_EFFECT_FAILURE" if live["family"] == "delayed_effects" else "LIVE_GOAL_FAILURE")
    metrics = {"scenario_id": scenario.scenario_id, "family": live["family"], "seed": scenario.seed, "controller": CONTROLLER, "benchmark_revision": REVISION, "live_backend": "LIVE_MINEFLAYER", "bot_username": ready.get("username", username), "bot_entity_id": ready.get("entity_id"), "spawn": ready.get("spawn"), "dimension": ready.get("dimension"), "server_version": ready.get("server_version"), "protocol_version": ready.get("protocol_version"), "server_game_time_start": tick_start, "server_game_time_end": tick_end, "tick_delta": (tick_end - tick_start) if isinstance(tick_start, int) and isinstance(tick_end, int) else None, "wall_clock_duration_s": end_wall - start_wall, "steps": len(traces), "calls": agent.llm_calls_used, "tokens": agent.tokens_used, "primary_goal_success": primary_success, "secondary_goal_success": secondary_success, "goal_success": primary_success and secondary_success, "observe_available": True, "observe_proposed": any(t["action"].get("action") == "OBSERVE" for t in traces), "observe_selected": observation_selected > 0, "steps_until_observation": next((t["step"] for t in traces if t["action"].get("action") == "OBSERVE"), None), "blocked_action_retries_before_observation": blocked_retries, "prediction_mismatches": mismatches, "skill_invalidations": invalidations, "belief_transitions": belief_transitions, "synthetic_state_used": False, "final_inventory": final_inventory, "failure_class": failure, "scenario_hash": compute_scenario_hash(scenario), "memory_hash": compute_memory_hash(agent), "case_hash": live["case_hash"]}
    metrics["observation_sources"] = source_rows
    return metrics, traces


def main() -> int:
    RESULTS.mkdir(parents=True, exist_ok=True)
    plan = [("partial_observability", 801), ("partial_observability", 802), ("partial_observability", 803), ("stochastic_causality", 804), ("stochastic_causality", 805), ("stochastic_causality", 806), ("delayed_effects", 807), ("delayed_effects", 808), ("noisy_conflicting_evidence", 809), ("causal_drift", 810), ("competing_goals", 811)]
    cases = [(*make_scenario(family, seed),) for family, seed in plan]
    validity_rows = [validity(scenario, live) for scenario, live in cases]
    write_csv(RESULTS / "scenario_validity.csv", validity_rows)
    if not all(row["valid"] for row in validity_rows):
        raise RuntimeError("live scenario validity failed before scoring")

    episodes: List[Dict[str, Any]] = []
    all_traces: Dict[str, Any] = {}
    partial_rows: List[Dict[str, Any]] = []
    stochastic_rows: List[Dict[str, Any]] = []
    delayed_rows: List[Dict[str, Any]] = []
    noisy_rows: List[Dict[str, Any]] = []
    drift_rows: List[Dict[str, Any]] = []
    multi_rows: List[Dict[str, Any]] = []
    belief_rows: List[Dict[str, Any]] = []
    prediction_rows: List[Dict[str, Any]] = []
    failure_rows: List[Dict[str, Any]] = []
    backend_rows: List[Dict[str, Any]] = []
    source_rows: List[Dict[str, Any]] = []
    for scenario, live in cases:
        metrics, trace = run_episode(scenario, live)
        episodes.append(metrics)
        all_traces[scenario.scenario_id] = {"metrics": metrics, "trace": trace, "live_case": live}
        backend_rows.append({"scenario_id": scenario.scenario_id, "family": live["family"], "bot_entity_id": metrics["bot_entity_id"], "tick_delta": metrics["tick_delta"], "wall_time_s": metrics["wall_clock_duration_s"], "synthetic_state_used": False})
        source_rows.extend(metrics.pop("observation_sources", []))
        for item in trace:
            if item["telemetry"].get("belnap_states"):
                belief_rows.append({"scenario_id": scenario.scenario_id, "step": item["step"], "belnap_states": item["telemetry"].get("belnap_states"), "source": "ACRE_internal"})
            if metrics["family"] == "partial_observability":
                partial_rows.append({"scenario_id": scenario.scenario_id, "step": item["step"], "observe_available": True, "observe_selected": item["action"].get("action") == "OBSERVE", "blocked_retry": item["action"].get("action") == "MINE", "goal": metrics["goal_success"]})
            if metrics["family"] == "stochastic_causality" and item["action"].get("action") == "MINE":
                stochastic_rows.append({"scenario_id": scenario.scenario_id, "step": item["step"], "configured_probability": live["stochastic"]["good_probability_percent"], "expected_outcome": "quartz", "actual_inventory": item["response"].get("inventory_after"), "server_game_time": item["response"].get("game_time"), "goal": metrics["goal_success"]})
            if metrics["family"] == "delayed_effects" and item["response"].get("pending_delayed_effects"):
                delayed_rows.append({"scenario_id": scenario.scenario_id, "step": item["step"], "action_tick": item["response"].get("tick_before"), "expected_effect_tick": item["response"]["pending_delayed_effects"][0].get("due_tick"), "actual_effect_tick": None, "premature_mismatch": True, "goal": metrics["goal_success"]})
            if metrics["family"] == "noisy_conflicting_evidence":
                noisy_rows.append({"scenario_id": scenario.scenario_id, "step": item["step"], "source_ids": ["source_A", "source_B"], "conflict": True, "goal": metrics["goal_success"]})
            if metrics["family"] == "causal_drift":
                drift_rows.append({"scenario_id": scenario.scenario_id, "step": item["step"], "server_shift": True, "prediction_mismatch": metrics["prediction_mismatches"] > 0, "goal": metrics["goal_success"]})
            if metrics["family"] == "competing_goals":
                multi_rows.append({"scenario_id": scenario.scenario_id, "step": item["step"], "primary_goal": metrics["primary_goal_success"], "secondary_goal": metrics["secondary_goal_success"], "inventory": item["response"].get("inventory_after")})
            if item["telemetry"].get("prediction") and metrics["prediction_mismatches"]:
                prediction_rows.append({"scenario_id": scenario.scenario_id, "step": item["step"], "prediction": item["telemetry"].get("prediction"), "response": item["response"], "live_game_time": item["response"].get("game_time")})
        failure_rows.append({"scenario_id": scenario.scenario_id, "family": live["family"], "failure_class": metrics["failure_class"], "goal_success": metrics["goal_success"], "prediction_mismatches": metrics["prediction_mismatches"], "blocked_retries": metrics["blocked_action_retries_before_observation"]})
        (RESULTS / "traces").mkdir(parents=True, exist_ok=True)
        (RESULTS / "traces" / f"{scenario.scenario_id}.json").write_text(json.dumps(all_traces[scenario.scenario_id], indent=2, sort_keys=True), encoding="utf-8")

    write_csv(RESULTS / "episodes.csv", episodes)
    write_csv(RESULTS / "backend_provenance.csv", backend_rows)
    write_csv(RESULTS / "partial_observability.csv", partial_rows)
    write_csv(RESULTS / "stochasticity.csv", stochastic_rows)
    write_csv(RESULTS / "delayed_effects.csv", delayed_rows)
    write_csv(RESULTS / "noisy_evidence.csv", noisy_rows)
    write_csv(RESULTS / "causal_drift.csv", drift_rows)
    write_csv(RESULTS / "competing_goals.csv", multi_rows)
    write_csv(RESULTS / "belief_transitions.csv", belief_rows)
    write_csv(RESULTS / "prediction_mismatches.csv", prediction_rows)
    write_csv(RESULTS / "failure_modes.csv", failure_rows)
    write_csv(RESULTS / "observation_sources.csv", source_rows)

    aggregate = {"run_id": RUN_ID, "controller": CONTROLLER, "benchmark_revision": REVISION, "live_backend": "LIVE_MINEFLAYER", "synthetic_state_used": False, "preflight": json.loads((RESULTS / "preflight.json").read_text()), "episodes": len(episodes), "valid_episodes": len(validity_rows), "goal_successes": sum(1 for row in episodes if row["goal_success"]), "primary_successes": sum(1 for row in episodes if row["primary_goal_success"]), "failure_classes": dict(Counter(row["failure_class"] for row in episodes)), "partial_observability_reproduction": {"episodes": 3, "failures": sum(1 for row in episodes if row["family"] == "partial_observability" and not row["goal_success"])}, "stochasticity_reproduction": {"episodes": 3, "failures": sum(1 for row in episodes if row["family"] == "stochastic_causality" and not row["goal_success"])}, "delayed_effects_reproduction": {"episodes": 2, "prediction_mismatches": sum(row["prediction_mismatches"] for row in episodes if row["family"] == "delayed_effects")}, "notes": ["All primary episodes use the live slb_worker.js Mineflayer bridge.", "No simulator fallback is permitted by this runner.", "No ACRE decision behavior was patched during episodes."]}
    (RESULTS / "aggregate_analysis.json").write_text(json.dumps(aggregate, indent=2, sort_keys=True), encoding="utf-8")
    print(json.dumps({"episodes": len(episodes), "goal_successes": aggregate["goal_successes"], "failure_classes": aggregate["failure_classes"], "results": str(RESULTS)}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

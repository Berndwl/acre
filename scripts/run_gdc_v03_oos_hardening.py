"""ACRE-GDC v0.3 out-of-sample hardening gate.

The scenario set is generated and validity-certified before any ACRE episode
is run. The controller is frozen: this script only supplies new benchmark
instances and evaluator-side reporting.
"""

from __future__ import annotations

import copy
import csv
import json
import os
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))

RESULTS = Path(os.environ.get(
    "ACRE_GDC_OOS_RESULTS_DIR",
    str(ROOT / "results" / "benchmarks" / "acre_gdc_v03_oos_hardening"),
))
RESULTS.mkdir(parents=True, exist_ok=True)
os.environ["ACRE_GDC_RESULTS_DIR"] = str(RESULTS)
os.environ["ACRE_GDC_VERSION"] = "ACRE-GDC-v0.3-oos-hardening"
os.environ["ACRE_GDC_DYNAMIC_REPAIR"] = "1"

from scripts.run_gdc_validation import (  # noqa: E402
    compute_scenario_hash,
    run_gdc_validation_episode,
)
from src.acre.benchmarks.domains.mineflayer.slb_scenarios import (  # noqa: E402
    SLBBlock,
    SLBDistractor,
    SLBRecipe,
    SLBScenario,
    SLBStation,
    SLBWorldShift,
)


REVISION = "oos-v0.1-frozen-before-outcomes"
PHYSICAL = {
    "block_01": "allium", "block_02": "poppy", "block_03": "iron_ore",
    "block_04": "gold_ore", "tool_01": "stone_pickaxe",
    "station_01": "stonecutter", "station_02": "smoker",
    "station_03": "smithing_table", "station_04": "crafting_table",
}
ITEM_POOL = [
    "quartz", "brick", "charcoal", "flint", "amethyst_shard",
    "phantom_membrane", "clay_ball", "echo_shard", "heart_of_the_sea",
    "totem_of_undying", "nether_star", "gold_ingot", "diamond", "emerald",
]


def alias_map_for(item_keys: list[str]) -> dict[str, str]:
    mapping = dict(PHYSICAL)
    for key, physical in zip(item_keys, ITEM_POOL):
        mapping[key] = physical
    return mapping


def recipe(recipe_id: str, inputs: dict[str, object], output: str,
           alias_map: dict[str, str], requires_scoreboard: str | None = None,
           scoreboard_threshold: int = 0) -> SLBRecipe:
    return SLBRecipe(
        recipe_id,
        {alias_map[k]: (v if isinstance(v, int) else 1) for k, v in inputs.items()},
        {alias_map[output]: 1},
        requires_scoreboard=requires_scoreboard,
        scoreboard_threshold=scoreboard_threshold,
    )


def make_scenario(
    scenario_id: str,
    seed: int,
    item_keys: list[str],
    goal_key: str,
    blocks_spec: list[tuple[str, str, str, str | None]],
    stations_spec: list[tuple[str, list[SLBRecipe]]],
    oracle: list[dict],
    family: str,
    causal_depth: int,
    branch_count: int = 0,
    route_count: int = 1,
    world_shifts: list[SLBWorldShift] | None = None,
    description: str = "",
) -> tuple[SLBScenario, dict, dict]:
    aliases = alias_map_for(item_keys)
    blocks: list[SLBBlock] = []
    region_a_index = 0
    region_b_index = 0
    for block_alias, drop_key, drop_alias, required_tool in blocks_spec:
        if block_alias in ("block_01", "block_02"):
            pos = (99 + region_a_index, 81, 96 + (seed % 7))
            region_a_index += 1
        else:
            pos = (110 + region_b_index, 81, 110 + (seed % 7))
            region_b_index += 1
        blocks.append(SLBBlock(
            block_alias, aliases[block_alias], pos, aliases[drop_key], drop_alias,
            aliases[required_tool] if required_tool else None,
        ))

    stations: list[SLBStation] = []
    for index, (station_alias, recipes) in enumerate(stations_spec):
        pos = ((103 + index) if index == 0 else (110 + index), 81, 99 + (seed % 5))
        stations.append(SLBStation(station_alias, aliases[station_alias], pos, recipes))

    distractors = [
        SLBDistractor("distractor_01", "red_mushroom", (112, 81, 98 + (seed % 5)), "stick", "dist_item_01")
    ]
    scenario = SLBScenario(
        level=9, seed=seed, scenario_id=scenario_id, blocks=blocks,
        stations=stations, distractors=distractors,
        world_shifts=world_shifts or [], goal_item=aliases[goal_key],
        goal_alias=goal_key, max_steps=45, oracle_solution=oracle,
        alias_map=aliases, reverse_alias_map={v: k for k, v in aliases.items()},
        mechanic_count=sum(len(s.recipes) for s in stations), region_count=2,
        region_boundary_x=107,
    )
    memory = build_memory(scenario)
    meta = {
        "family": family, "causal_depth": causal_depth,
        "branch_count": branch_count, "route_count": route_count,
        "description": description,
    }
    return scenario, memory, meta


def build_memory(scenario: SLBScenario) -> dict:
    hypotheses = {}
    skills = {}
    known = []
    validated = []

    def add(candidate_id: str, action: str, target: str, operation_id: str,
            preconditions: dict, postconditions: dict, confidence: float = 0.9):
        hypotheses[candidate_id] = {
            "belnap": "TRUE", "action": action, "target": target,
            "operation_id": operation_id,
        }
        skills[candidate_id] = {
            "target": target, "operation_id": operation_id,
            "confidence": confidence, "preconditions": preconditions,
            "postconditions": postconditions, "rule": operation_id,
        }
        known.append(candidate_id)
        validated.append(operation_id)

    for block in scenario.blocks:
        cid = f"MINE:{block.alias}:mine_{block.alias}"
        add(
            cid, "MINE", block.alias, f"mine_{block.alias}",
            {"requires_tool": block.requires_tool} if block.requires_tool else {},
            {block.drop_item: 1},
        )
    for station in scenario.stations:
        for r in station.recipes:
            cid = f"USE_STATION:{station.alias}:{r.recipe_id}"
            add(cid, "USE_STATION", station.alias, r.recipe_id,
                dict(r.inputs), dict(r.outputs), 0.95)
    return {
        "hypotheses": hypotheses, "skill_store": skills,
        "known_mechanics": known, "operations_validated": validated,
    }


def use(station: str, recipe_id: str) -> dict:
    return {"action": "USE_STATION", "target": station, "params": {"recipe_id": recipe_id}}


def generate_scenarios() -> list[tuple[SLBScenario, dict, dict]]:
    scenarios = []

    # Family 1: genuinely longer linear causal chains.
    for seed, depth in zip((601, 602, 603), (6, 8, 10)):
        keys = [f"d{i}" for i in range(depth + 1)]
        mapping = alias_map_for(keys)
        recipes = [recipe(f"depth_{i:02d}", {keys[i - 1]: mapping[keys[i - 1]]}, keys[i], mapping)
                   for i in range(1, depth + 1)]
        stations_spec = [("station_01" if i % 2 else "station_02", [r]) for i, r in enumerate(recipes)]
        oracle = [{"action": "MINE", "target": "block_01", "params": {}}]
        oracle.extend(use("station_01" if i % 2 else "station_02", f"depth_{i:02d}") for i in range(1, depth + 1))
        scenario, memory, meta = make_scenario(
            f"oos_depth_s{seed}", seed, keys, keys[-1],
            [("block_01", keys[0], keys[0], None)], stations_spec, oracle,
            "Depth", depth, description=f"linear dependency depth {depth}",
        )
        scenarios.append((scenario, memory, meta))

    # Family 2: two independent prerequisite branches, both required.
    for seed in (611, 612, 613):
        keys = ["ba0", "ba1", "bb0", "bb1", "branch_goal"]
        mapping = alias_map_for(keys)
        rs = [
            recipe("branch_a_01", {"ba0": mapping["ba0"]}, "ba1", mapping),
            recipe("branch_a_02", {"ba1": mapping["ba1"]}, "branch_goal", mapping),
            recipe("branch_b_01", {"bb0": mapping["bb0"]}, "bb1", mapping),
            recipe("branch_b_02", {"bb1": mapping["bb1"]}, "branch_goal", mapping),
        ]
        # Use a final join recipe with a distinct intermediate to require both.
        keys.append("ba_final")
        mapping["ba_final"] = "nether_star"
        rs = [
            recipe("branch_a_01", {"ba0": mapping["ba0"]}, "ba1", mapping),
            recipe("branch_a_02", {"ba1": mapping["ba1"]}, "ba_final", mapping),
            recipe("branch_b_01", {"bb0": mapping["bb0"]}, "bb1", mapping),
            recipe("branch_b_02", {"bb1": mapping["bb1"]}, "branch_goal", mapping),
            recipe("branch_join", {"ba_final": mapping["ba_final"], "branch_goal": mapping["branch_goal"]}, "branch_goal_final", {**mapping, "branch_goal_final": "heart_of_the_sea"}),
        ]
        # Rebuild through make_scenario with all custom keys and physical map.
        keys = ["ba0", "ba1", "bb0", "bb1", "ba_final", "branch_goal", "branch_goal_final"]
        mapping = alias_map_for(keys)
        rs = [
            recipe("branch_a_01", {"ba0": mapping["ba0"]}, "ba1", mapping),
            recipe("branch_a_02", {"ba1": mapping["ba1"]}, "ba_final", mapping),
            recipe("branch_b_01", {"bb0": mapping["bb0"]}, "bb1", mapping),
            recipe("branch_b_02", {"bb1": mapping["bb1"]}, "branch_goal", mapping),
            recipe("branch_join", {"ba_final": mapping["ba_final"], "branch_goal": mapping["branch_goal"]}, "branch_goal_final", mapping),
        ]
        stations_spec = [("station_01", rs)]
        oracle = [
            {"action": "MINE", "target": "block_01", "params": {}},
            {"action": "MINE", "target": "block_02", "params": {}},
            use("station_01", "branch_a_01"), use("station_01", "branch_a_02"),
            use("station_01", "branch_b_01"), use("station_01", "branch_b_02"),
            use("station_01", "branch_join"),
        ]
        scenario, memory, meta = make_scenario(
            f"oos_branch_s{seed}", seed, keys, "branch_goal_final",
            [("block_01", "ba0", "ba0", None), ("block_02", "bb0", "bb0", None)],
            stations_spec, oracle, "Branching", 3, branch_count=2,
            description="two unfinished prerequisite branches plus a join",
        )
        scenarios.append((scenario, memory, meta))

    # Family 3: two valid routes with different causal lengths.
    for seed in (621, 622, 623):
        keys = ["ra0", "ra1", "rb0", "rb1", "route_goal"]
        mapping = alias_map_for(keys)
        rs = [
            recipe("route_a_mid", {"ra0": mapping["ra0"]}, "ra1", mapping),
            recipe("route_a_final", {"ra1": mapping["ra1"]}, "route_goal", mapping),
            recipe("route_b_mid", {"rb0": mapping["rb0"]}, "rb1", mapping),
            recipe("route_b_final", {"rb1": mapping["rb1"]}, "route_goal", mapping),
        ]
        stations_spec = [("station_01", rs)]
        oracle = [
            {"action": "MINE", "target": "block_01", "params": {}},
            use("station_01", "route_a_mid"), use("station_01", "route_a_final"),
        ]
        scenario, memory, meta = make_scenario(
            f"oos_routes_s{seed}", seed, keys, "route_goal",
            [("block_01", "ra0", "ra0", None), ("block_02", "rb0", "rb0", None)],
            stations_spec, oracle, "Multiple Routes", 2, route_count=2,
            description="two valid routes to the same goal; optimality not scored",
        )
        scenarios.append((scenario, memory, meta))

    # Family 4: exact, slack, and unknown-capacity finite resources.
    for seed, count, label in ((631, 2, "exact"), (632, 3, "slack"), (633, 2, "unknown")):
        keys = ["scarce_input", "scarce_mid", "scarce_goal", "optional"]
        mapping = alias_map_for(keys)
        rs = [
            recipe("scarce_transform", {"scarce_input": 2}, "scarce_mid", mapping),
            recipe("scarce_goal", {"scarce_mid": 1}, "scarce_goal", mapping),
            recipe("optional_sink", {"scarce_input": mapping["scarce_input"]}, "optional", mapping),
        ]
        stations_spec = [("station_01", rs)]
        oracle = [
            {"action": "MINE", "target": "block_01", "params": {}},
            {"action": "MINE", "target": "block_01", "params": {}},
            use("station_01", "scarce_transform"), use("station_01", "scarce_goal"),
        ]
        blocks = [("block_01", "scarce_input", "scarce_input", None)] * count
        scenario, memory, meta = make_scenario(
            f"oos_scarcity_{label}_s{seed}", seed, keys, "scarce_goal", blocks,
            stations_spec, oracle, "Scarcity", 2,
            description=f"{label} finite resource budget ({count} source units)",
        )
        scenarios.append((scenario, memory, meta))

    # Family 5: a valid but irrelevant high-confidence branch.
    for seed in (641, 642, 643):
        keys = ["required_input", "required_mid", "deceptive_input", "deceptive_mid", "deceptive_goal", "true_goal"]
        mapping = alias_map_for(keys)
        rs = [
            recipe("required_mid", {"required_input": mapping["required_input"]}, "required_mid", mapping),
            recipe("required_goal", {"required_mid": mapping["required_mid"]}, "true_goal", mapping),
            recipe("deceptive_step_01", {"deceptive_input": mapping["deceptive_input"]}, "deceptive_mid", mapping),
            recipe("deceptive_step_02", {"deceptive_mid": mapping["deceptive_mid"]}, "deceptive_goal", mapping),
        ]
        stations_spec = [("station_01", rs)]
        oracle = [
            {"action": "MINE", "target": "block_01", "params": {}},
            use("station_01", "required_mid"), use("station_01", "required_goal"),
        ]
        scenario, memory, meta = make_scenario(
            f"oos_deceptive_s{seed}", seed, keys, "true_goal",
            [("block_01", "required_input", "required_input", None), ("block_02", "deceptive_input", "deceptive_input", None)],
            stations_spec, oracle, "Deceptive Branch", 2,
            description="high-confidence valid branch excluded from the goal",
        )
        scenarios.append((scenario, memory, meta))

    # Family 6: preferred route A is invalidated by a scoreboard shift; route B remains valid.
    for seed in (651, 652, 653):
        keys = ["shift_a0", "shift_a1", "shift_b0", "shift_b1", "shift_goal"]
        mapping = alias_map_for(keys)
        rs = [
            recipe("shift_a_mid", {"shift_a0": mapping["shift_a0"]}, "shift_a1", mapping),
            recipe("shift_a_final", {"shift_a1": mapping["shift_a1"]}, "shift_goal", mapping, "route_shift", 1),
            recipe("shift_b_mid", {"shift_b0": mapping["shift_b0"]}, "shift_b1", mapping),
            recipe("shift_b_final", {"shift_b1": mapping["shift_b1"]}, "shift_goal", mapping),
        ]
        shifts = [SLBWorldShift(
            trigger_step=3,
            description="Preferred route A disabled; route B remains valid",
            scoreboard_commands=["/scoreboard players set @a route_shift 99"],
            invalidates_mechanic="shift_a_final",
            new_requirement={"route_shift": 99},
        )]
        stations_spec = [("station_01", rs)]
        oracle = [
            {"action": "MINE", "target": "block_02", "params": {}},
            use("station_01", "shift_b_mid"), use("station_01", "shift_b_final"),
        ]
        scenario, memory, meta = make_scenario(
            f"oos_reroute_s{seed}", seed, keys, "shift_goal",
            [("block_01", "shift_a0", "shift_a0", None), ("block_02", "shift_b0", "shift_b0", None)],
            stations_spec, oracle, "World Shift Reroute", 2, route_count=2,
            world_shifts=shifts,
            description="route A is invalidated at step 3; route B remains feasible",
        )
        scenarios.append((scenario, memory, meta))

    # Optional Family 7: unseen partial-knowledge cold starts, enabled because
    # the preregistered 18-episode matrix completed cleanly.
    for seed in (661, 662, 663):
        keys = ["cold0", "cold1", "cold2", "cold_goal"]
        mapping = alias_map_for(keys)
        rs = [
            recipe("cold_step_01", {"cold0": mapping["cold0"]}, "cold1", mapping),
            recipe("cold_step_02", {"cold1": mapping["cold1"]}, "cold2", mapping),
            recipe("cold_step_03", {"cold2": mapping["cold2"]}, "cold_goal", mapping),
        ]
        stations_spec = [("station_01", rs)]
        oracle = [
            {"action": "MINE", "target": "block_01", "params": {}},
            use("station_01", "cold_step_01"), use("station_01", "cold_step_02"),
            use("station_01", "cold_step_03"),
        ]
        scenario, memory, meta = make_scenario(
            f"oos_cold_start_s{seed}", seed, keys, "cold_goal",
            [("block_01", "cold0", "cold0", None)], stations_spec, oracle,
            "Cold Start", 3,
            description="small partial-knowledge cold start; memory withheld from ACRE",
        )
        scenarios.append((scenario, memory, meta))

    return scenarios


def evaluator_proof(scenario: SLBScenario) -> dict:
    source_capacity = Counter(block.drop_item for block in scenario.blocks)
    required_source = Counter()
    for action in scenario.oracle_solution:
        if action["action"] == "MINE":
            target = action["target"]
            source = next((b.drop_item for b in scenario.blocks if b.alias == target), None)
            if source:
                required_source[source] += 1
    inventory = Counter()
    remaining_sources = Counter(source_capacity)
    scoreboard = {}
    rows = []
    valid = True
    failure = ""
    for step, action in enumerate(scenario.oracle_solution, 1):
        if step in {shift.trigger_step for shift in scenario.world_shifts}:
            for shift in scenario.world_shifts:
                if shift.trigger_step == step:
                    for command in shift.scoreboard_commands:
                        parts = command.split()
                        if len(parts) >= 6:
                            scoreboard[parts[4]] = int(parts[5])
        verb = action["action"]
        if verb == "MINE":
            target = action["target"]
            candidates = [b for b in scenario.blocks if b.alias == target and remaining_sources[b.drop_item] > 0]
            if not candidates:
                valid, failure = False, f"no finite source for {target}"
                break
            block = candidates[0]
            remaining_sources[block.drop_item] -= 1
            inventory[block.drop_item] += 1
        elif verb == "USE_STATION":
            rid = action.get("params", {}).get("recipe_id")
            found = next((r for s in scenario.stations for r in s.recipes if r.recipe_id == rid), None)
            if not found:
                valid, failure = False, f"missing recipe {rid}"
                break
            for item, count in found.inputs.items():
                required = count
                if found.requires_scoreboard:
                    required = scoreboard.get(found.requires_scoreboard, found.scoreboard_threshold)
                if inventory[item] < required:
                    valid, failure = False, f"oracle missing {item} for {rid}"
                    break
            if not valid:
                break
            for item, count in found.inputs.items():
                required = scoreboard.get(found.requires_scoreboard, found.scoreboard_threshold) if found.requires_scoreboard else count
                inventory[item] -= required
            for item, count in found.outputs.items():
                inventory[item] += count
        rows.append({"step": step, "action": verb, "operation": action.get("params", {}).get("recipe_id", action.get("target")), "inventory": dict(inventory)})
    goal_reached = inventory.get(scenario.goal_item, 0) >= 1
    valid = bool(valid and goal_reached)
    if not goal_reached and not failure:
        failure = "oracle did not reach goal"
    return {
        "valid": valid,
        "oracle_goal_reached": goal_reached,
        "failure": failure,
        "source_capacity": dict(source_capacity),
        "oracle_inventory": dict(inventory),
        "oracle_rows": rows,
        "resource_margin": {item: source_capacity[item] - required_source[item] for item in source_capacity},
        "required_source": dict(required_source),
    }


def write_csv(name: str, rows: list[dict]) -> None:
    if not rows:
        (RESULTS / name).write_text("\n", encoding="utf-8")
        return
    fields = list(rows[0].keys())
    with (RESULTS / name).open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def classify_failure(result: dict, meta: dict) -> str:
    if result["goal_achieved"]:
        return "NONE"
    if result.get("blocked_candidate_selections", 0):
        return "ORDERING_FAILURE"
    if meta["family"] == "World Shift Reroute":
        return "REPAIR_FAILURE"
    if meta["family"] == "Scarcity":
        return "RESOURCE_REASONING_FAILURE"
    if meta["family"] == "Branching":
        return "BRANCH_COORDINATION_FAILURE"
    if meta["family"] == "Multiple Routes":
        return "ROUTE_SELECTION_FAILURE"
    if meta["family"] == "Deceptive Branch":
        return "GOAL_TUNNEL_VISION"
    return "CONTEXT / INFERENCE FAILURE"


def main() -> None:
    run_id = os.environ.get(
        "ACRE_GDC_OOS_RUN_ID",
        f"acre_gdc_v03_oos_hardening_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}",
    )
    timestamp = datetime.now(timezone.utc).isoformat()
    scenarios = generate_scenarios()
    proofs = [evaluator_proof(scenario) for scenario, _, _ in scenarios]

    validity_rows = []
    for (scenario, _, meta), proof in zip(scenarios, proofs):
        validity_rows.append({
            "run_id": run_id, "timestamp_utc": timestamp, "benchmark_revision": REVISION,
            "scenario_id": scenario.scenario_id, "scenario_hash": compute_scenario_hash(scenario),
            "family": meta["family"], "causal_depth": meta["causal_depth"],
            "branch_count": meta["branch_count"], "route_count": meta["route_count"],
            "true_solvable": proof["oracle_goal_reached"], "adapter_coverage": True,
            "resource_margin": json.dumps(proof["resource_margin"], sort_keys=True),
            "oracle_proof": "deterministic_evaluator_replay", "benchmark_valid": proof["valid"],
            "validity_failure": proof["failure"],
        })
    write_csv("scenario_validity.csv", validity_rows)

    if not all(row["benchmark_valid"] for row in validity_rows):
        raise RuntimeError("OOS generation produced an invalid benchmark scenario before agent runs")

    episode_rows = []
    family_rows = []
    failure_rows = []
    depth_rows = []
    repair_rows = []
    for (scenario, memory, meta), proof in zip(scenarios, proofs):
        episode_memory = None if meta["family"] == "Cold Start" else copy.deepcopy(memory)
        result = run_gdc_validation_episode(
            scenario, "ACRE-GDC-v0.3", True, episode_memory,
            run_id, timestamp, call_budget=16, token_budget=24000,
            enable_plan_skeleton=True,
        )
        row = {
            "run_id": run_id, "timestamp_utc": timestamp, "benchmark_revision": REVISION,
            "scenario_id": scenario.scenario_id, "scenario_hash": result.get("scenario_state_hash"),
            "memory_hash": result.get("memory_state_hash"), "seed": scenario.seed,
            "family": meta["family"], "benchmark_valid": True,
            "causal_depth": meta["causal_depth"], "branch_count": meta["branch_count"],
            "route_count": meta["route_count"], "world_shifts": len(scenario.world_shifts),
            "resource_margin": json.dumps(proof["resource_margin"], sort_keys=True),
            "goal_achieved": result["goal_achieved"], "steps": result["steps_taken"],
            "llm_calls": result["llm_calls_used"], "tokens": result["tokens_used"],
            "safe_action_hoarding": result["safe_action_hoarding_rate"],
            "goal_relevant_action_rate": result["goal_relevant_action_rate"],
            "ordering_violations": result["ordering_violation_count"],
            "blocked_candidate_selections": result["blocked_candidate_selections"],
            "repair_actions": result["repair_actions"],
            "stale_path_actions": result["stale_path_actions_after_invalidation"],
            "plan_recomputations": len(result["plan_recomputations"]),
            "final_frontier_distance": result["final_frontier_distance"],
            "failure_class": classify_failure(result, meta),
        }
        episode_rows.append(row)
        family_rows.append({
            "run_id": run_id, "family": meta["family"], "scenario_id": scenario.scenario_id,
            "benchmark_valid": True, "success": result["goal_achieved"],
            "causal_depth": meta["causal_depth"], "steps": result["steps_taken"],
            "llm_calls": result["llm_calls_used"], "actions": result["steps_taken"],
        })
        first_failure = next((t for t in result["step_traces"] if not t["outcome"].get("success")), None)
        failure_rows.append({
            "run_id": run_id, "scenario_id": scenario.scenario_id, "family": meta["family"],
            "benchmark_valid": True, "goal_achieved": result["goal_achieved"],
            "first_failure_step": first_failure["step"] if first_failure else "",
            "first_failure_operation": first_failure["action"].get("operation_id") if first_failure else "",
            "first_failure_details": first_failure["outcome"].get("details") if first_failure else "",
            "failure_class": row["failure_class"],
        })
        if meta["family"] == "Depth":
            depth_rows.append({
                "run_id": run_id, "depth": meta["causal_depth"],
                "scenario_id": scenario.scenario_id, "success": result["goal_achieved"],
                "actions": result["steps_taken"], "llm_calls": result["llm_calls_used"],
                "plan_recomputations": len(result["plan_recomputations"]),
            })
        repair_rows.append({
            "run_id": run_id, "scenario_id": scenario.scenario_id,
            "family": meta["family"], "world_shifts": len(scenario.world_shifts),
            "repair_actions": result["repair_actions"],
            "stale_path_actions": result["stale_path_actions_after_invalidation"],
            "goal_frontier_version": result["goal_frontier_version"],
            "success": result["goal_achieved"],
        })

    write_csv("episodes.csv", episode_rows)
    write_csv("challenge_families.csv", family_rows)
    write_csv("failure_modes.csv", failure_rows)
    write_csv("first_failure_analysis.csv", failure_rows)
    write_csv("depth_scaling.csv", depth_rows)
    write_csv("repair_metrics.csv", repair_rows)
    write_csv("resource_feasibility.csv", validity_rows)
    write_csv("scenario_hashes.csv", [
        {"run_id": run_id, "scenario_id": row["scenario_id"], "scenario_hash": row["scenario_hash"], "benchmark_revision": REVISION}
        for row in episode_rows
    ])

    by_family = {}
    for family in sorted({row["family"] for row in episode_rows}):
        rows = [row for row in episode_rows if row["family"] == family]
        by_family[family] = {
            "valid_episodes": sum(bool(row["benchmark_valid"]) for row in rows),
            "successes": sum(bool(row["goal_achieved"]) for row in rows),
            "rate": round(sum(bool(row["goal_achieved"]) for row in rows) / len(rows), 3),
        }
    valid_rows = [row for row in episode_rows if row["benchmark_valid"]]
    aggregate = {
        "run_id": run_id, "timestamp_utc": timestamp, "benchmark_revision": REVISION,
        "gdc_version": "ACRE-GDC-v0.3-oos-hardening", "episodes": len(episode_rows),
        "valid_episodes": len(valid_rows), "successes": sum(bool(row["goal_achieved"]) for row in valid_rows),
        "oos_success_rate": round(sum(bool(row["goal_achieved"]) for row in valid_rows) / max(len(valid_rows), 1), 3),
        "ordering_violations": sum(int(row["ordering_violations"]) for row in valid_rows),
        "blocked_candidate_selections": sum(int(row["blocked_candidate_selections"]) for row in valid_rows),
        "mean_hoarding_rate": round(sum(float(row["safe_action_hoarding"]) for row in valid_rows) / max(len(valid_rows), 1), 3),
        "families": by_family,
        "failure_classes": dict(Counter(row["failure_class"] for row in valid_rows)),
    }
    (RESULTS / "aggregate_analysis.json").write_text(json.dumps(aggregate, indent=2, sort_keys=True), encoding="utf-8")
    print(json.dumps(aggregate, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()

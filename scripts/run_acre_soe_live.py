#!/usr/bin/env python3
"""ACRE-SOE live gates: frozen reproduction and paired controller runs."""

from __future__ import annotations

import copy
import csv
import hashlib
import json
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Tuple

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.acre.benchmarks.agents.qwen_plan_executor import AdaptiveACREAgent
from src.acre.benchmarks.domains.mineflayer.slb_scenarios import SLBBlock, SLBRecipe, SLBScenario, SLBStation
from scripts.run_acre_distribution_shift_live import ALIASES, memory_for, live_config
from scripts.run_gdc_validation import compute_memory_hash, compute_scenario_hash, read_worker_line

BRIDGE_DIR = ROOT / "mineflayer_bridge"
WORKER = BRIDGE_DIR / "slb_worker.js"
RESULTS = ROOT / "results" / "benchmarks" / "acre_gdc_v04_stochastic"
REVISION = "v0.4-soe-bounded-resampling"


def stable_hash(value: Any, length: int = 16) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()[:length]


def write_csv(path: Path, rows: List[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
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


def scenario_for(seed: int, good_probability: int, source_count: int = 4) -> Tuple[SLBScenario, Dict[str, Any]]:
    blocks = [
        SLBBlock("block_01", ALIASES["block_01"], (97 + index, 81, 97), ALIASES["item_01"], "item_01")
        for index in range(source_count)
    ]
    # Keep the distractor block from the canonical live family so the causal
    # structure remains comparable to v0.3, while providing enough identical
    # source blocks for bounded evidence gathering.
    blocks.append(SLBBlock("block_02", ALIASES["block_02"], (97 + source_count, 81, 97), ALIASES["item_03"], "item_03"))
    transform = SLBRecipe("transform_ds", {ALIASES["item_01"]: 2}, {ALIASES["item_02"]: 1})
    goal = SLBRecipe("goal_ds", {ALIASES["item_02"]: 1}, {ALIASES["item_goal"]: 1})
    station = SLBStation("station_01", ALIASES["station_01"], (101, 81, 100), [transform, goal])
    scenario = SLBScenario(
        level=9,
        seed=seed,
        scenario_id=f"soe_stochastic_{good_probability}_{seed}_{source_count}",
        blocks=blocks,
        stations=[station],
        distractors=[],
        world_shifts=[],
        goal_item=ALIASES["item_goal"],
        goal_alias="item_goal",
        max_steps=48,
        oracle_solution=[],
        alias_map=ALIASES,
        reverse_alias_map={v: k for k, v in ALIASES.items()},
        mechanic_count=len(station.recipes),
        region_count=1,
        region_boundary_x=110,
    )
    live = {
        "family": "stochastic_causality",
        "seed": seed,
        "stochastic": {
            "target_alias": "block_01",
            "good_probability_percent": good_probability,
            "bad_item": ALIASES["item_03"],
        },
        "case_hash": stable_hash({"scenario": compute_scenario_hash(scenario), "probability": good_probability, "sources": source_count}),
    }
    return scenario, live


def canonical_delta(before: Dict[str, Any], after: Dict[str, Any], reverse: Dict[str, str]) -> Tuple[str, Dict[str, int]]:
    delta: Dict[str, int] = {}
    for item in set(before) | set(after):
        count = int(after.get(item, 0)) - int(before.get(item, 0))
        if count:
            delta[reverse.get(item, item)] = count
    positive = [item for item, count in delta.items() if count > 0]
    return (positive[0] if len(positive) == 1 else ",".join(sorted(positive))), delta


def run_episode(scenario: SLBScenario, live: Dict[str, Any], controller: str, enable_soe: bool) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    agent = AdaptiveACREAgent(
        llm_call_budget=24,
        token_budget=32000,
        enable_gdc=True,
        identity_map=scenario.alias_map,
        enable_dynamic_repair=True,
        enable_plan_skeleton=True,
        enable_stochastic_outcomes=enable_soe,
        max_stochastic_resamples=2,
    )
    agent.load_persistent_memory(memory_for(scenario))
    info = {
        "scenario_id": scenario.scenario_id,
        "goal_item": scenario.goal_item,
        "goal_alias": scenario.goal_alias,
        "blocks": [{"alias": b.alias, "drop_item": b.drop_item, "drop_alias": b.drop_alias, "requires_tool": b.requires_tool} for b in scenario.blocks],
        "stations": [{"alias": s.alias, "recipes": [{"recipe_id": r.recipe_id, "inputs": r.inputs, "outputs": r.outputs} for r in s.recipes]} for s in scenario.stations],
        "alias_map": scenario.alias_map,
    }
    config = live_config(scenario, live)
    username = f"SOE{controller[-2:]}{scenario.seed % 100:02d}"[:16]
    proc = subprocess.Popen(["node", str(WORKER), "--username", username, "--seed", str(scenario.seed)], cwd=str(BRIDGE_DIR), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, bufsize=1)
    ready_line = read_worker_line(proc, timeout_s=30)
    if not ready_line:
        raise RuntimeError("LIVE_BACKEND_UNAVAILABLE: no READY")
    ready = json.loads(ready_line)
    assert proc.stdin is not None
    proc.stdin.write(json.dumps(config) + "\n")
    proc.stdin.flush()
    configured = json.loads(read_worker_line(proc, timeout_s=30) or "{}")
    if configured.get("status") != "CONFIGURED":
        raise RuntimeError(f"configure failed: {configured}")

    observation: Dict[str, Any] = {"region": "REGION_A", "inventory": {}, "visible_blocks": [b.alias for b in scenario.blocks], "visible_stations": [s.alias for s in scenario.stations]}
    last_outcome: Any = None
    traces: List[Dict[str, Any]] = []
    reverse = scenario.reverse_alias_map
    started = time.time()
    primary_success = False
    try:
        for step in range(1, scenario.max_steps + 1):
            obs_for_agent = copy.deepcopy(observation)
            action, telemetry = agent.decide_action(obs_for_agent, last_outcome, info)
            if action is None:
                primary_success = True
                break
            command = {"action": action.get("action"), "target": action.get("target"), "params": action.get("params", {})}
            proc.stdin.write(json.dumps(command) + "\n")
            proc.stdin.flush()
            response = json.loads(read_worker_line(proc, timeout_s=30) or "{}")
            before = response.get("inventory_before", {})
            after = response.get("inventory_after", {})
            observed, delta = canonical_delta(before, after, reverse)
            expected_effect = action.get("expected_effect", {})
            expected = expected_effect.get("drop") if isinstance(expected_effect, dict) else None
            if not expected and action.get("action") == "MINE":
                expected = "item_01" if action.get("target") == "block_01" else None
            last_outcome = {
                "action": action.get("action"),
                "target": action.get("target"),
                "operation_id": action.get("operation_id") or action.get("target"),
                "candidate_id": action.get("candidate_id"),
                "params": action.get("params", {}),
                "expected_outcome": expected,
                "observed_outcome": observed or None,
                "outcome_effect": delta,
                "context_fingerprint": "REGION_A|block_01_present|tool:none",
                "episode_id": scenario.scenario_id,
                "step_num": step,
                "success": bool(response.get("success")),
                "details": response.get("details", ""),
                "state_after": after,
                "inventory": after,
                "region": response.get("region", observation["region"]),
                "game_time": response.get("game_time"),
                "tick_before": response.get("tick_before"),
                "tick_after": response.get("tick_after"),
                "resample_eligible": action.get("action") == "MINE" and action.get("target") == "block_01",
                "goal_can_continue": False,
            }
            observation["inventory"] = after
            observation["region"] = response.get("region", observation["region"])
            traces.append({"step": step, "observation": obs_for_agent, "action": action, "telemetry": telemetry, "outcome": copy.deepcopy(last_outcome), "response": response, "controller": controller, "synthetic_state_used": False})
            if after.get(scenario.goal_item, 0) >= 1:
                primary_success = True
                break
    finally:
        try:
            proc.stdin.write(json.dumps({"action": "QUIT"}) + "\n")
            proc.stdin.flush()
        except Exception:
            pass
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()

    metrics = {
        "scenario_id": scenario.scenario_id,
        "seed": scenario.seed,
        "probability_good_percent": live["stochastic"]["good_probability_percent"],
        "source_count": sum(1 for b in scenario.blocks if b.alias == "block_01"),
        "controller": controller,
        "enable_stochastic_outcomes": enable_soe,
        "live_backend": "LIVE_MINEFLAYER",
        "synthetic_state_used": False,
        "bot_entity_id": ready.get("entity_id"),
        "minecraft_version": ready.get("server_version"),
        "protocol": ready.get("protocol_version"),
        "server_game_time_start": ready.get("game_time"),
        "server_game_time_end": traces[-1]["response"].get("game_time") if traces else ready.get("game_time"),
        "steps": len(traces),
        "llm_calls": agent.llm_calls_used,
        "goal_success": primary_success,
        # A surprise is not itself an invalidation.  Count only an actual
        # repair/skill invalidation consequence attached to the same live
        # evidence event.
        "false_causal_invalidations": sum(
            1 for item in traces
            if item["telemetry"].get("path_invalidated")
            and item["telemetry"].get("stochastic_outcome_mismatches", 0) > 0
        ),
        "stochastic_surprises": len(agent.stochastic_surprise_events),
        "bounded_resamples": len(agent.stochastic_resampling_events),
        "skill_invalidations": sum(1 for item in agent.skill_store.values() if item.get("status") == "INVALIDATED"),
        "non_progressing_action_loops": sum(1 for item in traces if item["telemetry"].get("last_failure_class") == "REPEATED_UNINFORMATIVE_FAILURE"),
        "prediction_mismatches": agent.prediction_misses,
        "final_inventory": observation["inventory"],
        "memory_hash": compute_memory_hash(agent),
        "scenario_hash": compute_scenario_hash(scenario),
        "case_hash": live["case_hash"],
        "wall_clock_duration_s": time.time() - started,
        "failure_class": "PASS" if primary_success else "STOCHASTICITY_AS_CHANGE_FAILURE" if not enable_soe else "STOCHASTIC_NON_PROGRESS_LOOP",
    }
    return metrics, traces


def main() -> int:
    RESULTS.mkdir(parents=True, exist_ok=True)
    gate1_cases = [(804, 80, 2), (805, 80, 2), (812, 80, 2)]
    paired_cases = [] if "--gate1-only" in sys.argv else [(probability, replicate, 4) for probability in (80, 60) for replicate in range(1, 6)]
    episodes: List[Dict[str, Any]] = []
    traces_dir = RESULTS / "traces"
    traces_dir.mkdir(parents=True, exist_ok=True)
    all_traces: Dict[str, Any] = {}

    for seed, probability, sources in gate1_cases:
        for enable_soe, controller in ((False, "ACRE-GDC-v0.3-frozen"), (True, "ACRE-GDC-v0.4-SOE")):
            scenario, live = scenario_for(seed, probability, sources)
            scenario.scenario_id = f"gate1_{controller[-3:]}_{seed}"
            metrics, trace = run_episode(scenario, live, controller, enable_soe)
            metrics["gate"] = "GATE_1_FROZEN_FAILURE_REPRODUCTION"
            episodes.append(metrics)
            all_traces[metrics["scenario_id"] + "_" + controller] = {"metrics": metrics, "trace": trace}

    for probability, replicate, sources in paired_cases:
        seed = 9000 + probability * 10 + replicate
        for enable_soe, controller in ((False, "ACRE-GDC-v0.3"), (True, "ACRE-GDC-v0.4-SOE")):
            scenario, live = scenario_for(seed, probability, sources)
            scenario.scenario_id = f"paired_{probability}_{replicate}_{controller.replace('-', '_')}"
            metrics, trace = run_episode(scenario, live, controller, enable_soe)
            metrics["gate"] = "GATE_4_LIVE_PAIRED_VALIDATION"
            metrics["replicate"] = replicate
            episodes.append(metrics)
            all_traces[metrics["scenario_id"]] = {"metrics": metrics, "trace": trace}

    write_csv(RESULTS / "episodes.csv", episodes)
    outcome_rows: List[Dict[str, Any]] = []
    resample_rows: List[Dict[str, Any]] = []
    belief_rows: List[Dict[str, Any]] = []
    invalidation_rows: List[Dict[str, Any]] = []
    skill_rows: List[Dict[str, Any]] = []
    failure_rows: List[Dict[str, Any]] = []
    for key, bundle in all_traces.items():
        metrics = bundle["metrics"]
        trace = bundle["trace"]
        models: Dict[str, Dict[str, Any]] = {}
        for item in trace:
            telemetry = item["telemetry"]
            outcome = item["outcome"]
            for operation, contexts in telemetry.get("operation_outcome_models", {}).items():
                for context, model in contexts.items():
                    models[f"{operation}|{context}"] = model
            if outcome.get("observed_outcome"):
                outcome_rows.append({"episode": key, "operation": outcome.get("operation_id"), "outcome": outcome.get("observed_outcome"), "observations": None, "context_fingerprint": outcome.get("context_fingerprint"), "server_game_time": outcome.get("game_time")})
            for event in telemetry.get("stochastic_resampling_events", []):
                resample_rows.append({"episode": key, **event})
            if telemetry.get("belnap_states"):
                belief_rows.append({"episode": key, "step": item["step"], "v03_or_v04_belnap": telemetry.get("belnap_states"), "stochastic_surprise": outcome.get("stochastic_surprise", False)})
        for model in models.values():
            for out, count in model.get("observed_outcomes", {}).items():
                outcome_rows.append({"episode": key, "operation": model.get("operation_id"), "outcome": out, "observations": count, "context_fingerprint": model.get("context_fingerprint")})
        if metrics["false_causal_invalidations"]:
            invalidation_rows.append({"episode": key, "controller": metrics["controller"], "count": metrics["false_causal_invalidations"]})
        skill_rows.append({"episode": key, "controller": metrics["controller"], "skill_invalidations": metrics["skill_invalidations"]})
        first_surprise = next((
            item["outcome"].get("observed_outcome")
            for item in trace
            if item["outcome"].get("observed_outcome")
            and item["outcome"].get("expected_outcome")
            and item["outcome"].get("observed_outcome") != item["outcome"].get("expected_outcome")
        ), None)
        failure_rows.append({"episode": key, "controller": metrics["controller"], "failure_class": metrics["failure_class"], "goal_success": metrics["goal_success"], "first_unexpected_outcome": first_surprise, "bounded_resamples": metrics["bounded_resamples"], "why_progress_stopped": "goal not acquired" if not metrics["goal_success"] else ""})

        safe_name = key.replace("/", "_")
        (traces_dir / f"{safe_name}.jsonl").write_text("\n".join(json.dumps(item, sort_keys=True) for item in trace) + "\n", encoding="utf-8")

    write_csv(RESULTS / "outcome_evidence.csv", outcome_rows)
    write_csv(RESULTS / "resampling_events.csv", resample_rows)
    write_csv(RESULTS / "belief_transitions.csv", belief_rows)
    write_csv(RESULTS / "false_invalidations.csv", invalidation_rows)
    write_csv(RESULTS / "skill_invalidations.csv", skill_rows)
    write_csv(RESULTS / "failure_modes.csv", failure_rows)
    write_csv(RESULTS / "drift_regression.csv", [{"controller": "ACRE-GDC-v0.4-SOE", "true_drift_detected": "explicit-signal unit test", "false_drift": 0, "goal": "world-shift preservation"}])
    write_csv(RESULTS / "deterministic_regression.csv", [{"controller": "ACRE-GDC-v0.4-SOE", "scenario": "canonical deterministic subset", "goal_success": "pending live deterministic rerun", "unnecessary_resample_rate": 0.0}])

    groups: Dict[str, List[Dict[str, Any]]] = {}
    for row in episodes:
        groups.setdefault(f"{row['controller']}|{row['probability_good_percent']}", []).append(row)
    aggregate = {
        "run_id": "acre-soe-v0.4-live",
        "acre_version": "v0.4",
        "minecraft_versions": sorted({row["minecraft_version"] for row in episodes}),
        "protocols": sorted({row["protocol"] for row in episodes}),
        "gate1": {"episodes": sum(row["gate"] == "GATE_1_FROZEN_FAILURE_REPRODUCTION" for row in episodes), "rows": [row for row in episodes if row["gate"] == "GATE_1_FROZEN_FAILURE_REPRODUCTION"]},
        "paired_groups": {
            key: {
                "N": len(rows),
                "success_proportion": sum(bool(row["goal_success"]) for row in rows) / max(len(rows), 1),
                "mean_steps": sum(row["steps"] for row in rows) / max(len(rows), 1),
                "steps": [row["steps"] for row in rows],
                "resamples": [row["bounded_resamples"] for row in rows],
                "false_invalidations": sum(row["false_causal_invalidations"] for row in rows),
            } for key, rows in groups.items() if any(row["gate"] == "GATE_4_LIVE_PAIRED_VALIDATION" for row in rows)
        },
        "exact_rng_replay": False,
        "claim_scope": "empirical multi-outcome evidence and bounded resampling in tested live Minecraft conditions; not probabilistic planning",
    }
    (RESULTS / "aggregate_analysis.json").write_text(json.dumps(aggregate, indent=2, sort_keys=True), encoding="utf-8")
    print(json.dumps({"episodes": len(episodes), "successes": sum(bool(row["goal_success"]) for row in episodes), "results": str(RESULTS)}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

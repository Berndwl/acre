"""
ACRE Action Representation & Loop Escape Hardening Gate Runner.
Executes live targeted validation against local Minecraft Java server on 127.0.0.1:25565.

Target Scope:
- Levels: 2, 4, 5 (L2 tests recipe shadowing; L4/L5 test FAST loop trapping)
- Fresh Seeds: 301, 302, 303
- Primary Budget: 24 calls
- Control Episode: Level 4, Seed 301, Budget: 100 calls
- Agent: Hardened Adaptive ACRE only
"""

import os
import sys
sys.path.insert(0, os.getcwd())
import json
import time
import hashlib
import subprocess
from datetime import datetime, timezone
from typing import Dict, List, Any, Optional

from src.acre.benchmarks.domains.mineflayer.slb_scenarios import generate_slb_scenario, SLBScenario

from src.acre.benchmarks.agents.qwen_plan_executor import AdaptiveACREAgent
from src.acre.core.statuses import FailureClass

BRIDGE_DIR = os.path.join(os.getcwd(), "mineflayer_bridge")
WORKER_SCRIPT = "slb_worker.js"
RESULTS_DIR = os.path.join(os.getcwd(), "results", "benchmarks", "hardening_gate")


def compute_scenario_hash(scenario: SLBScenario) -> str:
    raw = {
        "level": scenario.level,
        "seed": scenario.seed,
        "blocks": [b.alias for b in scenario.blocks],
        "stations": [s.alias for s in scenario.stations],
        "goal": scenario.goal_item,
    }
    return hashlib.sha256(json.dumps(raw, sort_keys=True).encode("utf-8")).hexdigest()[:16]


def scenario_to_worker_config(scenario: SLBScenario) -> Dict[str, Any]:
    blocks = []
    for b in scenario.blocks:
        blocks.append({
            "alias": b.alias,
            "physical_type": b.physical_type,
            "position": list(b.position),
            "drop_item": b.drop_item,
            "drop_alias": b.drop_alias,
            "requires_tool": b.requires_tool,
        })

    distractors = []
    for d in scenario.distractors:
        distractors.append({
            "alias": d.alias,
            "physical_type": d.physical_type,
            "position": list(d.position),
            "drop_item": d.drop_item,
            "drop_alias": d.drop_alias,
        })

    stations = []
    for s in scenario.stations:
        recipes = []
        for r in s.recipes:
            rec = {
                "recipe_id": r.recipe_id,
                "inputs": r.inputs,
                "outputs": r.outputs,
            }
            if r.requires_scoreboard:
                rec["scoreboard_obj"] = r.requires_scoreboard
                rec["scoreboard_name"] = f"#station_{s.alias}"
                rec["scoreboard_threshold"] = r.scoreboard_threshold
            recipes.append(rec)
        stations.append({
            "alias": s.alias,
            "physical_type": s.physical_type,
            "position": list(s.position),
            "recipes": recipes,
        })

    return {
        "type": "CONFIGURE",
        "scenario": {
            "scenario_id": scenario.scenario_id,
            "blocks": blocks,
            "distractors": distractors,
            "stations": stations,
            "goal_item": scenario.goal_item,
            "region_boundary_x": scenario.region_boundary_x,
            "spawn": [100.5, 81.0, 100.5],
        }
    }


def run_hardening_episode(
    scenario: SLBScenario,
    call_budget: int = 24,
    token_budget: int = 36000,
    episode_id: int = 1,
) -> Dict[str, Any]:
    username = f"HACRE_{scenario.seed}"[:16]
    scen_hash = compute_scenario_hash(scenario)

    agent = AdaptiveACREAgent(llm_call_budget=call_budget, token_budget=token_budget)

    # Collect available operations in scenario
    scenario_operations = set()
    for s in scenario.stations:
        for r in s.recipes:
            scenario_operations.add(r.recipe_id)

    print(f"\n{'='*75}")
    print(f"Hardening Episode {episode_id:02d} | Adaptive ACRE (Hardened) | {scenario.scenario_id}")
    print(f"Level {scenario.level}, Seed {scenario.seed} | Budget: {call_budget} calls ({token_budget} tokens)")
    print(f"Goal: {scenario.goal_alias} ({scenario.goal_item}) | Operations: {list(scenario_operations)}")
    print(f"{'='*75}")

    proc = subprocess.Popen(
        ["node", WORKER_SCRIPT, "--username", username, "--seed", str(scenario.seed)],
        cwd=BRIDGE_DIR,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        bufsize=1,
    )

    try:
        ready_line = proc.stdout.readline()
        if not ready_line:
            err = proc.stderr.read()
            return {"status": "ERROR", "error": f"Worker start failed: {err}"}

        ready_data = json.loads(ready_line.strip())
        if ready_data.get("status") != "READY":
            return {"status": "ERROR", "error": f"Unexpected status: {ready_data}"}

        config = scenario_to_worker_config(scenario)
        proc.stdin.write(json.dumps(config) + "\n")
        proc.stdin.flush()

        config_resp = proc.stdout.readline()
        config_data = json.loads(config_resp.strip())
        if config_data.get("status") != "CONFIGURED":
            return {"status": "ERROR", "error": f"Config failed: {config_data}"}

        episode_start = time.time()
        step_traces = []
        last_outcome = None
        goal_achieved = False

        observation = {
            "region": "REGION_A",
            "inventory": {},
            "visible_blocks": [b.alias for b in scenario.blocks if b.position[0] < scenario.region_boundary_x],
            "visible_stations": [s.alias for s in scenario.stations if s.position[0] < scenario.region_boundary_x],
        }

        scenario_info = {
            "goal_item": scenario.goal_item,
            "goal_alias": scenario.goal_alias,
            "blocks": [{"alias": b.alias, "requires_tool": b.requires_tool} for b in scenario.blocks],
            "stations": [{"alias": s.alias, "recipes": [r.recipe_id for r in s.recipes]} for s in scenario.stations],
            "max_steps": scenario.max_steps,
            "oracle_solution": scenario.oracle_solution,
        }

        world_shift_steps = {ws.trigger_step for ws in scenario.world_shifts}

        for step in range(1, scenario.max_steps + 1):
            if step in world_shift_steps:
                for ws in scenario.world_shifts:
                    if ws.trigger_step == step:
                        shift_cmd = {
                            "action": "INJECT_WORLD_SHIFT",
                            "params": {"commands": ws.scoreboard_commands}
                        }
                        proc.stdin.write(json.dumps(shift_cmd) + "\n")
                        proc.stdin.flush()
                        proc.stdout.readline()
                        print(f"  [SHIFT] Step {step:02d}: {ws.description}")

            action_dict, telemetry = agent.decide_action(observation, last_outcome, scenario_info)

            if action_dict is None or action_dict.get("action") is None:
                break

            cmd = {
                "action": action_dict["action"],
                "target": action_dict.get("target", ""),
                "params": action_dict.get("params", {}),
            }
            proc.stdin.write(json.dumps(cmd) + "\n")
            proc.stdin.flush()

            resp_line = proc.stdout.readline()
            if not resp_line:
                break

            resp = json.loads(resp_line.strip())
            server_success = resp.get("success", False)
            inv_after = resp.get("inventory_after", {})
            region = resp.get("region", "REGION_A")

            if region == "REGION_B":
                vis_blocks = [b.alias for b in scenario.blocks if b.position[0] >= scenario.region_boundary_x]
                vis_stations = [s.alias for s in scenario.stations if s.position[0] >= scenario.region_boundary_x]
            else:
                vis_blocks = [b.alias for b in scenario.blocks if b.position[0] < scenario.region_boundary_x]
                vis_stations = [s.alias for s in scenario.stations if s.position[0] < scenario.region_boundary_x]

            observation = {
                "region": region,
                "inventory": inv_after,
                "visible_blocks": vis_blocks,
                "visible_stations": vis_stations,
            }

            status_str = "PASS" if server_success else "FAIL"
            route_str = telemetry.get("route", "???")
            cand_id = telemetry.get("candidate_id", "")
            print(f"  Step {step:02d} | {route_str:<6} | {action_dict['action']:<12} | {cand_id:<32} | {status_str} | Inv: {inv_after}")

            last_outcome = {
                "action": action_dict["action"],
                "target": action_dict.get("target", ""),
                "operation_id": action_dict.get("operation_id"),
                "candidate_id": action_dict.get("candidate_id"),
                "params": action_dict.get("params", {}),
                "success": server_success,
                "details": resp.get("details", ""),
                "inventory_after": inv_after,
                "region": region,
            }

            step_trace = {
                "step": step,
                "candidate_id": cand_id,
                "action": action_dict["action"],
                "target": action_dict.get("target", ""),
                "operation_id": action_dict.get("operation_id"),
                "params": action_dict.get("params", {}),
                "route": route_str,
                "llm_called": telemetry.get("llm_called", False),
                "success": server_success,
                "details": resp.get("details", ""),
                "inventory": inv_after,
                "region": region,
                "failure_class": telemetry.get("last_failure_class", "NONE"),
                "consecutive_failed_fast": telemetry.get("consecutive_failed_fast_actions", 0),
            }
            step_traces.append(step_trace)

            if inv_after.get(scenario.goal_item, 0) >= 1:
                goal_achieved = True
                print(f"\n  *** GOAL ACHIEVED: {scenario.goal_item} in {step} steps! ***")
                break

        wall_ms = int((time.time() - episode_start) * 1000)

        # Summary metrics
        max_consec_failed_fast = agent.max_consecutive_failed_fast_actions_observed
        ops_available = len(scenario_operations)
        ops_proposed = len(agent.operations_proposed.intersection(scenario_operations))
        ops_tested = len(agent.operations_tested.intersection(scenario_operations))
        ops_validated = len(agent.operations_validated.intersection(scenario_operations))
        proposal_recall = (ops_proposed / max(ops_available, 1))

        # Trace export
        os.makedirs(RESULTS_DIR, exist_ok=True)
        trace_file = os.path.join(RESULTS_DIR, f"trace_{scenario.scenario_id}_HACRE_B{call_budget}.jsonl")
        with open(trace_file, "w", encoding="utf-8") as f:
            for st in step_traces:
                f.write(json.dumps(st) + "\n")

        return {
            "episode_id": episode_id,
            "scenario_id": scenario.scenario_id,
            "level": scenario.level,
            "seed": scenario.seed,
            "call_budget": call_budget,
            "token_budget": token_budget,
            "goal_achieved": goal_achieved,
            "steps_taken": len(step_traces),
            "max_steps": scenario.max_steps,
            "llm_calls_used": agent.llm_calls_used,
            "tokens_used": agent.tokens_used,
            "wall_clock_ms": wall_ms,
            "max_consecutive_failed_fast": max_consec_failed_fast,
            "escalation_count": agent.escalation_count,
            "operations_available": ops_available,
            "operations_proposed": ops_proposed,
            "operations_tested": ops_tested,
            "operations_validated": ops_validated,
            "proposal_recall": round(proposal_recall, 3),
            "scenario_hash": scen_hash,
            "trace_file": trace_file,
        }

    finally:
        try:
            proc.stdin.close()
            proc.stdout.close()
            proc.stderr.close()
            proc.terminate()
            proc.wait(timeout=3)
        except Exception:
            pass


def main():
    print("=" * 80)
    print("ACRE ACTION REPRESENTATION & LOOP ESCAPE HARDENING GATE")
    print("Targeted Live Falsification Validation: Levels 2, 4, 5 (Seeds 301, 302, 303)")
    print("=" * 80)

    episodes_config = [
        # Level 2 (Recipe Shadowing Verification)
        (2, 301, 24, 36000),
        (2, 302, 24, 36000),
        (2, 303, 24, 36000),
        # Level 4 (FAST Loop Escape Verification)
        (4, 301, 24, 36000),
        (4, 302, 24, 36000),
        (4, 303, 24, 36000),
        # Level 5 (Multi-Station Stress & Loop Escape)
        (5, 301, 24, 36000),
        (5, 302, 24, 36000),
        (5, 303, 24, 36000),
        # Control: Level 4, Seed 301, Unlimited budget (100 calls)
        (4, 301, 100, 150000),
    ]

    results = []
    ep_id = 1
    for lvl, seed, c_bud, t_bud in episodes_config:
        scen = generate_slb_scenario(lvl, seed)
        res = run_hardening_episode(scen, call_budget=c_bud, token_budget=t_bud, episode_id=ep_id)
        results.append(res)
        ep_id += 1
        time.sleep(1)

    # Save summary CSV
    os.makedirs(RESULTS_DIR, exist_ok=True)
    csv_file = os.path.join(RESULTS_DIR, "hardening_gate_results.csv")
    with open(csv_file, "w", encoding="utf-8") as f:
        keys = [
            "episode_id", "scenario_id", "level", "seed", "call_budget", "token_budget",
            "goal_achieved", "steps_taken", "max_steps", "llm_calls_used", "tokens_used",
            "max_consecutive_failed_fast", "escalation_count",
            "operations_available", "operations_proposed", "operations_tested", "operations_validated",
            "proposal_recall", "scenario_hash", "wall_clock_ms"
        ]
        f.write(",".join(keys) + "\n")
        for r in results:
            row = [str(r.get(k, "")) for k in keys]
            f.write(",".join(row) + "\n")

    print("\n" + "=" * 80)
    print("HARDENING GATE SUMMARY TABLE")
    print("=" * 80)
    print(f"{'Scen':<12} | {'Lvl':<3} | {'Seed':<4} | {'Budget':<6} | {'Goal':<5} | {'Steps':<5} | {'MaxFailedFAST':<13} | {'Escalations':<11} | {'OpRecall':<8}")
    print("-" * 80)
    for r in results:
        print(f"{r['scenario_id']:<12} | {r['level']:<3} | {r['seed']:<4} | {r['call_budget']:<6} | {str(r['goal_achieved']):<5} | {r['steps_taken']:<5} | {r['max_consecutive_failed_fast']:<13} | {r['escalation_count']:<11} | {r['proposal_recall']:<8}")

    print(f"\nResults exported to: {csv_file}")


if __name__ == "__main__":
    main()

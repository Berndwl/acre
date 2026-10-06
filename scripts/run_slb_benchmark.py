"""
ACRE-MF Strong Live Baseline Benchmark (MF-SLB) v0.1
Main Benchmark Runner -- Phase A: Architecture Comparison

Runs 100 primary live episodes:
  5 difficulty levels x 5 paired seeds x 4 agents
  at budget=10 LLM calls, 16000 token budget

Backend: LIVE_MINEFLAYER (127.0.0.1:25565)
State Authority: MINECRAFT SERVER
ACRE Core: FROZEN
"""

import os
import sys
import json
import csv
import time
import socket
import hashlib
import subprocess
from datetime import datetime
from typing import Dict, List, Any, Optional, Tuple

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from src.acre.benchmarks.domains.mineflayer.slb_scenarios import (
    generate_slb_scenario, get_all_slb_scenarios, SLBScenario
)
from src.acre.benchmarks.agents.qwen_plan_executor import (
    QwenPlanExecutor, QwenRawMemoryAgent, OracleAgent, AdaptiveACREAgent
)

# --- Configuration --------------------------------------------------------------

RESULTS_DIR = os.path.join(ROOT_DIR, "results", "benchmarks", "mineflayer_strong_live_baseline")
os.makedirs(RESULTS_DIR, exist_ok=True)

BRIDGE_DIR = os.path.join(ROOT_DIR, "mineflayer_bridge")
WORKER_SCRIPT = os.path.join(BRIDGE_DIR, "slb_worker.js")

LEVELS = [1, 2, 3, 4, 5]
SEEDS = [101, 102, 103, 104, 105]
AGENTS = ["Oracle", "Adaptive ACRE", "Qwen Plan+Executor", "Qwen+Raw Memory"]

LLM_CALL_BUDGET = 10
TOKEN_BUDGET = 16000

MC_HOST = "127.0.0.1"
MC_PORT = 25565


# --- Utilities -------------------------------------------------------------------

def check_port(host: str, port: int, timeout: float = 3.0) -> bool:
    """Check if Minecraft server is accepting connections."""
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except (socket.timeout, ConnectionRefusedError, OSError):
        return False


def agent_username(agent_name: str, seed: int) -> str:
    """Generate <=16 char username for agent+seed."""
    short = {
        "Oracle": "ORA",
        "Adaptive ACRE": "ACRE",
        "Qwen Plan+Executor": "QPE",
        "Qwen+Raw Memory": "QRM",
    }
    prefix = short.get(agent_name, "AGT")
    return f"{prefix}_{seed}"[:16]


def create_agent(agent_name: str, scenario: SLBScenario):
    """Instantiate the appropriate agent for this episode."""
    if agent_name == "Oracle":
        return OracleAgent()
    elif agent_name == "Adaptive ACRE":
        return AdaptiveACREAgent(
            llm_call_budget=LLM_CALL_BUDGET,
            token_budget=TOKEN_BUDGET
        )
    elif agent_name == "Qwen Plan+Executor":
        return QwenPlanExecutor(
            llm_call_budget=LLM_CALL_BUDGET,
            token_budget=TOKEN_BUDGET
        )
    elif agent_name == "Qwen+Raw Memory":
        return QwenRawMemoryAgent(
            llm_call_budget=LLM_CALL_BUDGET,
            token_budget=TOKEN_BUDGET
        )
    else:
        raise ValueError(f"Unknown agent: {agent_name}")


def scenario_to_worker_config(scenario: SLBScenario) -> Dict[str, Any]:
    """Convert SLBScenario to JSON config for slb_worker.js."""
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


# --- Episode Runner --------------------------------------------------------------

def run_episode(
    scenario: SLBScenario,
    agent_name: str,
    episode_id: int,
) -> Dict[str, Any]:
    """Run a single live episode and return results."""

    username = agent_username(agent_name, scenario.seed)
    agent = create_agent(agent_name, scenario)

    print(f"\n{'-'*70}")
    print(f"Episode {episode_id:03d} | {agent_name} | {scenario.scenario_id} | L{scenario.level} S{scenario.seed}")
    print(f"Goal: {scenario.goal_alias} ({scenario.goal_item}) | Max steps: {scenario.max_steps}")
    print(f"{'-'*70}")

    # Launch worker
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
        # Wait for READY
        ready_line = proc.stdout.readline()
        if not ready_line:
            err = proc.stderr.read()
            return _fail_result(scenario, agent_name, episode_id, f"Worker start failed: {err}")

        ready_data = json.loads(ready_line.strip())
        if ready_data.get("status") != "READY":
            return _fail_result(scenario, agent_name, episode_id, f"Unexpected status: {ready_data}")

        # Send scenario configuration
        config = scenario_to_worker_config(scenario)
        proc.stdin.write(json.dumps(config) + "\n")
        proc.stdin.flush()

        config_resp = proc.stdout.readline()
        config_data = json.loads(config_resp.strip())
        if config_data.get("status") != "CONFIGURED":
            return _fail_result(scenario, agent_name, episode_id, f"Config failed: {config_data}")

        print(f"  Arena configured: {config_data.get('scenario_id')}")

        # Run episode loop
        episode_start = time.time()
        step_traces = []
        last_outcome = None
        goal_achieved = False

        # Build observation for agent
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
            # Check for world shift injection
            if step in world_shift_steps:
                for ws in scenario.world_shifts:
                    if ws.trigger_step == step:
                        shift_cmd = {
                            "action": "INJECT_WORLD_SHIFT",
                            "params": {"commands": ws.scoreboard_commands}
                        }
                        proc.stdin.write(json.dumps(shift_cmd) + "\n")
                        proc.stdin.flush()
                        shift_resp = json.loads(proc.stdout.readline().strip())
                        print(f"  [SHIFT] Step {step}: {ws.description} -> {shift_resp.get('status')}")

            # Agent decision
            action_dict, telemetry = agent.decide_action(observation, last_outcome, scenario_info)

            if action_dict is None or action_dict.get("action") is None:
                print(f"  Step {step:02d}: Agent returned None, stopping")
                break

            # Send to worker
            cmd = {
                "action": action_dict["action"],
                "target": action_dict.get("target", ""),
                "params": action_dict.get("params", {}),
            }
            proc.stdin.write(json.dumps(cmd) + "\n")
            proc.stdin.flush()

            # Read response
            resp_line = proc.stdout.readline()
            if not resp_line:
                print(f"  Step {step:02d}: Worker died")
                break

            resp = json.loads(resp_line.strip())

            if resp.get("status") == "ERROR":
                print(f"  Step {step:02d}: ERROR: {resp.get('error')}")
                last_outcome = {"success": False, "action": cmd["action"],
                                "target": cmd["target"], "details": resp.get("error", "")}
                continue

            server_success = resp.get("success", False)
            inv_after = resp.get("inventory_after", {})
            region = resp.get("region", "REGION_A")

            # Update observation for next step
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

            last_outcome = {
                "success": server_success,
                "action": cmd["action"],
                "target": cmd["target"],
                "details": resp.get("details", ""),
                "inventory_after": inv_after,
            }

            # Build trace record
            trace = {
                "step": step,
                "agent": agent_name,
                "scenario_id": scenario.scenario_id,
                "action": cmd["action"],
                "target": cmd["target"],
                "success": server_success,
                "details": resp.get("details", ""),
                "wall_latency_ms": resp.get("wall_latency_ms", 0),
                "tick_before": resp.get("tick_before", 0),
                "tick_after": resp.get("tick_after", 0),
                "inventory_after": inv_after,
                "region": region,
                "pos": resp.get("pos", {}),
                "agent_route": telemetry.get("route", ""),
                "agent_llm_called": telemetry.get("llm_called", False),
                "agent_trigger": telemetry.get("trigger", ""),
                "agent_plan_length": telemetry.get("plan_length", 0),
                "llm_calls_used": telemetry.get("llm_calls_used", 0),
                "tokens_used": telemetry.get("tokens_used", 0),
            }
            step_traces.append(trace)

            status = "PASS" if server_success else "FAIL"
            route = telemetry.get("route", "?")
            print(f"  Step {step:02d} | {route:8s} | {cmd['action']:18s} | {cmd['target']:12s} | {status} | Inv: {inv_after}")

            # Check goal
            if inv_after.get(scenario.goal_item, 0) >= 1:
                goal_achieved = True
                print(f"  *** GOAL ACHIEVED at step {step} ***")
                break

        episode_wall_ms = int((time.time() - episode_start) * 1000)

        # Clean up
        proc.stdin.write(json.dumps({"action": "QUIT"}) + "\n")
        proc.stdin.flush()
        proc.wait(timeout=10)

    except Exception as e:
        try:
            proc.kill()
        except Exception:
            pass
        return _fail_result(scenario, agent_name, episode_id, str(e))

    # Compile result
    final_telemetry = {
        "llm_calls_used": step_traces[-1]["llm_calls_used"] if step_traces else 0,
        "tokens_used": step_traces[-1]["tokens_used"] if step_traces else 0,
    }

    result = {
        "episode_id": episode_id,
        "scenario_id": scenario.scenario_id,
        "level": scenario.level,
        "seed": scenario.seed,
        "agent": agent_name,
        "goal_achieved": goal_achieved,
        "steps_taken": len(step_traces),
        "max_steps": scenario.max_steps,
        "wall_clock_ms": episode_wall_ms,
        "llm_calls_used": final_telemetry["llm_calls_used"],
        "tokens_used": final_telemetry["tokens_used"],
        "llm_call_budget": LLM_CALL_BUDGET,
        "token_budget": TOKEN_BUDGET,
        "mechanic_count": scenario.mechanic_count,
        "world_shift_count": len(scenario.world_shifts),
        "distractor_count": len(scenario.distractors),
        "backend": "LIVE_MINEFLAYER",
        "server": f"{MC_HOST}:{MC_PORT}",
        "timestamp": datetime.utcnow().isoformat() + "Z",
    }

    # Save per-episode trace
    trace_path = os.path.join(RESULTS_DIR, f"trace_{scenario.scenario_id}_{agent_name.replace(' ', '_').replace('+', '')}.jsonl")
    with open(trace_path, "w", encoding="utf-8") as f:
        for t in step_traces:
            f.write(json.dumps(t) + "\n")

    return result


def _fail_result(scenario, agent_name, episode_id, error_msg):
    """Return a failure result record."""
    return {
        "episode_id": episode_id,
        "scenario_id": scenario.scenario_id,
        "level": scenario.level,
        "seed": scenario.seed,
        "agent": agent_name,
        "goal_achieved": False,
        "steps_taken": 0,
        "max_steps": scenario.max_steps,
        "wall_clock_ms": 0,
        "llm_calls_used": 0,
        "tokens_used": 0,
        "llm_call_budget": LLM_CALL_BUDGET,
        "token_budget": TOKEN_BUDGET,
        "mechanic_count": scenario.mechanic_count,
        "world_shift_count": len(scenario.world_shifts),
        "distractor_count": len(scenario.distractors),
        "backend": "LIVE_MINEFLAYER",
        "server": f"{MC_HOST}:{MC_PORT}",
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "error": error_msg,
    }


# --- CSV Export ------------------------------------------------------------------

def export_results(all_results: List[Dict[str, Any]]):
    """Export all result CSVs."""
    print(f"\n{'='*70}")
    print(f"EXPORTING RESULTS ({len(all_results)} episodes)")
    print(f"{'='*70}")

    # 1. Main episodes CSV
    episodes_path = os.path.join(RESULTS_DIR, "episodes.csv")
    if all_results:
        fieldnames = [k for k in all_results[0].keys() if k != "error"]
        with open(episodes_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
            writer.writeheader()
            for r in all_results:
                writer.writerow(r)
        print(f"  episodes.csv: {len(all_results)} rows")

    # 2. Agent summary CSV
    agent_summary = []
    for agent in AGENTS:
        agent_results = [r for r in all_results if r["agent"] == agent]
        completed = [r for r in agent_results if r["goal_achieved"]]
        agent_summary.append({
            "agent": agent,
            "episodes": len(agent_results),
            "completed": len(completed),
            "completion_rate": len(completed) / max(len(agent_results), 1),
            "avg_steps": sum(r["steps_taken"] for r in completed) / max(len(completed), 1) if completed else 0,
            "avg_llm_calls": sum(r["llm_calls_used"] for r in agent_results) / max(len(agent_results), 1),
            "avg_tokens": sum(r["tokens_used"] for r in agent_results) / max(len(agent_results), 1),
            "avg_wall_ms": sum(r["wall_clock_ms"] for r in agent_results) / max(len(agent_results), 1),
        })

    agent_path = os.path.join(RESULTS_DIR, "agent_summary.csv")
    with open(agent_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=agent_summary[0].keys())
        writer.writeheader()
        writer.writerows(agent_summary)
    print(f"  agent_summary.csv: {len(agent_summary)} rows")

    # 3. Difficulty breakdown CSV
    difficulty_rows = []
    for level in LEVELS:
        for agent in AGENTS:
            level_agent_results = [r for r in all_results if r["level"] == level and r["agent"] == agent]
            completed = [r for r in level_agent_results if r["goal_achieved"]]
            difficulty_rows.append({
                "level": level,
                "agent": agent,
                "episodes": len(level_agent_results),
                "completed": len(completed),
                "completion_rate": len(completed) / max(len(level_agent_results), 1),
                "avg_steps": sum(r["steps_taken"] for r in completed) / max(len(completed), 1) if completed else 0,
            })

    diff_path = os.path.join(RESULTS_DIR, "difficulty_breakdown.csv")
    with open(diff_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=difficulty_rows[0].keys())
        writer.writeheader()
        writer.writerows(difficulty_rows)
    print(f"  difficulty_breakdown.csv: {len(difficulty_rows)} rows")

    # 4. Paired comparison CSV (ACRE vs Qwen PE on same seed)
    paired_rows = []
    for level in LEVELS:
        for seed in SEEDS:
            acre_r = next((r for r in all_results if r["level"] == level and r["seed"] == seed
                           and r["agent"] == "Adaptive ACRE"), None)
            qpe_r = next((r for r in all_results if r["level"] == level and r["seed"] == seed
                          and r["agent"] == "Qwen Plan+Executor"), None)
            if acre_r and qpe_r:
                paired_rows.append({
                    "level": level,
                    "seed": seed,
                    "scenario_id": acre_r["scenario_id"],
                    "acre_completed": acre_r["goal_achieved"],
                    "qpe_completed": qpe_r["goal_achieved"],
                    "acre_steps": acre_r["steps_taken"],
                    "qpe_steps": qpe_r["steps_taken"],
                    "acre_llm_calls": acre_r["llm_calls_used"],
                    "qpe_llm_calls": qpe_r["llm_calls_used"],
                    "acre_tokens": acre_r["tokens_used"],
                    "qpe_tokens": qpe_r["tokens_used"],
                    "acre_wall_ms": acre_r["wall_clock_ms"],
                    "qpe_wall_ms": qpe_r["wall_clock_ms"],
                })

    if paired_rows:
        paired_path = os.path.join(RESULTS_DIR, "paired_comparison.csv")
        with open(paired_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=paired_rows[0].keys())
            writer.writeheader()
            writer.writerows(paired_rows)
        print(f"  paired_comparison.csv: {len(paired_rows)} rows")

    # 5. World shift analysis CSV
    ws_rows = []
    for r in all_results:
        if r.get("world_shift_count", 0) > 0:
            ws_rows.append({
                "scenario_id": r["scenario_id"],
                "level": r["level"],
                "seed": r["seed"],
                "agent": r["agent"],
                "goal_achieved": r["goal_achieved"],
                "steps_taken": r["steps_taken"],
                "llm_calls_used": r["llm_calls_used"],
            })

    if ws_rows:
        ws_path = os.path.join(RESULTS_DIR, "world_shift_episodes.csv")
        with open(ws_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=ws_rows[0].keys())
            writer.writeheader()
            writer.writerows(ws_rows)
        print(f"  world_shift_episodes.csv: {len(ws_rows)} rows")

    # 6. Oracle solvability CSV
    oracle_rows = []
    for r in all_results:
        if r["agent"] == "Oracle":
            oracle_rows.append({
                "scenario_id": r["scenario_id"],
                "level": r["level"],
                "seed": r["seed"],
                "solvable": r["goal_achieved"],
                "oracle_steps": r["steps_taken"],
            })

    oracle_path = os.path.join(RESULTS_DIR, "oracle_solvability.csv")
    with open(oracle_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=oracle_rows[0].keys())
        writer.writeheader()
        writer.writerows(oracle_rows)
    print(f"  oracle_solvability.csv: {len(oracle_rows)} rows")

    print(f"\nAll CSVs exported to: {RESULTS_DIR}")


# --- Main ------------------------------------------------------------------------

def main():
    print("=" * 80)
    print("ACRE-MF STRONG LIVE BASELINE BENCHMARK (MF-SLB) v0.1")
    print("Phase A: Architecture Comparison")
    print(f"Agents: {', '.join(AGENTS)}")
    print(f"Levels: {LEVELS} | Seeds: {SEEDS}")
    print(f"Budget: {LLM_CALL_BUDGET} LLM calls, {TOKEN_BUDGET} tokens")
    print(f"Server: {MC_HOST}:{MC_PORT}")
    print(f"Backend: LIVE_MINEFLAYER")
    print("=" * 80)

    # 1. Port check
    print("\n[1/4] Checking Minecraft server...")
    if not check_port(MC_HOST, MC_PORT):
        print(f"\nLIVE MINEFLAYER CERTIFICATION ABORTED")
        print(f"Reason: Minecraft server unavailable on {MC_HOST}:{MC_PORT}")
        sys.exit(1)
    print(f"  Server available on {MC_HOST}:{MC_PORT} [OK]")

    # 2. Node check
    print("\n[2/4] Checking Node.js environment...")
    try:
        node_ver = subprocess.check_output(["node", "--version"], text=True).strip()
        print(f"  Node.js: {node_ver} [OK]")
    except Exception as e:
        print(f"  Node.js not found: {e}")
        sys.exit(1)

    # 3. Generate scenarios
    print("\n[3/4] Generating scenarios...")
    all_scenarios = get_all_slb_scenarios()
    print(f"  Generated {len(all_scenarios)} scenarios (5 levels x 5 seeds)")
    for s in all_scenarios:
        print(f"    {s.scenario_id} | L{s.level} S{s.seed} | Goal: {s.goal_alias}={s.goal_item} | "
              f"Mech: {s.mechanic_count} | Shifts: {len(s.world_shifts)} | Steps: {s.max_steps}")

    # 4. Run episodes
    print(f"\n[4/4] Running {len(all_scenarios) * len(AGENTS)} live episodes...")
    all_results = []
    episode_counter = 0

    # Run Oracle first (solvability gate)
    print("\n" + "="*70)
    print("PHASE A.1: ORACLE SOLVABILITY GATE")
    print("="*70)

    oracle_pass = 0
    oracle_fail = 0
    valid_scenarios = []

    for scenario in all_scenarios:
        episode_counter += 1
        result = run_episode(scenario, "Oracle", episode_counter)
        all_results.append(result)

        if result["goal_achieved"]:
            oracle_pass += 1
            valid_scenarios.append(scenario)
        else:
            oracle_fail += 1
            print(f"  !!! Oracle FAILED on {scenario.scenario_id} -- marking INVALID")

    print(f"\nOracle Solvability: {oracle_pass}/{len(all_scenarios)} PASS, {oracle_fail} INVALID")

    if oracle_pass == 0:
        print("ABORT: No valid scenarios (Oracle solved 0)")
        sys.exit(1)

    # Run remaining agents on valid scenarios only
    print("\n" + "="*70)
    print(f"PHASE A.2: BENCHMARK EPISODES ({len(valid_scenarios)} valid scenarios x 3 agents)")
    print("="*70)

    for agent_name in AGENTS[1:]:  # Skip Oracle (already run)
        print(f"\n{'-'*70}")
        print(f"AGENT: {agent_name}")
        print(f"{'-'*70}")

        for scenario in valid_scenarios:
            episode_counter += 1
            result = run_episode(scenario, agent_name, episode_counter)
            all_results.append(result)

            # Brief pause between episodes for server stability
            time.sleep(2)

    # Export results
    export_results(all_results)

    # Final summary
    print("\n" + "=" * 80)
    print("MF-SLB v0.1 PHASE A COMPLETE")
    print("=" * 80)
    print(f"Total episodes: {len(all_results)}")
    print(f"Valid scenarios: {len(valid_scenarios)}/{len(all_scenarios)}")

    for agent in AGENTS:
        agent_results = [r for r in all_results if r["agent"] == agent]
        completed = sum(1 for r in agent_results if r["goal_achieved"])
        total = len(agent_results)
        rate = completed / max(total, 1)
        avg_steps = sum(r["steps_taken"] for r in agent_results if r["goal_achieved"]) / max(completed, 1) if completed else 0
        avg_calls = sum(r["llm_calls_used"] for r in agent_results) / max(total, 1)
        print(f"  {agent:25s} | {completed}/{total} ({rate:.0%}) | Avg steps: {avg_steps:.1f} | Avg LLM calls: {avg_calls:.1f}")

    print(f"\nResults: {RESULTS_DIR}")
    print("=" * 80)


if __name__ == "__main__":
    main()

"""Run the gated ACRE-RL v0.1 live Mineflayer comparison."""

from __future__ import annotations

import csv
import json
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


live = load_module("acre_distribution_shift_live_v01", ROOT / "scripts" / "run_acre_distribution_shift_live.py")
rl = load_module("acre_rl_v01", ROOT / "scripts" / "acre_rl_v01.py")
LinearRanker = rl.LinearRanker
LearnedMinecraftAgent = rl.LearnedMinecraftAgent
assign_splits = rl.assign_splits
load_decisions = rl.load_decisions

RESULTS = ROOT / "results" / "benchmarks" / "acre_rl_v01"


def write_csv(path, rows):
    fields = []
    for row in rows:
        for key in row:
            if key not in fields:
                fields.append(key)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields or ["status"])
        writer.writeheader()
        writer.writerows(rows)


def train_supply_chain_ranker():
    rows = [row for row in load_decisions() if row["domain"] == "supply_chain"]
    assign_splits(rows)
    ranker = LinearRanker(18, "structured", 101)
    train_rows = [r for r in rows if r["split"] == "train" and r["chosen"]]
    ranker.train_rl(train_rows)
    return ranker


def main():
    ranker = train_supply_chain_ranker()
    cases = [
        ("partial_observability", 801),
        ("stochastic_causality", 804),
        ("delayed_effects", 807),
        ("causal_drift", 810),
        ("competing_goals", 811),
    ]
    rows = []
    traces = []
    failures = []
    original_agent = live.AdaptiveACREAgent
    try:
        live.AdaptiveACREAgent = LearnedMinecraftAgent
        for controller in ["ACRE-HAND", "ACRE-RL"]:
            LearnedMinecraftAgent.active_controller = controller
            LearnedMinecraftAgent.active_ranker = None if controller == "ACRE-HAND" else ranker
            for family, seed in cases:
                scenario, live_case = live.make_scenario(family, seed)
                try:
                    metrics, trace = live.run_episode(scenario, live_case, enable_stochastic_outcomes=True)
                    metrics["controller"] = controller
                    metrics["rl_training_domain"] = "supply_chain_only" if controller == "ACRE-RL" else None
                    metrics["learned_decisions"] = sum(item.get("telemetry", {}).get("decision_reason") == "LEARNED_SELECTOR" for item in trace)
                    metrics["fallback_proxy"] = sum(item.get("telemetry", {}).get("decision_reason") != "LEARNED_SELECTOR" for item in trace) if controller == "ACRE-RL" else 0
                    rows.append(metrics)
                    traces.append({"controller": controller, "scenario_id": scenario.scenario_id, "metrics": metrics, "trace": trace})
                except Exception as exc:
                    failures.append({"controller": controller, "family": family, "seed": seed, "failure": "INFRASTRUCTURE_FAILURE", "detail": str(exc)})
    finally:
        live.AdaptiveACREAgent = original_agent
    write_csv(RESULTS / "minecraft_live_rollouts.csv", rows + failures)
    write_csv(RESULTS / "fallback_events.csv", [{"controller": r["controller"], "scenario_id": r["scenario_id"], "fallback_proxy": r.get("fallback_proxy", 0)} for r in rows])
    write_csv(RESULTS / "distribution_shift_results.csv", [{"controller": r["controller"], "scenario_id": r["scenario_id"], "world_shift_tested": r.get("family") == "causal_drift", "goal_success": r.get("goal_success"), "learned_decisions": r.get("learned_decisions", 0), "fallback_proxy": r.get("fallback_proxy", 0), "status": "live_mineflayer"} for r in rows])
    (RESULTS / "minecraft_live_traces.jsonl").write_text("\n".join(json.dumps(t, default=str) for t in traces) + "\n", encoding="utf-8")
    hand = [r for r in rows if r.get("controller") == "ACRE-HAND"]
    rl = [r for r in rows if r.get("controller") == "ACRE-RL"]
    hand_success = sum(bool(r.get("goal_success")) for r in hand)
    rl_success = sum(bool(r.get("goal_success")) for r in rl)
    live_status = "COMPLETED" if not failures else "INFRASTRUCTURE_PARTIAL"
    if failures:
        verdict = "ACRE-RL v0.1: LIVE GATE INCOMPLETE DUE TO INFRASTRUCTURE_FAILURE"
    elif sum(int(r.get("learned_decisions", 0)) for r in rl) == 0:
        verdict = "ACRE-RL v0.1: FALLBACK TOO EARLY; NO LIVE POLICY AUTOMATION ESTABLISHED"
    elif rl_success < hand_success:
        verdict = "ACRE-RL v0.1: POLICY AUTOMATION CREATES LIVE REGRESSION"
    elif rl_success == hand_success:
        verdict = "ACRE-RL v0.1: LIVE SUCCESS PARITY; NO LIVE ROBUSTNESS GAIN ESTABLISHED"
    else:
        verdict = "ACRE-RL v0.1: LIVE HYBRID SUPPORT (SMALL N)"
    aggregate_path = RESULTS / "aggregate_analysis.json"
    aggregate = json.loads(aggregate_path.read_text(encoding="utf-8")) if aggregate_path.exists() else {}
    aggregate["live_status"] = live_status
    aggregate["live_controllers"] = {"ACRE-HAND": {"N": len(hand), "success": hand_success}, "ACRE-RL": {"N": len(rl), "success": rl_success}}
    aggregate["live_verdict"] = verdict
    aggregate["claim_scope"] = "controlled supply-chain rollout plus live Mineflayer comparison; small N and no arbitrary-domain claim"
    aggregate_path.write_text(json.dumps(aggregate, indent=2, default=str), encoding="utf-8")
    print(json.dumps({"live_status": live_status, "hand_success": hand_success, "rl_success": rl_success, "verdict": verdict, "failures": failures}, indent=2, default=str))


if __name__ == "__main__":
    main()

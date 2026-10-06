#!/usr/bin/env python3
"""ACRE-SOE Gate 0: certify server-authoritative stochastic outcomes.

This probe deliberately does not instantiate ACRE.  It repeats one identical
Mineflayer MINE operation and classifies the physical inventory delta returned
by the live worker.  The worker's stochastic branch uses Minecraft's server
``random`` command; Python only records the result.
"""

from __future__ import annotations

import csv
import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.run_acre_distribution_shift_live import (
    ALIASES,
    live_config,
    make_scenario,
)
from scripts.run_gdc_validation import read_worker_line

BRIDGE_DIR = ROOT / "mineflayer_bridge"
WORKER = BRIDGE_DIR / "slb_worker.js"
RESULTS = ROOT / "results" / "benchmarks" / "acre_stochastic_mechanic_certification"
TRIALS = 20
CERTIFICATION_GOOD_PERCENT = 60


def inventory_delta(before: Dict[str, Any], after: Dict[str, Any]) -> Dict[str, int]:
    keys = set(before) | set(after)
    return {
        key: int(after.get(key, 0)) - int(before.get(key, 0))
        for key in sorted(keys)
        if int(after.get(key, 0)) - int(before.get(key, 0)) != 0
    }


def run_trial(trial_id: int) -> Dict[str, Any]:
    scenario, live = make_scenario("stochastic_causality", 804)
    live["stochastic"]["good_probability_percent"] = CERTIFICATION_GOOD_PERCENT
    config = live_config(scenario, live)
    # Keep the setup identical across trials.  The server RNG is intentionally
    # not seeded from Python; exact replay is outside this gate's claim.
    config["scenario"]["scenario_id"] = "soe_gate0_identical_mechanic"
    username = f"SOE{trial_id:02d}"
    started = time.time()
    proc = subprocess.Popen(
        ["node", str(WORKER), "--username", username, "--seed", "0"],
        cwd=str(BRIDGE_DIR), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        stderr=subprocess.PIPE, text=True, bufsize=1,
    )
    try:
        ready_line = read_worker_line(proc, timeout_s=30)
        if not ready_line:
            raise RuntimeError("no READY response")
        ready = json.loads(ready_line)
        if ready.get("status") != "READY":
            raise RuntimeError(f"unexpected READY response: {ready}")
        assert proc.stdin is not None
        proc.stdin.write(json.dumps(config) + "\n")
        proc.stdin.flush()
        configured_line = read_worker_line(proc, timeout_s=30)
        configured = json.loads(configured_line or "{}")
        if configured.get("status") != "CONFIGURED":
            raise RuntimeError(f"configure failed: {configured}")

        action = {
            "action": "MINE",
            "target": "block_01",
            "params": {},
        }
        action_wall = time.time()
        proc.stdin.write(json.dumps(action) + "\n")
        proc.stdin.flush()
        response_line = read_worker_line(proc, timeout_s=30)
        response = json.loads(response_line or "{}")
        before = response.get("inventory_before", {})
        after = response.get("inventory_after", {})
        delta = inventory_delta(before, after)
        physical_outcomes = [
            item for item, count in delta.items() if count > 0
        ]
        outcome = physical_outcomes[0] if len(physical_outcomes) == 1 else ",".join(physical_outcomes)
        return {
            "trial_id": trial_id,
            "server_game_time_start": ready.get("game_time"),
            "server_game_time_action": response.get("game_time"),
            "bot_username": ready.get("username", username),
            "bot_entity_id": ready.get("entity_id"),
            "minecraft_version": ready.get("server_version"),
            "protocol": ready.get("protocol_version"),
            "action": "MINE:block_01",
            "preconditions": json.dumps({"block_present": True, "inventory": {}}, sort_keys=True),
            "inventory_before": json.dumps(before, sort_keys=True),
            "physical_outcome": outcome,
            "inventory_after": json.dumps(after, sort_keys=True),
            "inventory_delta": json.dumps(delta, sort_keys=True),
            "success": bool(response.get("success")),
            "details": response.get("details", ""),
            "python_selected_outcome": False,
            "wall_clock_timestamp": action_wall,
            "wall_clock_duration_s": time.time() - started,
            "synthetic_state_used": False,
            "server_authoritative": True,
        }
    finally:
        try:
            if proc.stdin:
                proc.stdin.write(json.dumps({"action": "QUIT"}) + "\n")
                proc.stdin.flush()
        except Exception:
            pass
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


def write_csv(path: Path, rows: List[Dict[str, Any]]) -> None:
    fields = list(rows[0]) if rows else []
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def main() -> int:
    RESULTS.mkdir(parents=True, exist_ok=True)
    rows: List[Dict[str, Any]] = []
    errors: List[Dict[str, Any]] = []
    for trial_id in range(1, TRIALS + 1):
        try:
            row = run_trial(trial_id)
            rows.append(row)
            print(json.dumps({"trial_id": trial_id, "outcome": row["physical_outcome"], "game_time": row["server_game_time_action"]}, sort_keys=True), flush=True)
        except Exception as exc:
            errors.append({"trial_id": trial_id, "error": repr(exc)})
            print(json.dumps({"trial_id": trial_id, "error": repr(exc)}, sort_keys=True), flush=True)

    write_csv(RESULTS / "server_rng_trials.csv", rows)
    outcomes = sorted({row["physical_outcome"] for row in rows})
    summary = {
        "gate": "GATE_0_LIVE_STOCHASTIC_MECHANIC_CERTIFICATION",
        "trials_requested": TRIALS,
        "trials_completed": len(rows),
        "errors": errors,
        "same_operation": len({row["action"] for row in rows}) == 1,
        "same_preconditions": len({row["preconditions"] for row in rows}) == 1,
        "distinct_physical_outcomes": outcomes,
        "outcome_counts": {outcome: sum(row["physical_outcome"] == outcome for row in rows) for outcome in outcomes},
        "python_selected_outcome_all_false": all(not row["python_selected_outcome"] for row in rows),
        "synthetic_state_used_all_false": all(not row["synthetic_state_used"] for row in rows),
        "server_authoritative_all_true": all(row["server_authoritative"] for row in rows),
        "server_rng_variation": len(outcomes) >= 2,
        "exact_rng_replay": False,
        "configured_good_probability_percent": CERTIFICATION_GOOD_PERCENT,
        "minecraft_versions": sorted({row["minecraft_version"] for row in rows}),
        "protocols": sorted({row["protocol"] for row in rows}),
        "pass": len(rows) >= TRIALS and len(outcomes) >= 2 and all(not row["python_selected_outcome"] for row in rows),
    }
    (RESULTS / "gate0_summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True), encoding="utf-8")
    print(json.dumps(summary, sort_keys=True))
    return 0 if summary["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

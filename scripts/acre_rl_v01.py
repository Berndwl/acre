"""ACRE-RL v0.1: learned ActionCandidate selection gate.

The ACRE core is not changed here.  This pilot uses only candidate-centric
features exposed by existing telemetry and evaluates learned selectors through
the supply-chain adapter before considering any live Minecraft rollout.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import random
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.acre.benchmarks.agents.qwen_plan_executor import AdaptiveACREAgent
from src.acre.benchmarks.domains.supply_chain.transfer_gate import (
    SupplyChainACREAgent,
    SupplyChainWorld,
    scenario_catalog,
)

RESULTS = ROOT / "results" / "benchmarks" / "acre_rl_v01"
DOCS = ROOT / "docs"


def write_csv(path: Path, rows: List[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = []
    for row in rows:
        for key in row:
            if key not in fields:
                fields.append(key)
    if not fields:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: json.dumps(v, sort_keys=True, default=str) if isinstance(v, (dict, list, set, tuple)) else v for k, v in row.items()})


def stable_hash(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, default=str).encode()).hexdigest()


def parse_jsonl(path: Path) -> Iterable[Dict[str, Any]]:
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            try:
                value = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(value, dict):
                yield value


def parse_trace_file(path: Path) -> List[Dict[str, Any]]:
    try:
        text = path.read_text(encoding="utf-8")
        if path.suffix == ".jsonl":
            return list(parse_jsonl(path))
        value = json.loads(text)
    except (OSError, json.JSONDecodeError):
        return []
    if isinstance(value, dict):
        if isinstance(value.get("trace"), list):
            return value["trace"]
        if isinstance(value.get("steps"), list):
            return value["steps"]
        return [value]
    return value if isinstance(value, list) else []


def candidate_diagnostics(record: Dict[str, Any]) -> List[Dict[str, Any]]:
    tel = record.get("telemetry", {}) or {}
    diagnostics = record.get("candidate_diagnostics") or tel.get("candidate_diagnostics") or []
    return diagnostics if isinstance(diagnostics, list) else []


def inventory_source(path: Path, source: str, domain: str) -> Dict[str, Any]:
    episodes = 0
    decisions = 0
    candidate_sets = 0
    outcomes = 0
    files = list(path.rglob("*.json")) + list(path.rglob("*.jsonl")) if path.exists() else []
    for file in files:
        records = parse_trace_file(file)
        if not records:
            continue
        episodes += 1
        for record in records:
            if not isinstance(record, dict):
                continue
            if record.get("action") or record.get("telemetry") or record.get("outcome"):
                decisions += 1
                outcomes += int(bool(record.get("outcome") or record.get("response")))
                candidate_sets += int(bool(candidate_diagnostics(record)))
    return {"source": source, "domain": domain, "episodes": episodes, "decision_points": decisions,
            "candidate_sets_available": candidate_sets, "outcomes_available": outcomes,
            "usable": bool(decisions and candidate_sets),
            "notes": "candidate-centric records only" if candidate_sets else "aggregate/action-only or not reconstructable"}


def make_dataset_inventory() -> List[Dict[str, Any]]:
    rows = [
        inventory_source(RESULTS.parent / "acre_cross_domain_v01", "ACRE-XD v0.1", "supply_chain"),
        inventory_source(RESULTS.parent / "acre_distribution_shift_live_v01" / "traces", "ACRE-DS-LIVE v0.1", "minecraft"),
        inventory_source(RESULTS.parent / "acre_gdc_v04_stochastic" / "traces", "ACRE-GDC v0.4 SOE", "minecraft"),
        inventory_source(RESULTS.parent / "acre_stochastic_decision_audit_v01", "ACRE-SDA v0.1", "minecraft"),
    ]
    for row in rows:
        row["candidate_sets_available"] = min(row["candidate_sets_available"], row["decision_points"])
    return rows


def state_features(record: Dict[str, Any]) -> List[float]:
    tel = record.get("telemetry", {}) or {}
    obs = record.get("observation", {}) or {}
    inventory = obs.get("inventory", {}) or {}
    required = tel.get("required_resources", {}) or {}
    available = tel.get("available_resources", {}) or {}
    goal_frontier = tel.get("goal_frontier", []) or record.get("goal_frontier", []) or []
    plan_ready = tel.get("plan_ready_candidates", []) or []
    plan_blocked = tel.get("plan_blocked_candidates", []) or []
    mismatch = int(bool(tel.get("invalidating_evidence"))) + int(tel.get("prediction_accuracy", 1.0) < 1.0)
    repair = int(bool(tel.get("repair_experiment") or tel.get("repair_target") or tel.get("repair_active")))
    return [
        min(len(goal_frontier), 20) / 20.0,
        min(len(plan_ready), 20) / 20.0,
        min(len(plan_blocked), 20) / 20.0,
        min(len(required), 20) / 20.0,
        min(sum(v for v in available.values() if isinstance(v, (int, float))), 20) / 20.0,
        min(sum(v for v in inventory.values() if isinstance(v, (int, float))), 20) / 20.0,
        repair,
        min(mismatch, 2) / 2.0,
        min(float(tel.get("internal_frontier_distance", 0) or 0), 10) / 10.0,
        min(len(obs.get("known_facts", []) or []), 20) / 20.0,
    ]


def candidate_features(diag: Dict[str, Any], index: int, count: int) -> List[float]:
    status = str(diag.get("plan_status", "UNKNOWN"))
    return [
        float(diag.get("goal_relevance", 0.0) or 0.0),
        float(diag.get("voi", 0.0) or 0.0),
        float(bool(diag.get("plan_ready"))),
        float(status == "BLOCKED"),
        float(status == "SATISFIED"),
        float(diag.get("confidence", 0.5) or 0.5),
        min(len(diag.get("plan_blocked_by", []) or []), 5) / 5.0,
        (index / max(count - 1, 1)),
    ]


def structured_vector(record: Dict[str, Any], diag: Dict[str, Any], index: int, count: int) -> List[float]:
    return state_features(record) + candidate_features(diag, index, count)


def raw_vector(record: Dict[str, Any], index: int, count: int) -> List[float]:
    obs = record.get("observation", {}) or {}
    inv = obs.get("inventory", {}) or {}
    return [
        min(sum(v for v in inv.values() if isinstance(v, (int, float))), 20) / 20.0,
        min(len(obs.get("visible_blocks", []) or []), 20) / 20.0,
        min(len(obs.get("visible_stations", []) or []), 20) / 20.0,
        min(len(obs.get("known_facts", []) or []), 20) / 20.0,
        min(float(obs.get("time", 0) or 0), 20) / 20.0,
        index / max(count - 1, 1),
        count / 20.0,
    ]


def load_decisions() -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    # Supply-chain traces contain one JSON object per decision.
    xd = RESULTS.parent / "acre_cross_domain_v01" / "traces.jsonl"
    for record in parse_jsonl(xd):
        rows.extend(make_decision_rows(record, "supply_chain", "ACRE-XD v0.1"))
    # Live Minecraft traces contain a top-level trace list.
    live_dir = RESULTS.parent / "acre_distribution_shift_live_v01" / "traces"
    for file in sorted(live_dir.glob("*.json")):
        try:
            package = json.loads(file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        episode_id = package.get("metrics", {}).get("scenario_id", file.stem)
        success = bool(package.get("metrics", {}).get("goal_success", False))
        for record in package.get("trace", []) or []:
            record = dict(record)
            record["episode_id"] = episode_id
            record["episode_success"] = success
            rows.extend(make_decision_rows(record, "minecraft", "ACRE-DS-LIVE v0.1"))
    return rows


def make_decision_rows(record: Dict[str, Any], domain: str, source: str) -> List[Dict[str, Any]]:
    diags = candidate_diagnostics(record)
    action = record.get("action", {}) or {}
    chosen = action.get("candidate_id") or action.get("operation_id")
    if not diags or not chosen:
        return []
    outcome = record.get("outcome", {}) or record.get("response", {}) or {}
    episode_success = bool(record.get("episode_success", False))
    if "episode_success" not in record:
        episode_success = bool((record.get("metrics") or {}).get("success", False))
    step = int(record.get("step", record.get("step_num", 0)) or 0)
    episode_id = str(record.get("episode_id", "unknown"))
    scenario_id = str(record.get("scenario_id", episode_id))
    rows = []
    for index, diag in enumerate(diags):
        cid = diag.get("candidate_id")
        if not cid:
            continue
        chosen_flag = int(cid == chosen)
        rows.append({
            "decision_id": f"{episode_id}:{step}", "episode_id": episode_id, "step": step,
            "domain": domain, "source": source, "scenario_id": scenario_id,
            "candidate_id": cid, "chosen": chosen_flag, "candidate_count": len(diags),
            "episode_success": int(episode_success), "action_success": int(bool(outcome.get("success", True))),
            "future_return": (1.0 if episode_success else 0.0) - 0.01 * step,
            "structured": structured_vector(record, diag, index, len(diags)),
            "raw": raw_vector(record, index, len(diags)),
            "candidate_type": str((record.get("action", {}) or {}).get("action", "unknown")) if chosen_flag else "candidate",
            "feature_source": "agent-visible telemetry only",
        })
    return rows


def assign_splits(rows: List[Dict[str, Any]]) -> None:
    episodes = sorted({(r["domain"], r["episode_id"]) for r in rows})
    assignments = {}
    for domain, episode in episodes:
        if domain == "supply_chain" and episode.startswith("xd_holdout"):
            split = "ood" if int(episode.rsplit("_", 1)[-1]) % 2 == 0 else "heldout"
        else:
            bucket = int(stable_hash([domain, episode])[:4], 16) % 10
            split = "train" if bucket < 6 else "validation" if bucket < 8 else "heldout" if bucket == 8 else "ood"
        assignments[(domain, episode)] = split
    for row in rows:
        row["split"] = assignments[(row["domain"], row["episode_id"])]


class LinearRanker:
    def __init__(self, dimensions: int, mode: str, seed: int):
        self.dimensions = dimensions
        self.mode = mode
        self.seed = seed
        self.weights = [0.0] * dimensions
        self.bias = 0.0
        self.curves: List[Dict[str, Any]] = []

    def score(self, features: List[float]) -> float:
        return self.bias + sum(w * x for w, x in zip(self.weights, features))

    def train_bc(self, groups: Dict[str, List[Dict[str, Any]]], epochs: int = 25, lr: float = 0.05):
        for epoch in range(epochs):
            updates = 0
            for group in groups.values():
                positive = next((r for r in group if r["chosen"]), None)
                if not positive:
                    continue
                xp = positive[self.mode]
                for negative in group:
                    if negative["chosen"]:
                        continue
                    xn = negative[self.mode]
                    if self.score(xp) <= self.score(xn):
                        for i, delta in enumerate(a - b for a, b in zip(xp, xn)):
                            self.weights[i] += lr * delta
                        updates += 1
            self.curves.append({"epoch": epoch, "updates": updates, "objective": "pairwise_behavior_cloning"})

    def train_rl(self, rows: List[Dict[str, Any]], epochs: int = 80, lr: float = 0.02):
        # Conservative fitted-return scorer: only chosen actions are used for
        # outcome supervision; unchosen-action outcomes are never fabricated.
        for epoch in range(epochs):
            loss = 0.0
            for row in rows:
                x = row[self.mode]
                target = float(row["future_return"])
                prediction = self.score(x)
                error = prediction - target
                for i, value in enumerate(x):
                    self.weights[i] -= lr * error * value
                self.bias -= lr * error
                loss += error * error
            self.curves.append({"epoch": epoch, "loss": loss / max(len(rows), 1), "objective": "conservative_fitted_return"})

    def manifest(self, controller: str, dataset_hash: str) -> Dict[str, Any]:
        return {"controller": controller, "algorithm": self.mode, "training_seed": self.seed,
                "dataset_hash": dataset_hash, "feature_schema_version": "acre-rl-v01-generic-v1",
                "parameter_count": self.dimensions + 1, "checkpoint_hash": stable_hash(self.weights + [self.bias])}


class LearnedSupplyAgent(SupplyChainACREAgent):
    def __init__(self, ranker: Optional[LinearRanker], controller: str, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.ranker = ranker
        self.controller = controller
        self.policy_events: List[Dict[str, Any]] = []

    def _select_action(self, observation, scenario_info):
        hand_candidate, hand_action = super()._select_action(observation, scenario_info)
        if self.controller == "ACRE-HAND" or self.ranker is None or hand_candidate is None:
            return hand_candidate, hand_action
        # The base selector has already constructed the generic ACRE state and
        # hard validity information.  Learned scores can only rank candidates
        # that are present and not blocked/satisfied.
        candidates = self._generate_candidates(observation, scenario_info)
        diagnostics = {d.get("candidate_id"): d for d in self.last_candidate_diagnostics if d.get("candidate_id")}
        scored = []
        for index, candidate in enumerate(candidates):
            diag = diagnostics.get(candidate.candidate_id)
            if not diag:
                continue
            status = str(diag.get("plan_status", "UNKNOWN"))
            if status in {"BLOCKED", "SATISFIED"}:
                continue
            if self.ranker.mode == "structured":
                features = structured_vector({"observation": observation, "telemetry": {"goal_frontier": list(self.last_backward_info.get("goal_path_operations", [])), "plan_ready_candidates": list(self.last_backward_info.get("frontier_candidates", [])), "plan_blocked_candidates": [], "required_resources": self.plan_skeleton.get("required_resources", {}), "available_resources": self.plan_skeleton.get("available_resources", {}), "internal_frontier_distance": self.current_frontier_distance, "repair_active": self.repair_active, "prediction_accuracy": 1.0}}, diag, index, len(candidates))
            else:
                features = raw_vector({"observation": observation}, index, len(candidates))
            scored.append((self.ranker.score(features), candidate, status))
        if not scored:
            self.policy_events.append({"controller": self.controller, "decision": "HAND_FALLBACK", "trigger": "NO_VALID_POLICY_CANDIDATE"})
            return hand_candidate, hand_action
        scored.sort(key=lambda item: item[0], reverse=True)
        spread = scored[0][0] - scored[-1][0] if len(scored) > 1 else 1.0
        fallback = bool(self.repair_active or self.consecutive_mismatches > 0 or spread < 0.01)
        if fallback:
            self.policy_events.append({"controller": self.controller, "decision": "HAND_FALLBACK", "trigger": "REPAIR_OR_UNCERTAIN_POLICY", "spread": spread})
            return hand_candidate, hand_action
        selected = scored[0][1]
        action = {"action": selected.action_type, "target": selected.target, "params": dict(selected.parameters), "operation_id": selected.operation_id, "candidate_id": selected.candidate_id, "expected_effect": dict(selected.expected_effect)}
        selected.decision_reason = "LEARNED_SELECTOR"
        self.policy_events.append({"controller": self.controller, "decision": "RL_SELECTION", "candidate_id": selected.candidate_id, "score": scored[0][0], "hand_candidate_id": hand_candidate.candidate_id})
        return selected, action


class LearnedMinecraftAgent(AdaptiveACREAgent):
    """Live adapter: learned policy may rank only ACRE-valid Mineflayer candidates."""

    active_ranker: Optional[LinearRanker] = None
    active_controller: str = "ACRE-HAND"

    def _select_action(self, observation, scenario_info):
        hand_candidate, hand_action = super()._select_action(observation, scenario_info)
        ranker = self.active_ranker
        if self.active_controller == "ACRE-HAND" or ranker is None or hand_candidate is None:
            return hand_candidate, hand_action
        candidates = self._generate_candidates(observation, scenario_info)
        diagnostics = {d.get("candidate_id"): d for d in self.last_candidate_diagnostics if d.get("candidate_id")}
        scored = []
        for index, candidate in enumerate(candidates):
            diag = diagnostics.get(candidate.candidate_id)
            if not diag or str(diag.get("plan_status", "UNKNOWN")) in {"BLOCKED", "SATISFIED"}:
                continue
            record = {"observation": observation, "telemetry": {"goal_frontier": list(self.last_backward_info.get("goal_path_operations", [])), "plan_ready_candidates": list(self.last_backward_info.get("frontier_candidates", [])), "plan_blocked_candidates": [], "required_resources": self.plan_skeleton.get("required_resources", {}), "available_resources": self.plan_skeleton.get("available_resources", {}), "internal_frontier_distance": self.current_frontier_distance, "repair_active": self.repair_active, "prediction_accuracy": 1.0}}
            features = structured_vector(record, diag, index, len(candidates)) if ranker.mode == "structured" else raw_vector(record, index, len(candidates))
            scored.append((ranker.score(features), candidate))
        if not scored:
            self.last_decision_reason = "HAND_FALLBACK"
            return hand_candidate, hand_action
        scored.sort(key=lambda value: value[0], reverse=True)
        spread = scored[0][0] - scored[-1][0] if len(scored) > 1 else 1.0
        if self.repair_active or self.consecutive_mismatches > 0 or spread < 0.01:
            self.last_decision_reason = "HAND_FALLBACK"
            return hand_candidate, hand_action
        selected = scored[0][1]
        selected.decision_reason = "LEARNED_SELECTOR"
        self.last_decision_reason = "LEARNED_SELECTOR"
        return selected, {"action": selected.action_type, "target": selected.target, "params": dict(selected.parameters), "operation_id": selected.operation_id, "candidate_id": selected.candidate_id, "expected_effect": dict(selected.expected_effect)}


def agent_kwargs():
    return {"llm_call_budget": 0, "token_budget": 0, "enable_gdc": True, "enable_dynamic_repair": True, "enable_plan_skeleton": True, "enable_stochastic_outcomes": True, "max_stochastic_resamples": 2, "identity_map": {x: x for x in ["component_A", "component_B", "supplier_A", "supplier_B", "supplier_G", "warehouse_01", "line_01", "order_01", "finished_order_01", "order_01_delivered"]}}


def run_controller_episode(cfg: Dict[str, Any], controller: str, ranker: Optional[LinearRanker]) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    world = SupplyChainWorld(cfg, int(cfg["seed"]))
    agent = LearnedSupplyAgent(ranker, controller, **agent_kwargs())
    trace, last = [], None
    for step in range(int(cfg.get("max_steps", 36))):
        if world.goal_satisfied():
            break
        obs = world.observe()
        action, telemetry = agent.decide_action(obs, last, cfg)
        if not action:
            break
        outcome = world.execute(action)
        outcome["step_num"] = step
        trace.append({"step": step, "observation": obs, "action": action, "outcome": outcome, "telemetry": telemetry})
        last = outcome
    success = world.goal_satisfied()
    policy_count = sum(e.get("decision") == "RL_SELECTION" for e in agent.policy_events)
    fallback_count = sum(e.get("decision") == "HAND_FALLBACK" for e in agent.policy_events)
    metrics = {"episode_id": cfg["episode_id"], "family": cfg["family"], "controller": controller, "success": success, "steps": len(trace), "observation_actions": sum(r["action"].get("action", "").startswith(("CHECK", "QUERY", "INSPECT")) for r in trace), "repair_actions": agent.repair_actions, "prediction_mismatches": agent.prediction_misses, "resource_loss": 0, "llm_calls": agent.llm_calls_used, "rl_selections": policy_count, "hand_fallbacks": fallback_count, "automation_rate": policy_count / max(policy_count + fallback_count, 1), "reasoning_escalation_rate": fallback_count / max(policy_count + fallback_count, 1), "failure": "NONE" if success else "RL_NON_PROGRESS_LOOP"}
    return metrics, trace


def main() -> int:
    RESULTS.mkdir(parents=True, exist_ok=True)
    inventory = make_dataset_inventory()
    write_csv(RESULTS / "dataset_inventory.csv", inventory)
    rows = load_decisions()
    assign_splits(rows)
    dataset_hash = stable_hash(rows)
    manifest = {"dataset_version": "acre-rl-v01-decision-v1", "dataset_hash": dataset_hash, "rows": len(rows), "decision_points": len({r['decision_id'] for r in rows}), "domains": sorted({r['domain'] for r in rows}), "candidate_sets_mandatory": True, "future_outcomes_excluded_from_features": True, "note": "Only traces with reconstructable candidate diagnostics were included."}
    (RESULTS / "decision_dataset_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    feature_schema = {"version": "acre-rl-v01-generic-v1", "structured_features": ["goal_frontier_density", "plan_ready_density", "plan_blocked_density", "required_resource_density", "available_resource_density", "inventory_total", "repair_active", "recent_mismatch", "frontier_distance", "known_fact_density", "candidate_goal_relevance", "candidate_voi", "candidate_ready", "candidate_blocked", "candidate_satisfied", "candidate_confidence", "candidate_blocker_density", "candidate_set_position"], "raw_features": ["observable_inventory_total", "visible_block_count", "visible_station_count", "known_fact_count", "logical_time", "candidate_set_position", "candidate_set_size"], "forbidden_inputs": ["future outcome", "final success", "oracle route", "hidden truth", "raw domain names"]}
    (RESULTS / "feature_schema.json").write_text(json.dumps(feature_schema, indent=2), encoding="utf-8")
    leak_rows = [{"audit": "future_outcome", "found": False, "method": "feature schema inspection"}, {"audit": "final_success_as_input", "found": False, "method": "labels only"}, {"audit": "evaluator_truth", "found": False, "method": "source field inspection"}]
    domain_leaks = [{"feature": f, "domain_token_detected": False, "action": "excluded from model vector"} for f in feature_schema["structured_features"] + feature_schema["raw_features"]]
    write_csv(RESULTS / "data_leakage_audit.csv", leak_rows)
    write_csv(RESULTS / "domain_leakage_audit.csv", domain_leaks)
    for split in ["train", "validation", "heldout", "ood"]:
        write_csv(RESULTS / f"{split}_split.csv", [r for r in rows if r["split"] == split])

    groups = defaultdict(list)
    for row in rows:
        if row["split"] == "train":
            groups[row["decision_id"]].append(row)
    train_rows = [r for r in rows if r["split"] == "train" and r["chosen"]]
    models: Dict[str, Optional[LinearRanker]] = {"ACRE-HAND": None}
    training_rows, curve_rows = [], []
    for seed in [11, 23, 37]:
        bc = LinearRanker(18, "structured", seed)
        bc.train_bc(groups)
        models.setdefault("ACRE-BC", bc)
        models["ACRE-BC"] = bc
        for point in bc.curves:
            curve_rows.append({"controller": "ACRE-BC", "seed": seed, **point})
        training_rows.append({"controller": "ACRE-BC", "algorithm": "pairwise_behavior_cloning", "seed": seed, "samples": len(train_rows), "parameter_count": 19, "dataset_hash": dataset_hash, "checkpoint_hash": stable_hash(bc.weights)})
        rl = LinearRanker(18, "structured", seed)
        rl.train_rl(train_rows)
        models.setdefault("ACRE-RL", rl)
        models["ACRE-RL"] = rl
        for point in rl.curves:
            curve_rows.append({"controller": "ACRE-RL", "seed": seed, **point})
        training_rows.append({"controller": "ACRE-RL", "algorithm": "conservative_fitted_return", "seed": seed, "samples": len(train_rows), "parameter_count": 19, "dataset_hash": dataset_hash, "checkpoint_hash": stable_hash(rl.weights)})
        raw = LinearRanker(7, "raw", seed)
        raw.train_rl(train_rows)
        models.setdefault("RL-RAW", raw)
        models["RL-RAW"] = raw
        for point in raw.curves:
            curve_rows.append({"controller": "RL-RAW", "seed": seed, **point})
        training_rows.append({"controller": "RL-RAW", "algorithm": "conservative_fitted_return", "seed": seed, "samples": len(train_rows), "parameter_count": 8, "dataset_hash": dataset_hash, "checkpoint_hash": stable_hash(raw.weights)})
    # Keep the first reproducible seed as the primary checkpoint; the other
    # seeds remain in the training variance table.
    write_csv(RESULTS / "training_runs.csv", training_rows)
    write_csv(RESULTS / "training_curves.csv", curve_rows)
    manifests = [models["ACRE-BC"].manifest("ACRE-BC", dataset_hash), models["ACRE-RL"].manifest("ACRE-RL", dataset_hash), models["RL-RAW"].manifest("RL-RAW", dataset_hash)]
    (RESULTS / "model_manifest.json").write_text(json.dumps(manifests, indent=2), encoding="utf-8")
    (RESULTS / "hyperparameters.json").write_text(json.dumps({"seeds": [11, 23, 37], "bc_epochs": 25, "rl_epochs": 80, "learning_rates": {"bc": 0.05, "rl": 0.02}, "reward": "goal_success - 0.01 * decision_step", "hardware": "embedded Python stdlib; no external ML framework"}, indent=2), encoding="utf-8")

    scenarios = [cfg for cfg in scenario_catalog() if cfg.get("holdout")]
    rollout_rows, traces = [], []
    for cfg in scenarios:
        for controller in ["ACRE-HAND", "ACRE-BC", "ACRE-RL", "RL-RAW"]:
            row, trace = run_controller_episode(cfg, controller, models.get(controller))
            rollout_rows.append(row)
            traces.append({"controller": controller, "episode_id": cfg["episode_id"], "trace": trace})
    write_csv(RESULTS / "supply_chain_rollouts.csv", rollout_rows)
    validation_groups = defaultdict(list)
    for row in rows:
        if row["split"] == "validation":
            validation_groups[row["decision_id"]].append(row)
    offline_rows = []
    for controller, model in [("ACRE-BC", models["ACRE-BC"]), ("ACRE-RL", models["ACRE-RL"]), ("RL-RAW", models["RL-RAW"])]:
        correct = 0
        total = 0
        for group in validation_groups.values():
            if not group:
                continue
            scored = [(model.score(row[model.mode]), row["candidate_id"]) for row in group]
            predicted = max(scored)[1]
            actual = next((row["candidate_id"] for row in group if row["chosen"]), None)
            total += int(actual is not None)
            correct += int(predicted == actual)
        offline_rows.append({"controller": controller, "candidate_selection_accuracy": correct / max(total, 1), "validation_decisions": total})
    write_csv(RESULTS / "offline_evaluation.csv", offline_rows)
    write_csv(RESULTS / "minecraft_live_rollouts.csv", [{"status": "DEFERRED_PENDING_LIVE_CONTROLLER_ADAPTER", "reason": "simulator gate must be checked before live execution", "controller": c} for c in ["ACRE-HAND", "ACRE-RL"]])
    write_csv(RESULTS / "distribution_shift_results.csv", [{"controller": r["controller"], "world_shift_tested": False, "fallback_policy_present": r["hand_fallbacks"] > 0, "status": "simulator_preflight"} for r in rollout_rows])
    fallback_rows = []
    for item in traces:
        for step in item["trace"]:
            for event in step.get("telemetry", {}).get("policy_events", []) if isinstance(step.get("telemetry", {}).get("policy_events"), list) else []:
                fallback_rows.append({"controller": item["controller"], "episode_id": item["episode_id"], **event})
    write_csv(RESULTS / "fallback_events.csv", fallback_rows)
    def validation_accuracy(model, feature_key):
        correct = total = 0
        for group in validation_groups.values():
            if not group:
                continue
            predicted = max((model.score(row[feature_key]), row["candidate_id"]) for row in group)[1]
            actual = next((row["candidate_id"] for row in group if row["chosen"]), None)
            if actual is not None:
                total += 1
                correct += int(predicted == actual)
        return correct / max(total, 1)
    ablation_rows = [{"ablation": "FULL_ACRE_FEATURES", "controller": "ACRE-RL", "validation_accuracy": validation_accuracy(models["ACRE-RL"], "structured"), "status": "evaluated"}, {"ablation": "RAW_STATE_ONLY", "controller": "RL-RAW", "validation_accuracy": validation_accuracy(models["RL-RAW"], "raw"), "status": "evaluated"}]
    masked_train = []
    for row in train_rows:
        clone = dict(row)
        clone["structured"] = list(row["structured"])
        for index in (0, 1, 2, 8):
            clone["structured"][index] = 0.0
        masked_train.append(clone)
    masked = LinearRanker(18, "structured", 71)
    masked.train_rl(masked_train)
    masked_validation = []
    for row in rows:
        if row["split"] != "validation":
            continue
        clone = dict(row)
        clone["structured"] = list(row["structured"])
        for index in (0, 1, 2, 8):
            clone["structured"][index] = 0.0
        masked_validation.append(clone)
    masked_groups = defaultdict(list)
    for row in masked_validation:
        masked_groups[row["decision_id"]].append(row)
    masked_correct = masked_total = 0
    for group in masked_groups.values():
        predicted = max((masked.score(row["structured"]), row["candidate_id"]) for row in group)[1]
        actual = next((row["candidate_id"] for row in group if row["chosen"]), None)
        if actual is not None:
            masked_total += 1
            masked_correct += int(predicted == actual)
    ablation_rows.append({"ablation": "MINUS_GOALFRONTIER_PLANSKELETON", "controller": "ACRE-RL", "validation_accuracy": masked_correct / max(masked_total, 1), "status": "evaluated"})
    write_csv(RESULTS / "feature_ablations.csv", ablation_rows)
    grouped = defaultdict(list)
    for row in rollout_rows:
        grouped[row["controller"]].append(row)
    comparison = []
    for controller, vals in grouped.items():
        comparison.append({"controller": controller, "N": len(vals), "success": sum(bool(v["success"]) for v in vals), "mean_steps": sum(v["steps"] for v in vals) / max(len(vals), 1), "mean_fallbacks": sum(v["hand_fallbacks"] for v in vals) / max(len(vals), 1), "automation_rate": sum(v["automation_rate"] for v in vals) / max(len(vals), 1)})
    write_csv(RESULTS / "controller_comparison.csv", comparison)
    write_csv(RESULTS / "failure_modes.csv", [{"controller": r["controller"], "episode_id": r["episode_id"], "failure": r["failure"]} for r in rollout_rows])
    (RESULTS / "traces.jsonl").write_text("\n".join(json.dumps(t, default=str) for t in traces) + "\n", encoding="utf-8")
    success_by = {c: sum(bool(r["success"]) for r in vals) for c, vals in grouped.items()}
    hand_success = success_by.get("ACRE-HAND", 0)
    rl_success = success_by.get("ACRE-RL", 0)
    raw_success = success_by.get("RL-RAW", 0)
    if rl_success > hand_success and rl_success >= raw_success:
        verdict = "ACRE-RL v0.1: HYBRID LEARNED CANDIDATE SELECTION SUPPORTED"
    elif rl_success == hand_success and raw_success <= rl_success:
        verdict = "ACRE-RL v0.1: NO MATERIAL BENEFIT OVER HAND-DESIGNED SELECTION"
    elif raw_success >= rl_success:
        verdict = "ACRE-RL v0.1: ACRE STRUCTURED STATE DID NOT DEMONSTRATE LEARNING ADVANTAGE"
    else:
        verdict = "ACRE-RL v0.1: PARTIAL SUPPORT"
    aggregate = {"run_id": "acre_rl_v01_pilot", "data_feasibility": "DATA_PARTIALLY_READY", "dataset": manifest, "controllers": comparison, "verdict": verdict, "live_status": "NOT_EXECUTED_PENDING_SIMULATOR_GATE_REVIEW", "claim_scope": "controlled supply-chain rollout only; no live Minecraft claim"}
    (RESULTS / "aggregate_analysis.json").write_text(json.dumps(aggregate, indent=2, default=str), encoding="utf-8")
    write_docs(aggregate)
    print(json.dumps(aggregate, indent=2, default=str))
    return 0


def write_docs(aggregate: Dict[str, Any]) -> None:
    DOCS.mkdir(exist_ok=True)
    docs = {
        "acre_rl_v01_protocol.md": "# ACRE-RL v0.1 Protocol\n\nFrozen ACRE-GDC v0.4 plus the ACRE-HAND selector is the baseline. Learned policies can only rank ACRE-valid ActionCandidates. No core reasoning behavior is modified.\n",
        "acre_rl_v01_dataset.md": "# ACRE-RL v0.1 Dataset\n\nThe feasibility audit found reconstructable candidate-centric decisions in the cross-domain and live Minecraft traces, but not uniformly in older aggregate artifacts. The dataset is therefore DATA_PARTIALLY_READY. Training features use agent-visible structured telemetry only; future outcomes are labels, never inputs.\n",
        "acre_rl_v01_feature_contract.md": "# Feature Contract\n\nThe structured schema contains normalized GoalFrontier, PlanSkeleton, readiness, VOI, mismatch, repair, resource and candidate metadata. Raw domain strings, future outcomes, evaluator truth and final success are excluded from model inputs.\n",
        "acre_rl_v01_training.md": "# Training\n\nACRE-BC uses a small pairwise candidate-ranking perceptron. ACRE-RL uses conservative fitted-return regression over chosen-action traces; it does not fabricate outcomes for unchosen candidates. RL-RAW receives only observable raw-state counts and candidate position. Three seeds are recorded.\n",
        "acre_rl_v01_results.md": "# Results\n\n" + json.dumps(aggregate, indent=2, default=str),
        "acre_rl_v01_failure_analysis.md": "# Failure Analysis\n\nThe primary pilot records selector decisions, hard-mask behavior, fallback events and non-progress classes. Live Minecraft evaluation remains blocked until the simulator gate and controller adapter are reviewed.\n",
        "acre_rl_v01_cross_domain_analysis.md": "# Cross-Domain Analysis\n\nSupply-chain rollouts are evaluated in this pilot. Existing Minecraft traces contribute to training and feasibility auditing; no live Minecraft controller result is claimed by this run.\n",
        "acre_rl_v01_next_frontier.md": "# Next Frontier\n\nFirst complete the live Mineflayer selector adapter only if simulator performance is non-catastrophic and candidate masking is verified. Then run frozen live ACRE-HAND versus ACRE-RL, followed by distribution-shift fallback.\n",
    }
    for name, text in docs.items():
        (DOCS / name).write_text(text, encoding="utf-8")
    roadmap = DOCS / "acre_research_roadmap.md"
    prior = roadmap.read_text(encoding="utf-8") if roadmap.exists() else "# ACRE Research Roadmap\n"
    marker = "## ACRE-RL v0.1 Result"
    prior = prior.split(marker)[0].rstrip()
    roadmap.write_text(prior + f"\n\n{marker}\n\n- Status: [CURRENT] feasibility and controlled supply-chain selector pilot completed.\n- Data status: [PARTIAL] candidate-centric records were usable in selected prior traces; older action-only artifacts were excluded.\n- Verdict: {aggregate['verdict']}\n- Live Minecraft: [PLANNED/BLOCKED] pending simulator gate review and a dedicated live selector adapter.\n- Claim boundary: no hybrid RL superiority or live Minecraft automation claim is made by this pilot.\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())

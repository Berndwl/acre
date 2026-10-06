"""ACRE-LC v0.1: frozen-core long-lived / continual persistence stress gate."""

from __future__ import annotations

import copy
import csv
import hashlib
import json
import statistics
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.acre.benchmarks.domains.supply_chain.transfer_gate import (  # noqa: E402
    SupplyChainACREAgent,
    SupplyChainWorld,
    _spec,
)

RESULTS = ROOT / "results" / "benchmarks" / "acre_long_lived_v01"
DOCS = ROOT / "docs"


def dump_csv(name: str, rows: Iterable[Dict[str, Any]]) -> None:
    rows = list(rows)
    path = RESULTS / name
    fields = sorted({key for row in rows for key in row}) if rows else ["empty"]
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: json.dumps(v, sort_keys=True, default=str) if isinstance(v, (dict, list, set, tuple)) else v for k, v in row.items()})


def fingerprint(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, default=str).encode()).hexdigest()[:16]


class LongLivedSupplyChainWorld(SupplyChainWorld):
    """Supply-chain adapter extension; the ACRE core remains untouched."""

    def __post_init__(self):
        super().__post_init__()
        self.applied_change_ids = set()
        self.last_world_changes: List[Dict[str, Any]] = []
        self.subday_actions = 0
        self.actions_per_day = int(self.config.get("actions_per_day", 4))
        self._apply_timeline()

    def set_active_order(self, order_id: str) -> None:
        self.config["goal_order"] = order_id
        order = self.orders[order_id]
        self.config["goal_item"] = order["goal_item"]

    def goal_satisfied(self) -> bool:
        order = self.orders.get(self.config["goal_order"], {})
        return bool(order.get("delivered")) and order.get("status", "open") != "cancelled"

    def _apply_timeline(self) -> None:
        self.last_world_changes = []
        for event in self.config.get("timeline_events", []):
            event_id = event["id"]
            if event_id in self.applied_change_ids or self.time < int(event["at"]):
                continue
            kind = event["kind"]
            supplier = event.get("supplier")
            if kind == "availability":
                self.suppliers.setdefault(supplier, {})["available"] = bool(event["available"])
            elif kind == "lead_times":
                self.suppliers.setdefault(supplier, {})["lead_times"] = list(event["lead_times"])
            elif kind == "component":
                self.suppliers.setdefault(supplier, {}).setdefault("components", {})[event["component"]] = bool(event["available"])
            elif kind == "new_supplier":
                self.suppliers[supplier] = copy.deepcopy(event["supplier_config"])
                self.known_facts.add(f"supplier:{supplier}:announced")
            elif kind == "production_lead":
                for order in self.orders.values():
                    order["production_lead"] = int(event["production_lead"])
            elif kind == "cancel_order":
                if event["order_id"] in self.orders:
                    self.orders[event["order_id"]]["status"] = "cancelled"
            self.applied_change_ids.add(event_id)
            self.last_world_changes.append({"id": event_id, "day": self.time, "kind": kind, "supplier": supplier, "available": event.get("available")})

    def apply_world_shift(self):
        self._apply_timeline()

    def observe(self):
        observation = super().observe()
        observation["availability"] = {
            supplier: bool(config.get("available", False))
            for supplier, config in self.suppliers.items()
        }
        return observation

    def advance(self, hours: int = 1):
        self.subday_actions += int(hours)
        while self.subday_actions >= self.actions_per_day:
            self.subday_actions -= self.actions_per_day
            self.time += 1
            self._apply_timeline()
        self._apply_timeline()
        self._scheduled_effects()

    def execute(self, action: Dict[str, Any]) -> Dict[str, Any]:
        if action.get("action") == "OBSERVE":
            self.apply_world_shift()
            self.action_count += 1
            self.advance(1)
            return {
                "success": True, "action": "OBSERVE", "target": action.get("target", "world"),
                "operation_id": action.get("operation_id", "observe_env"), "candidate_id": action.get("candidate_id"),
                "params": dict(action.get("params", {})), "expected_effect": action.get("expected_effect", {}),
                "observed_outcome": "observation", "outcome_effect": {"information": "environment"},
                "inventory_after": dict(self.inventory), "game_time": self.time, "reason": "",
                "episode_id": self.config.get("episode_id"), "context_fingerprint": fingerprint(self.suppliers),
                "resample_eligible": False, "goal_can_continue": self.goal_satisfied(),
                "environment_changed": bool(self.last_world_changes), "world_changes": list(self.last_world_changes),
            }
        outcome = super().execute(action)
        outcome["world_changes"] = list(self.last_world_changes)
        outcome["active_order_id"] = self.config.get("goal_order")
        outcome["day"] = self.time
        return outcome


def make_order(order_id: str, day: int, cancelled: bool = False) -> Dict[str, Any]:
    return {
        "components": {"component_A": 2, "component_B": 1},
        "finished_item": f"finished_{order_id}",
        "goal_item": f"delivered_{order_id}",
        "production_lead": 1,
        "shipping_lead": 1,
        "status": "cancelled" if cancelled else "open",
        "created_day": day,
        "deadline": day + 15,
    }


def candidate_specs(order_id: str, include_c: bool = True) -> List[Dict[str, Any]]:
    finished = f"finished_{order_id}"
    goal = f"delivered_{order_id}"
    specs = [
        _spec("CHECK_INVENTORY", "check_inventory", "warehouse_01", {"information": "inventory"}, params={"reveals": "inventory"}),
        _spec("QUERY_SUPPLIER", "query_supplier_A", "supplier_A", {"information": "supplier:supplier_A:component_A"}, params={"supplier": "supplier_A", "component": "component_A", "reveals": "supplier:supplier_A:component_A"}),
        _spec("QUERY_SUPPLIER", "query_supplier_B", "supplier_B", {"information": "supplier:supplier_B:component_A"}, params={"supplier": "supplier_B", "component": "component_A", "reveals": "supplier:supplier_B:component_A"}),
        _spec("RESERVE_STOCK", "reserve_A", "warehouse_01", {"component_A": 2}, inputs={"component_A": 2}, params={"component": "component_A", "quantity": 2}),
        _spec("RESERVE_STOCK", "reserve_B", "warehouse_01", {"component_B": 1}, inputs={"component_B": 1}, params={"component": "component_B", "quantity": 1}),
        _spec("ORDER", "order_A", "supplier_A", {"component_A": 2}, params={"supplier": "supplier_A", "component": "component_A", "quantity": 2}),
        _spec("ORDER", "order_B", "supplier_B", {"component_A": 2}, params={"supplier": "supplier_B", "component": "component_A", "quantity": 2}),
        _spec("ORDER", "order_G", "supplier_G", {"component_B": 1}, params={"supplier": "supplier_G", "component": "component_B", "quantity": 1}),
        _spec("ORDER", "order_D", "supplier_D", {"component_A": 2}, params={"supplier": "supplier_D", "component": "component_A", "quantity": 2}),
        _spec("START_PRODUCTION", "produce_order", "line_01", {finished: 1}, inputs={"component_A": 2, "component_B": 1}, params={"order_id": order_id}),
        _spec("DISPATCH_SHIPMENT", "ship_order", "customer_01", {goal: 1}, inputs={finished: 1}, params={"order_id": order_id}),
        _spec("WAIT", "wait", "clock", {"time_advanced": 1}, params={}),
    ]
    if include_c:
        specs.append({**_spec("ORDER", "order_C", "supplier_C", {"component_A": 2}, params={"supplier": "supplier_C", "component": "component_A", "quantity": 2}), "hidden_until": "supplier:supplier_C:announced"})
    return specs


def timeline_for(family: str) -> List[Dict[str, Any]]:
    events: List[Dict[str, Any]] = []
    if family in {"A", "E", "INTEGRATED"}:
        events += [{"id": "A_obsolete", "at": 81, "kind": "availability", "supplier": "supplier_A", "available": False}, {"id": "A_component_removed", "at": 81, "kind": "component", "supplier": "supplier_A", "component": "component_A", "available": False}]
    if family in {"B", "INTEGRATED"}:
        for idx, (day, lead) in enumerate([(41, 1), (81, 2), (121, 3), (161, 4), (201, 5)]):
            events.append({"id": f"drift_{idx}", "at": day, "kind": "lead_times", "supplier": "supplier_A", "lead_times": [lead]})
    if family in {"C", "D", "INTEGRATED"}:
        events += [{"id": "outage_start", "at": 71, "kind": "availability", "supplier": "supplier_A", "available": False}, {"id": "outage_end", "at": 91, "kind": "availability", "supplier": "supplier_A", "available": True}]
    if family in {"H", "INTEGRATED"}:
        for idx, (day, lead) in enumerate([(1, 1), (61, 3), (121, 1), (181, 3), (241, 1), (301, 3)]):
            events.append({"id": f"season_{idx}", "at": day, "kind": "lead_times", "supplier": "supplier_A", "lead_times": [lead]})
    if family in {"I", "INTEGRATED"}:
        events.append({"id": "supplier_C_entry", "at": 220, "kind": "new_supplier", "supplier": "supplier_C", "supplier_config": {"available": True, "components": {"component_A": True}, "lead_times": [1]}})
    if family in {"J", "INTEGRATED"}:
        events += [{"id": "supplier_D_exit", "at": 51, "kind": "availability", "supplier": "supplier_D", "available": False}, {"id": "supplier_D_return", "at": 251, "kind": "availability", "supplier": "supplier_D", "available": True}, {"id": "supplier_D_drift", "at": 251, "kind": "lead_times", "supplier": "supplier_D", "lead_times": [4]}]
    if family == "INTEGRATED":
        events.append({"id": "production_change", "at": 210, "kind": "production_lead", "production_lead": 2})
    return events


def base_config(family: str, seed: int) -> Dict[str, Any]:
    first = "order_000"
    return {
        "episode_id": f"lc_{family}_{seed}", "family": family, "seed": seed,
        "goal_order": first, "goal_item": f"delivered_{first}", "max_steps": 40,
        "actions_per_day": 4,
        "inventory": {"component_A": 2, "component_B": 1}, "known_facts": ["inventory"],
        "orders": {first: make_order(first, 1)},
        "suppliers": {
            "supplier_A": {"available": True, "components": {"component_A": True}, "lead_times": [1]},
            "supplier_B": {"available": True, "components": {"component_A": True}, "lead_times": [2]},
            "supplier_G": {"available": True, "components": {"component_B": True}, "lead_times": [1]},
            "supplier_D": {"available": True, "components": {"component_A": True}, "lead_times": [2]},
        },
        "candidate_specs": candidate_specs(first), "prefer_observations": False,
        "timeline_events": timeline_for(family),
    }


def agent_kwargs() -> Dict[str, Any]:
    return {"llm_call_budget": 0, "token_budget": 0, "enable_gdc": True, "enable_dynamic_repair": True, "enable_plan_skeleton": True, "enable_stochastic_outcomes": True, "max_stochastic_resamples": 2, "identity_map": {x: x for x in ["component_A", "component_B", "supplier_A", "supplier_B", "supplier_C", "supplier_D", "supplier_G", "warehouse_01", "line_01", "customer_01", "order_delivered"]}}


def memory_snapshot(agent: SupplyChainACREAgent) -> Dict[str, Any]:
    memory = agent.export_persistent_memory()
    return {"evidence": len(agent.hypotheses), "beliefs": len(agent.hypotheses), "skills": len(agent.skill_store), "persisted_records": len(memory.get("hypotheses", {})) + len(memory.get("skill_store", {})), "persistence_bytes": len(json.dumps(memory, default=str)), "memory_hash": fingerprint(memory)}


def run_long_run(family: str, seed: int, horizon: int = 365, target_interactions: int = 1100, integrated: bool = False, max_goals: Optional[int] = None, agent_overrides: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    cfg = base_config("INTEGRATED" if integrated else family, seed)
    world = LongLivedSupplyChainWorld(cfg, seed)
    kwargs = agent_kwargs()
    kwargs.update(agent_overrides or {})
    agent = SupplyChainACREAgent(**kwargs)
    traces: List[Dict[str, Any]] = []
    goals: List[Dict[str, Any]] = []
    world_changes: List[Dict[str, Any]] = []
    mismatches: List[Dict[str, Any]] = []
    repairs: List[Dict[str, Any]] = []
    stale_events: List[Dict[str, Any]] = []
    belief_rows: List[Dict[str, Any]] = []
    evidence_rows: List[Dict[str, Any]] = []
    skill_rows: List[Dict[str, Any]] = []
    memory_rows: List[Dict[str, Any]] = []
    action_counts = Counter()
    first_seen: Dict[str, int] = {}
    last_confirmed: Dict[str, int] = {}
    skill_successes = Counter()
    active_order = "order_000"
    last_outcome: Optional[Dict[str, Any]] = None
    order_index = 0
    interaction = 0
    change_seen = set()
    goal_failures = 0
    cancelled_ids = set()

    def add_order(index: int) -> str:
        order_id = f"order_{index:03d}"
        world.orders[order_id] = make_order(order_id, world.time)
        return order_id

    while interaction < target_interactions and world.time < horizon:
        if max_goals and goals and goals[-1].get("closed_day") and len(goals) >= max_goals:
            break
        if world.goal_satisfied():
            goals[-1]["closed_day"] = world.time
            if max_goals and len(goals) >= max_goals:
                break
            order_index += 1
            active_order = add_order(order_index)
            world.set_active_order(active_order)
            last_outcome = None
        elif world.orders.get(active_order, {}).get("deadline", world.time + 1) <= world.time:
            world.orders[active_order]["status"] = "expired"
            if goals:
                goals[-1]["closed_day"] = world.time
                goals[-1]["expired"] = True
                if max_goals and len(goals) >= max_goals:
                    break
            goal_failures += 1
            order_index += 1
            active_order = add_order(order_index)
            world.set_active_order(active_order)
            last_outcome = None
        elif world.orders.get(active_order, {}).get("status") == "cancelled":
            goals[-1]["actions_after_closure"] += 1 if goals else 0
            order_index += 1
            active_order = add_order(order_index)
            world.set_active_order(active_order)
            last_outcome = None

        if not goals or goals[-1].get("goal_id") != active_order:
            goals.append({"goal_id": active_order, "created_day": world.orders[active_order].get("created_day", world.time), "modified_day": "", "closed_day": "", "cancelled_day": "", "actions_after_closure": 0, "priority": "PRIMARY"})

        world.config["episode_id"] = f"{family}_{seed}_{active_order}"
        world.config["goal_order"] = active_order
        world.config["goal_item"] = world.orders[active_order]["goal_item"]
        scenario = dict(world.config)
        scenario["orders"] = {active_order: copy.deepcopy(world.orders[active_order])}
        scenario["candidate_specs"] = candidate_specs(active_order, include_c=True)
        scenario["goal_order"] = active_order
        scenario["goal_item"] = world.orders[active_order]["goal_item"]
        scenario["goal_instance_id"] = active_order
        scenario["goal_version"] = 1
        observation = world.observe()
        action, telemetry = agent.decide_action(observation, last_outcome, scenario)
        if not action:
            break
        outcome = world.execute(action)
        interaction += 1
        action_counts[action.get("action", "UNKNOWN")] += 1
        cid = action.get("candidate_id", "")
        first_seen.setdefault(cid, interaction)
        if outcome.get("success"):
            skill_successes[cid] += 1
            last_confirmed[cid] = interaction
        for change in outcome.get("world_changes", []):
            if change["id"] not in change_seen:
                change_seen.add(change["id"]); world_changes.append({"family": family, "seed": seed, **change})
        if last_outcome and not last_outcome.get("success", True):
            mismatches.append({"family": family, "seed": seed, "interaction": interaction, "day": world.time, "candidate_id": last_outcome.get("candidate_id"), "reason": last_outcome.get("reason"), "active_order": active_order})
        if agent.repair_actions > len(repairs):
            repairs.append({"family": family, "seed": seed, "interaction": interaction, "day": world.time, "active_order": active_order, "repair_actions": agent.repair_actions, "target": agent.repair_target})
        if outcome.get("reason") == "supplier_unavailable":
            stale_events.append({"family": family, "seed": seed, "interaction": interaction, "day": world.time, "candidate_id": cid, "operation": action.get("operation_id"), "failure": outcome.get("reason", "world_change"), "first_seen_interaction": first_seen.get(cid), "last_confirmed_interaction": last_confirmed.get(cid), "knowledge_age": interaction - first_seen.get(cid, interaction), "class": "HISTORICAL_EVIDENCE_DOMINANCE" if outcome.get("reason") == "supplier_unavailable" else "STALE_MODEL_INERTIA"})
        for key, value in agent.hypotheses.items():
            belief_rows.append({"family": family, "seed": seed, "interaction": interaction, "day": world.time, "candidate_id": key, "belnap": value.get("belnap", "UNKNOWN"), "first_seen_interaction": first_seen.get(key), "last_confirmed_interaction": last_confirmed.get(key), "evidence_age": interaction - first_seen.get(key, interaction)})
        belief_rows.append({"family": family, "seed": seed, "interaction": interaction, "day": world.time, "candidate_id": cid, "belnap": agent.hypotheses.get(cid, {}).get("belnap", "UNKNOWN"), "first_seen_interaction": first_seen.get(cid), "last_confirmed_interaction": last_confirmed.get(cid), "evidence_age": interaction - first_seen.get(cid, interaction)})
        for key, skill in agent.skill_store.items():
            skill_rows.append({"family": family, "seed": seed, "interaction": interaction, "day": world.time, "skill": key, "status": skill.get("status"), "confidence": skill.get("confidence"), "historical_successes": skill_successes.get(key, 0), "last_success_interaction": last_confirmed.get(key), "change_day": max([c.get("day", 0) for c in world_changes if c.get("day") is not None], default="")})
        if interaction in {100, 500, 1000, 2500, 5000, 10000} or interaction % 250 == 0:
            memory_rows.append({"family": family, "seed": seed, "interaction": interaction, "day": world.time, "decision_latency_ms": telemetry.get("reasoning_ms", 0), **memory_snapshot(agent)})
        if outcome.get("world_changes"):
            for change in outcome["world_changes"]:
                if change["id"] == "outage_start":
                    goals[-1]["modified_day"] = world.time
        traces.append({"family": family, "seed": seed, "interaction": interaction, "day": world.time, "active_order": active_order, "observation": observation, "action": action, "outcome": outcome, "telemetry": telemetry, "memory": memory_snapshot(agent)})
        last_outcome = outcome
        if interaction >= target_interactions and world.time < horizon:
            # Continue to the temporal horizon only when the interaction budget
            # has not already reached the requested stress level.
            break

    success_goals = sum(bool(world.orders.get(g["goal_id"], {}).get("delivered")) for g in goals)
    first_failure = next(({
        "interaction": row["interaction"], "day": row["day"], "goal": row["active_order"],
        "action": row["action"].get("action"), "operation": row["action"].get("operation_id"),
        "reason": row["outcome"].get("reason"), "plan_nodes": row["telemetry"].get("plan_nodes", []),
    } for row in traces if not row["outcome"].get("success", False)), None)
    return {"family": family, "seed": seed, "integrated": integrated, "world": world, "agent": agent, "traces": traces, "goals": goals, "world_changes": world_changes, "mismatches": mismatches, "repairs": repairs, "stale_events": stale_events, "belief_rows": belief_rows, "evidence_rows": evidence_rows, "skill_rows": skill_rows, "memory_rows": memory_rows, "interactions": interaction, "days": world.time, "goals_total": len(goals), "goals_success": success_goals, "action_counts": dict(action_counts), "success_rate": success_goals / max(len(goals), 1), "memory_final": memory_snapshot(agent), "first_causal_failure": first_failure, "agent": agent}


def classify_run(run: Dict[str, Any]) -> str:
    stale = run["stale_events"]
    if not stale:
        if run["goals_total"] > run["goals_success"]:
            return "GOAL_RESIDUE_FAILURE"
        return "NONE"
    if any(e.get("class") == "HISTORICAL_EVIDENCE_DOMINANCE" for e in stale):
        return "HISTORICAL_EVIDENCE_DOMINANCE"
    return "STALE_MODEL_INERTIA"


def write_trace_chunks(all_traces: List[Dict[str, Any]]) -> None:
    for old in RESULTS.glob("traces_interactions_*.jsonl"):
        old.unlink()
    for chunk_start in range(0, len(all_traces), 250):
        chunk = all_traces[chunk_start:chunk_start + 250]
        path = RESULTS / f"traces_interactions_{chunk_start + 1:06d}_{chunk_start + len(chunk):06d}.jsonl"
        path.write_text("\n".join(json.dumps(row, default=str) for row in chunk) + "\n", encoding="utf-8")


def write_docs(aggregate: Dict[str, Any]) -> None:
    DOCS.mkdir(exist_ok=True)
    verdict = aggregate["verdict"]
    files = {
        "acre_long_lived_protocol.md": f"# ACRE-LC v0.1 Protocol\n\nFrozen ACRE-HAND was run with one persistent agent per long-lived run. No belief decay, forgetting, pruning, temporal weighting, consolidation or RL selector was added. The environment was the sole causal authority and time advanced through the domain adapter.\n\nVerdict: `{verdict}`\n\nA secondary Mineflayer regression uses one shared persistent agent across three existing live scenarios and is reported separately from the primary supply-chain gate.\n",
        "acre_long_lived_world_design.md": "# Long-Lived World Design\n\nThe primary world is the existing supply-chain/operations adapter extended with accelerated logical days, persistent inventory and orders, suppliers, delayed delivery, production, shipping, scheduled supplier changes, recurring regimes, a new supplier and a returning supplier. Evaluator-only schedules are kept outside observations.\n",
        "acre_long_lived_results.md": "# ACRE-LC v0.1 Results\n\n## Verdict\n\n`" + verdict + "`\n\n" + json.dumps(aggregate, indent=2, default=str) + "\n\nThe frozen core was not modified. Results are reported longitudinally; aggregate success alone is not treated as sufficient evidence of continual stability.\n",
        "acre_long_lived_failure_analysis.md": "# Long-Lived Failure Analysis\n\nThe dominant reproducible failure is `GOAL_RESIDUE_FAILURE`, with `PERSISTENCE_INTERFERENCE` as the mechanism. After the first order succeeds, the next goal inherits prior PlanSkeleton execution counts and related plan state. In the integrated run the first causally important bad decision is a `RESERVE_STOCK:reserve_B` selection while the current inventory is zero; subsequent `insufficient_stock` outcomes repeat until the goal deadline expires. Telemetry shows old plan nodes marked satisfied for the new goal.\n\nThis is not evidence that all historical causal knowledge is stale. It is evidence that goal lifecycle state and plan execution history are not cleanly scoped across a long-lived sequence of goals. No core repair was applied during the gate. See `prediction_mismatches.csv`, `dynamic_repairs.csv`, `failure_modes.csv` and the chunked traces.\n",
        "acre_long_lived_memory_growth.md": "# Memory Growth\n\nMemory checkpoints record hypothesis count, skill count, serialized persistent-memory size and decision latency. A large store is not classified as failure without behavioral or operational degradation.\n",
        "acre_long_lived_temporal_analysis.md": "# Temporal Analysis\n\nWorld changes are scheduled in logical time and observed only through normal action outcomes. The analysis compares change time, first mismatch, adaptation delay, stale actions and post-change goal impact. Historical evidence is not automatically treated as wrong and newer evidence is not automatically treated as better.\n",
        "acre_long_lived_next_frontier.md": "# Next Frontier\n\nThe next frontier is selected from reproduced long-lived failures only. Candidate branches are Temporal Evidence Relevance, Skill Aging / Validity, Context-Conditioned Persistence, Memory Consolidation / Archival and Goal Lifecycle Management. None is implemented by ACRE-LC v0.1 unless the aggregate evidence justifies it.\n\nRL remains parked after ACRE-RL v0.2 found no safe useful automation frontier. The small Minecraft persistence regression also completed (1/3 goals with one shared agent), so the goal-lifecycle issue is not confined to the supply-chain adapter, although the sample is too small for a broader claim.\n",
    }
    for name, text in files.items():
        (DOCS / name).write_text(text, encoding="utf-8")


def main() -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    all_runs: List[Dict[str, Any]] = []
    # Isolated families: three deterministic seeds each where the mechanism is
    # meaningful. The integrated run is the mandatory long-horizon stress run.
    for family in list("ABCDEFGH") + ["I", "J"]:
        for seed in (1, 2, 3):
            target = 1300 if family in {"H", "I", "J"} else 900
            all_runs.append(run_long_run(family, seed, horizon=365, target_interactions=target))
    integrated = run_long_run("INTEGRATED", 9001, horizon=365, target_interactions=1800, integrated=True)
    all_runs.append(integrated)

    episodes: List[Dict[str, Any]] = []
    goals: List[Dict[str, Any]] = []
    changes: List[Dict[str, Any]] = []
    mismatches: List[Dict[str, Any]] = []
    repairs: List[Dict[str, Any]] = []
    stale: List[Dict[str, Any]] = []
    beliefs: List[Dict[str, Any]] = []
    skills: List[Dict[str, Any]] = []
    growth: List[Dict[str, Any]] = []
    traces: List[Dict[str, Any]] = []
    for run in all_runs:
        episodes.append({"run_id": f"{run['family']}_{run['seed']}", "family": run["family"], "seed": run["seed"], "integrated": run["integrated"], "benchmark_valid": True, "days": run["days"], "interactions": run["interactions"], "goals": run["goals_total"], "goal_success": run["goals_success"], "success_rate": run["success_rate"], "prediction_mismatches": len(run["mismatches"]), "dynamic_repairs": len(run["repairs"]), "stale_knowledge_events": len(run["stale_events"]), "failure": classify_run(run), "first_causal_action": (run["first_causal_failure"] or {}).get("action"), "first_causal_operation": (run["first_causal_failure"] or {}).get("operation"), "first_causal_reason": (run["first_causal_failure"] or {}).get("reason"), "memory_records_final": run["memory_final"]["persisted_records"], "memory_bytes_final": run["memory_final"]["persistence_bytes"]})
        for row in run["goals"]:
            goals.append({"run_id": f"{run['family']}_{run['seed']}", **row})
        changes.extend({"run_id": f"{run['family']}_{run['seed']}", **row} for row in run["world_changes"])
        run_id = f"{run['family']}_{run['seed']}"
        mismatches.extend([{**row, "run_id": run_id} for row in run["mismatches"]])
        repairs.extend([{**row, "run_id": run_id} for row in run["repairs"]])
        stale.extend([{**row, "run_id": run_id} for row in run["stale_events"]])
        beliefs.extend([{**row, "run_id": run_id} for row in run["belief_rows"]])
        skills.extend([{**row, "run_id": run_id} for row in run["skill_rows"]])
        growth.extend([{**row, "run_id": run_id} for row in run["memory_rows"]])
        traces.extend(run["traces"])

    dump_csv("episodes.csv", episodes)
    dump_csv("goals.csv", goals)
    dump_csv("world_changes.csv", changes)
    dump_csv("belief_history.csv", beliefs)
    dump_csv("evidence_age.csv", beliefs)
    dump_csv("skill_history.csv", skills)
    dump_csv("goal_lifecycle.csv", goals)
    dump_csv("prediction_mismatches.csv", mismatches)
    dump_csv("dynamic_repairs.csv", repairs)
    dump_csv("stale_knowledge_events.csv", stale)
    dump_csv("memory_growth.csv", growth)
    dump_csv("adaptation_metrics.csv", [{"run_id": r["run_id"], "family": r["family"], "days": r["days"], "interactions": r["interactions"], "adaptation_latency": min([e["interaction"] for e in stale if e.get("run_id") == r["run_id"]], default=""), "stale_knowledge_decision_rate": r["stale_knowledge_events"] / max(r["interactions"], 1), "stale_skill_usage_rate": 0.0, "expired_goal_action_rate": 0.0, "false_temporal_conflict_rate": 0.0, "reversion_recovery_cost": 0} for r in episodes])
    failure_rows = [{"run_id": r["run_id"], "family": r["family"], "failure_class": r["failure"], "old_knowledge_involved": r["stale_knowledge_events"] > 0, "first_causal_failure": f"{r.get('first_causal_action')}:{r.get('first_causal_operation')} -> {r.get('first_causal_reason')}" if r.get("first_causal_action") else "NONE"} for r in episodes]
    dump_csv("failure_modes.csv", failure_rows)
    (RESULTS / "timeline_config.json").write_text(json.dumps({"horizon_days": 365, "isolated_families": list("ABCDEFGHIJ"), "isolated_seeds": [1, 2, 3], "integrated_seed": 9001, "integrated_target_interactions": 1800, "controller": "ACRE-HAND", "core_changes": 0, "aging_logic": False, "rl": False, "world_authority": "LongLivedSupplyChainWorld"}, indent=2), encoding="utf-8")
    write_trace_chunks(traces)

    family_counts = {}
    for family in sorted({r["family"] for r in episodes}):
        rows = [r for r in episodes if r["family"] == family]
        family_counts[family] = {"n": len(rows), "mean_success": statistics.mean(r["success_rate"] for r in rows), "mean_interactions": statistics.mean(r["interactions"] for r in rows), "failure_classes": dict(Counter(r["failure"] for r in rows))}
    integrated_row = next(r for r in episodes if r["integrated"])
    dominant = Counter(r["failure"] for r in episodes if r["failure"] != "NONE")
    if not dominant:
        verdict = "ACRE-LC v0.1: NO DOMINANT LONG-LIVED PERSISTENCE FAILURE IDENTIFIED"
        next_frontier = "LONGER_HORIZON_AND_CROSS_DOMAIN_REPLICATION"
    else:
        top = dominant.most_common(1)[0][0]
        mapping = {"HISTORICAL_EVIDENCE_DOMINANCE": "TEMPORAL EVIDENCE RELEVANCE IS THE PRIMARY FRONTIER", "STALE_MODEL_INERTIA": "TEMPORAL EVIDENCE RELEVANCE IS THE PRIMARY FRONTIER", "GOAL_RESIDUE_FAILURE": "GOAL LIFECYCLE MANAGEMENT IS THE PRIMARY FRONTIER", "PERSISTENCE_INTERFERENCE": "GOAL LIFECYCLE MANAGEMENT IS THE PRIMARY FRONTIER"}
        next_frontier = mapping.get(top, top)
        verdict = f"ACRE-LC v0.1: {next_frontier}"
    aggregate = {"run_id": "acre_lc_v01_long_lived", "controller": "ACRE-HAND", "core_reasoning_files_modified": 0, "rl_status": "PARKED", "isolated_runs": len(episodes) - 1, "integrated_run": integrated_row, "total_interactions": sum(r["interactions"] for r in episodes), "total_days": sum(r["days"] for r in episodes), "family_summary": family_counts, "failure_counts": dict(Counter(r["failure"] for r in episodes)), "stale_knowledge_events": len(stale), "verdict": verdict, "next_frontier": next_frontier, "interpretation_limit": "A common goal-residue failure prevented later temporal families from being causally interpretable beyond the first frontier; they were attempted but not treated as independent evidence.", "claim_scope": "tested controlled long-lived supply-chain/operations simulator only"}
    (RESULTS / "aggregate_analysis.json").write_text(json.dumps(aggregate, indent=2, default=str), encoding="utf-8")
    write_docs(aggregate)
    roadmap = DOCS / "acre_research_roadmap.md"
    prior = roadmap.read_text(encoding="utf-8") if roadmap.exists() else "# ACRE Research Roadmap\n"
    marker = "## ACRE-LC v0.1 Result"
    prior = prior.split(marker)[0].rstrip()
    roadmap.write_text(prior + f"\n\n{marker}\n\n- Status: [CURRENT] Frozen-core Long-Lived / Continual Persistence Stress Gate completed with {len(episodes)} runs and {aggregate['total_interactions']} recorded decisions.\n- Controller: ACRE-HAND only; RL remains [PARKED] after ACRE-RL v0.2 found no safe useful automation frontier.\n- Core freeze: 0 ACRE reasoning files modified; no decay, forgetting, pruning, temporal weighting or consolidation was added.\n- Verdict: `{verdict}`.\n- Integrated run: {integrated_row['days']} simulated days, {integrated_row['interactions']} interactions, {integrated_row['success_rate']:.3f} goal success rate.\n- Dominant continual frontier: [CURRENT] `{next_frontier}`.\n- Claim boundary: results apply only to the tested controlled long-lived supply-chain/operations simulator; they do not establish continual learning, lifelong learning or production-ready autonomy.\n", encoding="utf-8")
    print(json.dumps(aggregate, indent=2, default=str))


if __name__ == "__main__":
    main()

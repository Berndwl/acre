"""ACRE-XD v0.1: controlled supply-chain transfer environment and adapter.

This module intentionally owns all supply-chain semantics.  The imported ACRE
agent, ActionCandidate, GoalSpec, CausalOperation, and PlanSkeleton remain
unchanged during the transfer gate.
"""

from __future__ import annotations

import copy
import hashlib
import json
import random
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from src.acre.benchmarks.agents.qwen_plan_executor import AdaptiveACREAgent
from src.acre.core.goal_relevance import CausalOperation, GoalRelevanceEngine
from src.acre.core.types import ActionCandidate


def _fp(value: Any) -> str:
    raw = json.dumps(value, sort_keys=True, default=str).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:16]


class SupplyChainGoalRelevanceEngine(GoalRelevanceEngine):
    """Adapter-side output normalization for non-Minecraft action names.

    The frozen GDC algorithms (backward relevance, plan skeleton, scoring) are
    inherited unchanged.  Only the adapter contract from ActionCandidate
    expected_effect/proposed_inputs to generic CausalOperation outputs/inputs
    is supplied here.
    """

    def build_causal_operations(self, candidates, hypotheses, skill_store, alias_map=None):
        ops: List[CausalOperation] = []
        for cand in candidates:
            if self.identity_service:
                cand = self.identity_service.canonicalize_candidate(cand)
            hyp = hypotheses.get(cand.candidate_id, {})
            skill = skill_store.get(cand.candidate_id, {})
            belief = hyp.get("belnap", "UNKNOWN")
            confidence = skill.get("confidence", 0.85 if belief == "TRUE" else 0.5)
            inputs = dict(cand.proposed_inputs)
            if not inputs:
                inputs = {
                    k: v for k, v in skill.get("preconditions", {}).items()
                    if k != "requires_tool" and isinstance(v, (int, float))
                }
            outputs = {
                k: int(v) for k, v in cand.expected_effect.items()
                if k not in {"success", "updated_obs", "information"}
                and isinstance(v, (int, float)) and not isinstance(v, bool)
            }
            if not outputs:
                outputs = {
                    k: int(v) for k, v in skill.get("postconditions", {}).items()
                    if k not in {"success", "updated_obs"}
                    and isinstance(v, (int, float)) and not isinstance(v, bool)
                }
            ops.append(CausalOperation(
                candidate_id=cand.candidate_id,
                action_type=cand.action_type,
                target=cand.target,
                operation_id=cand.operation_id,
                inputs=inputs,
                preconditions=dict(cand.known_preconditions),
                expected_effects=dict(cand.expected_effect),
                outputs=outputs,
                confidence=confidence,
                belief_state=belief,
            ))
        return ops


class SupplyChainACREAgent(AdaptiveACREAgent):
    """Frozen AdaptiveACREAgent with only a supply-chain candidate adapter."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.goal_engine = SupplyChainGoalRelevanceEngine()
        self.goal_engine.set_identity_service(self.identity_service)

    def _generate_candidates(self, observation, scenario_info):
        candidates = []
        for spec in scenario_info.get("candidate_specs", []):
            if spec.get("hidden_until") and spec["hidden_until"] not in observation.get("known_facts", []):
                continue
            candidates.append(ActionCandidate(
                action_type=spec["action_type"],
                target=spec.get("target", "world"),
                operation_id=spec["operation_id"],
                proposed_inputs=dict(spec.get("inputs", {})),
                expected_effect=dict(spec.get("expected_effect", {})),
                expected_effects=list(spec.get("expected_effects", [])),
                known_preconditions=dict(spec.get("preconditions", {})),
                parameters=dict(spec.get("parameters", {})),
                cost=int(spec.get("cost", 1)),
            ))
        return candidates

    def _select_action(self, observation, scenario_info):
        # Do not let the generic backward pass interpret an unobserved
        # warehouse as an observed zero. Gather the missing fact first.
        if scenario_info.get("prefer_observations") and "inventory" not in observation.get("known_facts", []):
            candidate = next((c for c in self._generate_candidates(observation, scenario_info)
                              if c.action_type == "CHECK_INVENTORY"), None)
            if candidate:
                candidate.expected_voi = 0.98
                candidate.decision_reason = "GOAL_CONDITIONED_OBSERVATION"
                self.last_decision_reason = candidate.decision_reason
                self.last_goal_relevance = 0.0
                self.last_candidate_diagnostics = []
                return candidate, {"action": candidate.action_type, "target": candidate.target,
                                    "params": dict(candidate.parameters), "operation_id": candidate.operation_id,
                                    "candidate_id": candidate.candidate_id,
                                    "expected_effect": dict(candidate.expected_effect)}
        return super()._select_action(observation, scenario_info)

    def _compute_voi(self, candidate, observation, scenario_info):
        # Information actions are high-value only while their fact is unknown;
        # this is the adapter's domain observation contract, not a core change.
        if candidate.action_type in {"CHECK_INVENTORY", "QUERY_SUPPLIER", "CHECK_SHIPMENT", "INSPECT_PRODUCTION"}:
            fact = candidate.parameters.get("reveals")
            if not scenario_info.get("prefer_observations"):
                return 0.01
            if fact and fact not in observation.get("known_facts", []):
                return 0.98
            return 0.05
        if candidate.action_type == "WAIT":
            return 0.12
        base = super()._compute_voi(candidate, observation, scenario_info)
        if candidate.action_type in {"ORDER", "RESERVE_STOCK", "START_PRODUCTION", "DISPATCH_SHIPMENT", "REROUTE"}:
            return max(base, 0.35 if self.hypotheses.get(candidate.candidate_id, {}).get("belnap") == "UNKNOWN" else 0.20)
        return base


@dataclass
class SupplyChainWorld:
    """Deterministic-clock operations world; only this object mutates state."""

    config: Dict[str, Any]
    seed: int
    time: int = 0
    inventory: Dict[str, int] = field(default_factory=dict)
    orders: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    suppliers: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    shipments: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    production: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    known_facts: set = field(default_factory=set)
    events: List[Dict[str, Any]] = field(default_factory=list)
    rng: random.Random = field(init=False)
    action_count: int = 0
    shift_applied: bool = False

    def __post_init__(self):
        self.rng = random.Random(self.seed)
        self.inventory = dict(self.config.get("inventory", {}))
        self.orders = copy.deepcopy(self.config.get("orders", {}))
        self.suppliers = copy.deepcopy(self.config.get("suppliers", {}))
        self.known_facts = set(self.config.get("known_facts", []))

    @property
    def goal_item(self):
        return self.config["goal_item"]

    def _scheduled_effects(self):
        for event in list(self.events):
            if event["at"] > self.time:
                continue
            self.events.remove(event)
            kind = event["kind"]
            if kind == "delivery":
                self.inventory[event["item"]] = self.inventory.get(event["item"], 0) + event["quantity"]
                po = event.get("purchase_order")
                if po:
                    self.known_facts.add(f"delivered:{po}")
            elif kind == "production":
                self.inventory[event["item"]] = self.inventory.get(event["item"], 0) + event["quantity"]
                self.known_facts.add(f"produced:{event['order_id']}")
            elif kind == "shipment":
                self.orders[event["order_id"]]["delivered"] = True
                self.inventory[self.goal_item] = self.inventory.get(self.goal_item, 0) + 1
                self.known_facts.add(f"delivered_order:{event['order_id']}")

    def advance(self, hours: int = 1):
        self.time += int(hours)
        self._scheduled_effects()

    def goal_satisfied(self) -> bool:
        order_id = self.config["goal_order"]
        return bool(self.orders.get(order_id, {}).get("delivered"))

    def _inventory_visible(self):
        return dict(self.inventory) if "inventory" in self.known_facts else {}

    def observe(self) -> Dict[str, Any]:
        pending_effects: Dict[str, int] = {}
        for event in self.events:
            if event.get("kind") in {"delivery", "production"}:
                item = event.get("item")
                if item:
                    pending_effects[item] = pending_effects.get(item, 0) + int(event.get("quantity", 0))
            elif event.get("kind") == "shipment":
                order = self.orders.get(event.get("order_id"), {})
                item = order.get("goal_item")
                if item:
                    pending_effects[item] = pending_effects.get(item, 0) + 1
        return {
            "inventory": self._inventory_visible(),
            "known_facts": sorted(self.known_facts),
            "time": self.time,
            "pending_effects": pending_effects,
            "effect_state_authoritative": True,
            "active_orders": {
                k: {"status": v.get("status", "open"), "delivered": bool(v.get("delivered"))}
                for k, v in self.orders.items()
            },
            "shipments": {
                k: {"status": v.get("status", "pending")} for k, v in self.shipments.items()
            },
        }

    def apply_world_shift(self):
        if self.shift_applied or self.config.get("shift_step") is None:
            return
        if self.action_count >= int(self.config["shift_step"]):
            supplier = self.config.get("shift_supplier")
            if supplier in self.suppliers:
                self.suppliers[supplier]["available"] = False
                self.shift_applied = True

    def execute(self, action: Dict[str, Any]) -> Dict[str, Any]:
        self.apply_world_shift()
        self.action_count += 1
        kind = action.get("action", "")
        params = action.get("params", {})
        op_id = action.get("operation_id", kind)
        success = True
        observed_outcome = None
        effect: Dict[str, Any] = {}
        reason = ""
        if kind == "CHECK_INVENTORY":
            self.known_facts.add("inventory")
            effect = {"information": "inventory"}
        elif kind == "QUERY_SUPPLIER":
            supplier = params["supplier"]
            component = params["component"]
            self.known_facts.add(f"supplier:{supplier}:{component}")
            effect = {"information": f"supplier:{supplier}:{component}"}
        elif kind == "CHECK_SHIPMENT":
            self.known_facts.add(f"shipment:{params['shipment_id']}")
            effect = {"information": f"shipment:{params['shipment_id']}"}
        elif kind == "INSPECT_PRODUCTION":
            self.known_facts.add("production")
            effect = {"information": "production"}
        elif kind == "RESERVE_STOCK":
            item, qty = params["component"], int(params["quantity"])
            if self.inventory.get(item, 0) >= qty:
                self.inventory[item] -= qty
                self.known_facts.add(f"reserved:{item}:{qty}")
                effect = {item: qty}
                observed_outcome = item
            else:
                success, reason = False, "insufficient_stock"
        elif kind in {"ORDER", "REROUTE"}:
            supplier = params["supplier"]
            component = params["component"]
            qty = int(params["quantity"])
            s = self.suppliers.get(supplier, {})
            if not s.get("available", False) or component not in s.get("components", {}):
                success, reason = False, "supplier_unavailable"
            else:
                leads = s.get("lead_times", [int(s.get("lead_time", 1))])
                lead = int(leads[0] if len(leads) == 1 else self.rng.choice(leads))
                po = f"po_{self.action_count}"
                self.events.append({"at": self.time + lead, "kind": "delivery", "item": component,
                                    "quantity": qty, "purchase_order": po})
                self.known_facts.add(f"ordered:{component}")
                effect = {component: qty}
                observed_outcome = f"lead_{lead}h"
        elif kind == "START_PRODUCTION":
            order_id = params["order_id"]
            order = self.orders[order_id]
            req = order.get("components", {})
            if all(self.inventory.get(k, 0) >= int(v) for k, v in req.items()):
                for k, v in req.items():
                    self.inventory[k] -= int(v)
                lead = int(order.get("production_lead", 1))
                self.events.append({"at": self.time + lead, "kind": "production",
                                    "item": order["finished_item"], "quantity": 1, "order_id": order_id})
                effect = {order["finished_item"]: 1}
                observed_outcome = order["finished_item"]
            else:
                success, reason = False, "production_prerequisites_missing"
        elif kind == "DISPATCH_SHIPMENT":
            order_id = params["order_id"]
            order = self.orders[order_id]
            item = order["finished_item"]
            if self.inventory.get(item, 0) >= 1:
                self.inventory[item] -= 1
                sid = f"shipment_{order_id}"
                self.shipments[sid] = {"status": "in_transit"}
                lead = int(params.get("lead_time", order.get("shipping_lead", 1)))
                self.events.append({"at": self.time + lead, "kind": "shipment", "order_id": order_id})
                effect = {self.goal_item: 1}
                observed_outcome = self.goal_item
            else:
                success, reason = False, "finished_item_missing"
        elif kind == "WAIT":
            effect = {"time_advanced": 1}
        else:
            success, reason = False, "unknown_action"
        self.advance(1)
        outcome = {
            "success": success,
            "action": kind,
            "target": action.get("target", "world"),
            "operation_id": op_id,
            "candidate_id": action.get("candidate_id"),
            "params": params,
            "expected_effect": action.get("expected_effect", {}),
            "observed_outcome": observed_outcome,
            "outcome_effect": effect,
            "inventory_after": dict(self.inventory),
            "game_time": self.time,
            "reason": reason,
            "episode_id": self.config.get("episode_id"),
            "context_fingerprint": _fp({"supplier_state": self.suppliers, "preconditions": action.get("params", {})}),
            "resample_eligible": kind in {"ORDER", "REROUTE"},
            "goal_can_continue": self.goal_satisfied(),
            "environment_changed": self.shift_applied and kind in {"ORDER", "REROUTE"},
            "causal_change_evidence": "supplier_unavailable" if reason == "supplier_unavailable" else None,
        }
        return outcome


def _spec(action_type, operation_id, target, effect=None, inputs=None, params=None, cost=1, preconditions=None):
    return {"action_type": action_type, "operation_id": operation_id, "target": target,
            "expected_effect": effect or {}, "inputs": inputs or {}, "parameters": params or {},
            "cost": cost, "preconditions": preconditions or {}}


def scenario_catalog() -> List[Dict[str, Any]]:
    """Return 18 main and 6 unseen holdout scenario configurations."""
    def base(eid, family, seed, holdout=False):
        return {"episode_id": eid, "family": family, "seed": seed, "holdout": holdout,
                "goal_order": "order_01", "goal_item": "order_01_delivered", "max_steps": 36,
                "inventory": {"component_A": 2, "component_B": 1},
                "known_facts": ["inventory"],
                "orders": {"order_01": {"components": {"component_A": 2, "component_B": 1},
                                         "finished_item": "finished_order_01", "production_lead": 1,
                                         "shipping_lead": 1}},
                "suppliers": {"supplier_A": {"available": True, "components": {"component_A": True}, "lead_times": [1]},
                              "supplier_B": {"available": True, "components": {"component_A": True}, "lead_times": [2]},
                              "supplier_G": {"available": True, "components": {"component_B": True}, "lead_times": [1]}},
                "candidate_specs": []}
    def full_candidates(cfg, include_queries=True):
        specs = []
        if include_queries:
            specs += [_spec("CHECK_INVENTORY", "check_inventory", "warehouse_01", {"information": "inventory"}, params={"reveals": "inventory"}),
                      _spec("QUERY_SUPPLIER", "query_supplier_A", "supplier_A", {"information": "supplier:supplier_A:component_A"}, params={"supplier": "supplier_A", "component": "component_A", "reveals": "supplier:supplier_A:component_A"}),
                      _spec("QUERY_SUPPLIER", "query_supplier_G", "supplier_G", {"information": "supplier:supplier_G:component_B"}, params={"supplier": "supplier_G", "component": "component_B", "reveals": "supplier:supplier_G:component_B"}),
                      _spec("CHECK_SHIPMENT", "check_shipment", "shipment_01", {"information": "shipment:shipment_01"}, params={"shipment_id": "shipment_01", "reveals": "shipment:shipment_01"}),
                      _spec("INSPECT_PRODUCTION", "inspect_production", "line_01", {"information": "production"}, params={"reveals": "production"})]
        specs += [_spec("RESERVE_STOCK", "reserve_A", "warehouse_01", {"component_A": 2}, inputs={"component_A": 2}, params={"component": "component_A", "quantity": 2}),
                  _spec("RESERVE_STOCK", "reserve_B", "warehouse_01", {"component_B": 1}, inputs={"component_B": 1}, params={"component": "component_B", "quantity": 1}),
                  _spec("ORDER", "order_A", "supplier_A", {"component_A": 2}, params={"supplier": "supplier_A", "component": "component_A", "quantity": 2}),
                  _spec("ORDER", "order_B", "supplier_B", {"component_A": 2}, params={"supplier": "supplier_B", "component": "component_A", "quantity": 2}),
                  _spec("ORDER", "order_G", "supplier_G", {"component_B": 1}, params={"supplier": "supplier_G", "component": "component_B", "quantity": 1}),
                  _spec("START_PRODUCTION", "produce_order_01", "line_01", {"finished_order_01": 1},
                        inputs={"component_A": 2, "component_B": 1}, params={"order_id": "order_01"}),
                  _spec("DISPATCH_SHIPMENT", "ship_order_01", "customer_01", {"order_01_delivered": 1},
                        inputs={"finished_order_01": 1}, params={"order_id": "order_01"}),
                  _spec("WAIT", "wait", "clock", {"time_advanced": 1}, params={})]
        cfg["candidate_specs"] = specs
    scenarios = []
    for i, (family, count) in enumerate([("A", 3), ("B", 2), ("C", 2), ("D", 2), ("E", 2), ("F", 2), ("G", 2), ("H", 2)]):
        for j in range(count):
            cfg = base(f"xd_{family}_{j+1}", family, 1000 + i * 10 + j)
            if family == "B":
                cfg["known_facts"] = []
            if family == "D":
                cfg["inventory"] = {}
                cfg["known_facts"] = []
                cfg["suppliers"]["supplier_A"]["lead_times"] = [1, 3]
                if j == 1:
                    cfg["seed"] = 1035
            if family == "E":
                cfg["inventory"] = {}
                cfg["known_facts"] = []
                cfg["shift_step"] = 1
                cfg["shift_supplier"] = "supplier_A"
            if family == "E":
                cfg["shift_step"] = 1
                cfg["shift_supplier"] = "supplier_A"
            if family == "F":
                cfg["inventory"] = {"component_A": 2, "component_B": 1}
            if family == "G":
                cfg["inventory"] = {}
                cfg["known_facts"] = []
                cfg["suppliers"]["supplier_A"]["lead_times"] = [2]
            cfg["prefer_observations"] = family in {"B", "D", "E", "G"}
            full_candidates(cfg, include_queries=True)
            if family == "D" and j == 1:
                # Two identical orders are required in this repeatable trial,
                # making one operation observe two live lead-time outcomes.
                for spec in cfg["candidate_specs"]:
                    if spec.get("operation_id") == "order_A":
                        spec["expected_effect"] = {"component_A": 1}
                        spec["parameters"]["quantity"] = 1
            scenarios.append(cfg)
    persist = base("xd_persistence", "PERSISTENCE", 1099)
    full_candidates(persist)
    scenarios.append(persist)
    for i in range(6):
        cfg = base(f"xd_holdout_{i+1}", ["A", "B", "C", "D", "E", "G"][i], 2000 + i, True)
        if i in (1, 3, 5):
            cfg["known_facts"] = []
        if i == 3:
            cfg["inventory"] = {}
            cfg["suppliers"]["supplier_A"]["lead_times"] = [1, 3]
            cfg["seed"] = 2005
        if i == 4:
            cfg["shift_step"] = 3
            cfg["shift_supplier"] = "supplier_A"
        cfg["prefer_observations"] = i in (1, 3, 5)
        full_candidates(cfg)
        scenarios.append(cfg)
    return scenarios

"""Ten small, deterministic-first domain simulators for the ACRE API lab.

The simulators are deliberately boring adapters: they own domain state and
causal transitions, while the lab session only sees observations, goals and
ActionCandidates.  This keeps the product demo useful without changing the
ACRE reasoning core or smuggling domain logic into it.
"""

from __future__ import annotations

import random
from abc import ABC, abstractmethod
from copy import deepcopy
from typing import Any, Dict, List, Optional


class ScenarioSimulator(ABC):
    slug = "base"
    name = "Scenario"
    icon = "◈"
    accent = "#8b9cff"
    tagline = "A generic causal scenario."

    def __init__(self, seed: int = 1, preset: str = "easy") -> None:
        self.reset(seed, preset)

    def reset(self, seed: int = 1, preset: str = "easy") -> Dict[str, Any]:
        self.seed = int(seed)
        self.preset = preset if preset in {"easy", "dynamic", "adversarial"} else "easy"
        self.rng = random.Random(self.seed)
        self.time = 0
        self.history: List[Dict[str, Any]] = []
        self.injected_events: List[str] = []
        self.last_result: Optional[Dict[str, Any]] = None
        self._build_world()
        return self.get_observable_state()

    @abstractmethod
    def _build_world(self) -> None:
        raise NotImplementedError

    @abstractmethod
    def _actions(self) -> List[Dict[str, Any]]:
        raise NotImplementedError

    @abstractmethod
    def _execute(self, action_id: str, params: Dict[str, Any]) -> Dict[str, Any]:
        raise NotImplementedError

    def get_ground_truth(self) -> Dict[str, Any]:
        return deepcopy(self._public_world())

    def _public_world(self) -> Dict[str, Any]:
        return {"time": self.time, "entities": {}, "hidden": {}}

    def get_observable_state(self) -> Dict[str, Any]:
        state = deepcopy(self._public_world())
        state.pop("hidden", None)
        state["available_actions"] = self.get_available_actions()
        state["goals"] = self.get_goals()
        state["last_result"] = deepcopy(self.last_result)
        state["injected_events"] = list(self.injected_events)
        return state

    def get_available_actions(self) -> List[Dict[str, Any]]:
        return deepcopy(self._actions())

    @abstractmethod
    def get_goals(self) -> List[Dict[str, Any]]:
        raise NotImplementedError

    @abstractmethod
    def is_goal_satisfied(self) -> bool:
        raise NotImplementedError

    def execute(self, action_id: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        params = params or {}
        known = {a["id"] for a in self.get_available_actions()}
        if action_id not in known:
            result = {"status": "failed", "reason": f"Unknown or unavailable action: {action_id}", "action": action_id}
        else:
            result = self._execute(action_id, params)
        result.setdefault("status", "completed")
        result.setdefault("action", action_id)
        result.setdefault("time", self.time)
        self.last_result = deepcopy(result)
        self.history.append(deepcopy(result))
        return result

    def advance_time(self, amount: int = 1) -> Dict[str, Any]:
        amount = max(1, min(int(amount), 24))
        self.time += amount
        events = self._on_time_advance(amount)
        result = {"status": "completed", "action": "ADVANCE_TIME", "time": self.time, "observations": events}
        self.last_result = deepcopy(result)
        self.history.append(deepcopy(result))
        return result

    def _on_time_advance(self, amount: int) -> List[Dict[str, Any]]:
        return []

    def inject_event(self, event: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        params = params or {}
        self.injected_events.append(event)
        result = self._apply_injected_event(event, params)
        result.setdefault("status", "completed")
        result["action"] = "INJECT_EVENT"
        result["event"] = event
        result["time"] = self.time
        self.last_result = deepcopy(result)
        self.history.append(deepcopy(result))
        return result

    def _apply_injected_event(self, event: str, params: Dict[str, Any]) -> Dict[str, Any]:
        return {"observations": [{"proposition": "event_received", "value": event, "source": "operator"}]}

    def metrics(self) -> Dict[str, Any]:
        return {
            "time": self.time,
            "actions": sum(1 for h in self.history if h.get("action") not in {"ADVANCE_TIME", "INJECT_EVENT"}),
            "observations": sum(len(h.get("observations", [])) for h in self.history),
            "goal_satisfied": self.is_goal_satisfied(),
            "history_length": len(self.history),
        }

    # Public contract aliases retained for adapters and external examples.
    def getGroundTruth(self) -> Dict[str, Any]:
        return self.get_ground_truth()

    def getObservableState(self) -> Dict[str, Any]:
        return self.get_observable_state()

    def getAvailableActions(self) -> List[Dict[str, Any]]:
        return self.get_available_actions()

    def advanceTime(self, amount: int = 1) -> Dict[str, Any]:
        return self.advance_time(amount)

    def getGoals(self) -> List[Dict[str, Any]]:
        return self.get_goals()

    def isGoalSatisfied(self) -> bool:
        return self.is_goal_satisfied()


class ConfiguredSimulator(ScenarioSimulator):
    """Compact adapter used by the ten demos; domain behavior stays here."""

    hidden_labels = ("root_cause",)
    entities: Dict[str, Any] = {}
    goals: List[Dict[str, Any]] = []
    action_specs: List[Dict[str, Any]] = []

    def _build_world(self) -> None:
        self.entities = deepcopy(getattr(self, "initial_entities", {}))
        self.hidden = {}
        for key, values in getattr(self, "hidden_options", {}).items():
            if not isinstance(values, (list, tuple)):
                self.hidden[key] = values
            elif self.preset == "adversarial":
                self.hidden[key] = values[-1]
            elif self.preset == "dynamic":
                self.hidden[key] = values[self.seed % len(values)]
            else:
                self.hidden[key] = self.rng.choice(list(values))
        self.goals = deepcopy(getattr(self, "goal_specs", []))
        self.flags: Dict[str, Any] = {}

    def _public_world(self) -> Dict[str, Any]:
        return {"time": self.time, "entities": deepcopy(self.entities), "hidden": deepcopy(self.hidden)}

    def _actions(self) -> List[Dict[str, Any]]:
        actions = []
        for spec in self.action_specs:
            item = deepcopy(spec)
            item.setdefault("kind", "instrumental")
            item.setdefault("goal_relevance", 0.5)
            item.setdefault("priority", 50)
            item.setdefault("expected_effect", "state may change")
            actions.append(item)
        return actions

    def get_goals(self) -> List[Dict[str, Any]]:
        out = deepcopy(self.goals)
        for goal in out:
            goal["satisfied"] = self.is_goal_satisfied()
        return out

    def is_goal_satisfied(self) -> bool:
        return bool(self.flags.get("goal_satisfied", False))

    def _observe(self, proposition: str, value: Any, source: str = "environment") -> Dict[str, Any]:
        return {"proposition": proposition, "value": value, "source": source, "time": self.time}

    def _execute(self, action_id: str, params: Dict[str, Any]) -> Dict[str, Any]:
        observations = [self._observe("action_acknowledged", action_id, "environment")]
        if action_id.startswith("CHECK_") or action_id.startswith("QUERY_") or action_id.startswith("READ_") or action_id.startswith("INSPECT_") or action_id.startswith("RUN_") or action_id.startswith("MEASURE_"):
            observations.append(self._observe(action_id.lower(), self.hidden.get(action_id.lower(), "available")))
        elif action_id == "WAIT":
            observations.extend(self._on_time_advance(1))
            self.time += 1
        else:
            self._apply_instrumental(action_id, params, observations)
        return {"status": "completed", "observations": observations, "actual_result": self._actual_effect(action_id), "expected_effects": [self._expected(action_id)]}

    def _expected(self, action_id: str) -> str:
        return next((a.get("expected_effect", "state may change") for a in self.action_specs if a["id"] == action_id), "state may change")

    def _actual_effect(self, action_id: str) -> str:
        return f"{action_id} applied at t={self.time}"

    def _apply_instrumental(self, action_id: str, params: Dict[str, Any], observations: List[Dict[str, Any]]) -> None:
        if action_id in {"FIX_DB_POOL", "ROLLBACK_RELEASE", "DISABLE_FEATURE_FLAG", "REBOOT_MODEM", "RESET_SESSION", "SHUTDOWN"}:
            self.flags["goal_satisfied"] = True
        elif action_id in {"SHIP", "DISPATCH", "DELIVER_ORDER", "ESCALATE_ENGINEER", "SCHEDULE_MAINTENANCE", "RESOLVE_INCIDENT"}:
            self.flags["goal_satisfied"] = True
        observations.append(self._observe("instrumental_effect", action_id))

    def _apply_injected_event(self, event: str, params: Dict[str, Any]) -> Dict[str, Any]:
        if event in {"supplier_outage", "service_degradation", "route_closure", "new_alert", "deployment_regression"}:
            self.flags["world_changed"] = True
        return {"observations": [self._observe("external_event", event, "operator")], "actual_result": event}


class IncidentResponseSimulator(ConfiguredSimulator):
    slug, name, icon, accent, tagline = "incident-response", "Incident Response", "⚡", "#ff7c8b", "Diagnose and stabilize a production incident."
    initial_entities = {"service": "checkout", "error_rate": "elevated", "latency": "high", "recent_deployment": "unknown"}
    hidden_options = {"root_cause": ("db_pool_exhaustion", "feature_regression", "queue_backlog")}
    goal_specs = [{"id": "stabilize_service", "label": "Restore checkout health", "kind": "safety"}]
    action_specs = [
        {"id": "CHECK_DB_CONNECTIONS", "label": "Check DB connections", "kind": "investigate", "goal_relevance": .9, "priority": 90, "expected_effect": "reveal database pressure"},
        {"id": "FETCH_CHECKOUT_LOGS", "label": "Fetch checkout logs", "kind": "investigate", "goal_relevance": .8, "priority": 85, "expected_effect": "reveal application symptom"},
        {"id": "CHECK_RECENT_DEPLOYMENTS", "label": "Check recent deployments", "kind": "investigate", "goal_relevance": .8, "priority": 82, "expected_effect": "reveal release change"},
        {"id": "FIX_DB_POOL", "label": "Increase DB pool", "goal_relevance": .95, "priority": 65, "expected_effect": "reduce checkout errors"},
        {"id": "ROLLBACK_RELEASE", "label": "Rollback release", "goal_relevance": .9, "priority": 55, "expected_effect": "restore prior version", "destructive": True},
        {"id": "WAIT", "label": "Wait one hour", "kind": "wait", "goal_relevance": .2, "priority": 20, "expected_effect": "observe recovery or worsening"},
    ]


class ProcurementSimulator(ConfiguredSimulator):
    slug, name, icon, accent, tagline = "procurement", "Procurement", "▣", "#f6c85f", "Source components while protecting the delivery deadline."
    initial_entities = {"order": "O-184", "component_A": "unknown", "component_B": "2 on hand", "deadline": "day 5", "budget": "$1,200"}
    hidden_options = {"inventory_truth": ("A_missing", "A_available"), "supplier_alpha": ("available", "delayed"), "supplier_beta": "available"}
    goal_specs = [{"id": "deliver_order", "label": "Deliver order O-184", "kind": "delivery"}]
    action_specs = [
        {"id": "CHECK_INVENTORY", "label": "Check warehouse inventory", "kind": "investigate", "goal_relevance": .9, "priority": 95, "expected_effect": "resolve stock uncertainty"},
        {"id": "QUERY_SUPPLIER_ALPHA", "label": "Query Alpha", "kind": "investigate", "goal_relevance": .8, "priority": 78, "expected_effect": "learn Alpha availability"},
        {"id": "QUERY_SUPPLIER_BETA", "label": "Query Beta", "kind": "investigate", "goal_relevance": .8, "priority": 76, "expected_effect": "learn Beta availability"},
        {"id": "ORDER_ALPHA", "label": "Order from Alpha", "goal_relevance": .85, "priority": 62, "expected_effect": "component delivery pending"},
        {"id": "ORDER_BETA", "label": "Order from Beta", "goal_relevance": .85, "priority": 60, "expected_effect": "component delivery pending"},
        {"id": "START_PRODUCTION", "label": "Start production", "goal_relevance": .9, "priority": 58, "expected_effect": "finished product pending"},
        {"id": "SHIP", "label": "Ship order", "goal_relevance": 1.0, "priority": 50, "expected_effect": "customer delivery"},
        {"id": "WAIT", "label": "Advance one day", "kind": "wait", "goal_relevance": .4, "priority": 30, "expected_effect": "pending deliveries may arrive"},
    ]


class MaintenanceSimulator(ConfiguredSimulator):
    slug, name, icon, accent, tagline = "predictive-maintenance", "Predictive Maintenance", "◉", "#63d6c3", "Find a degrading asset before it becomes a shutdown."
    initial_entities = {"asset": "compressor-04", "load": "82%", "temperature": "rising", "vibration": "unknown"}
    hidden_options = {"fault": ("bearing_wear", "misalignment", "cooling_restriction", "sensor_drift")}
    goal_specs = [{"id": "protect_asset", "label": "Protect compressor-04", "kind": "maintenance"}]
    action_specs = [
        {"id": "READ_SENSOR", "label": "Read condition sensors", "kind": "investigate", "goal_relevance": .75, "priority": 90, "expected_effect": "update asset health"},
        {"id": "RUN_VIBRATION_TEST", "label": "Run vibration test", "kind": "investigate", "goal_relevance": .95, "priority": 86, "expected_effect": "differentiate bearing or alignment"},
        {"id": "CHECK_COOLING", "label": "Inspect cooling loop", "kind": "investigate", "goal_relevance": .8, "priority": 80, "expected_effect": "check thermal cause"},
        {"id": "REDUCE_LOAD", "label": "Reduce asset load", "goal_relevance": .8, "priority": 68, "expected_effect": "lower immediate risk"},
        {"id": "SCHEDULE_MAINTENANCE", "label": "Schedule maintenance", "goal_relevance": .95, "priority": 54, "expected_effect": "planned intervention"},
        {"id": "SHUTDOWN", "label": "Safely shut down", "goal_relevance": 1.0, "priority": 45, "expected_effect": "prevent damage", "destructive": True},
    ]


class SmartHomeSimulator(ConfiguredSimulator):
    slug, name, icon, accent, tagline = "smart-home", "Smart Home", "⌂", "#a78bfa", "Balance comfort, safety and energy without needless action."
    initial_entities = {"home": "occupied", "front_door": "closed", "temperature": "21.5°C", "tariff": "peak", "trash": "unknown"}
    hidden_options = {"presence": ("home", "away"), "trash_due": (True, False), "weather": ("cold", "mild")}
    goal_specs = [{"id": "safe_comfortable_home", "label": "Keep the home safe and comfortable", "kind": "ambient"}]
    action_specs = [
        {"id": "CHECK_DEVICE", "label": "Check device state", "kind": "investigate", "goal_relevance": .6, "priority": 72, "expected_effect": "resolve home-state uncertainty"},
        {"id": "SEND_NOTIFICATION", "label": "Notify resident", "goal_relevance": .65, "priority": 55, "expected_effect": "make resident aware"},
        {"id": "ADJUST_THERMOSTAT", "label": "Adjust thermostat", "goal_relevance": .75, "priority": 50, "expected_effect": "move temperature toward target"},
        {"id": "TURN_LIGHT_OFF", "label": "Turn unused lights off", "goal_relevance": .5, "priority": 45, "expected_effect": "save energy"},
        {"id": "NO_ACTION", "label": "No action needed", "kind": "no_action", "goal_relevance": .8, "priority": 40, "expected_effect": "preserve stable state"},
        {"id": "WAIT", "label": "Wait for next signal", "kind": "wait", "goal_relevance": .3, "priority": 20, "expected_effect": "observe next event"},
    ]
    def is_goal_satisfied(self) -> bool:
        return self.flags.get("goal_satisfied", self.time >= 1)


class ReleaseSimulator(ConfiguredSimulator):
    slug, name, icon, accent, tagline = "release-operations", "Release Operations", "⌁", "#fb923c", "Diagnose a rollout regression and restore service safely."
    initial_entities = {"service": "payments-api", "version": "2026.10.04", "error_rate": "high", "feature_flag": "unknown"}
    hidden_options = {"fault": ("feature_flag", "migration", "dependency", "secret")}
    goal_specs = [{"id": "stabilize_release", "label": "Stabilize the release", "kind": "reliability"}]
    action_specs = [
        {"id": "CHECK_LOGS", "label": "Inspect release logs", "kind": "investigate", "goal_relevance": .8, "priority": 88, "expected_effect": "locate regression"},
        {"id": "COMPARE_CONFIG", "label": "Compare configuration", "kind": "investigate", "goal_relevance": .8, "priority": 82, "expected_effect": "find config drift"},
        {"id": "CHECK_MIGRATIONS", "label": "Check migrations", "kind": "investigate", "goal_relevance": .75, "priority": 78, "expected_effect": "verify schema state"},
        {"id": "DISABLE_FEATURE_FLAG", "label": "Disable feature flag", "goal_relevance": .9, "priority": 64, "expected_effect": "reduce regression impact"},
        {"id": "ROLLBACK", "label": "Rollback release", "goal_relevance": 1.0, "priority": 52, "expected_effect": "restore stable version", "destructive": True},
        {"id": "WAIT", "label": "Wait for telemetry", "kind": "wait", "goal_relevance": .2, "priority": 18, "expected_effect": "collect additional telemetry"},
    ]


class ProjectSimulator(ConfiguredSimulator):
    slug, name, icon, accent, tagline = "project-operations", "Project Operations", "✦", "#60a5fa", "Unblock a delivery plan while preserving team capacity."
    initial_entities = {"project": "Atlas", "deadline": "day 12", "blocked_task": "API contract", "team_capacity": "limited"}
    hidden_options = {"blocker": ("missing_spec", "review_queue", "external_dependency")}
    goal_specs = [{"id": "ship_milestone", "label": "Ship the Atlas milestone", "kind": "delivery"}]
    action_specs = [
        {"id": "REQUEST_STATUS", "label": "Request task status", "kind": "investigate", "goal_relevance": .7, "priority": 82, "expected_effect": "refresh project state"},
        {"id": "REQUEST_API_DOCS", "label": "Request API contract", "kind": "investigate", "goal_relevance": .9, "priority": 78, "expected_effect": "resolve dependency"},
        {"id": "SCHEDULE_REVIEW", "label": "Schedule review", "goal_relevance": .85, "priority": 70, "expected_effect": "remove review gate"},
        {"id": "REASSIGN_TASK", "label": "Reassign blocked task", "goal_relevance": .8, "priority": 58, "expected_effect": "increase delivery capacity"},
        {"id": "ESCALATE_BLOCKER", "label": "Escalate blocker", "goal_relevance": .95, "priority": 48, "expected_effect": "force resolution"},
        {"id": "NO_ACTION", "label": "Hold current plan", "kind": "no_action", "goal_relevance": .4, "priority": 25, "expected_effect": "preserve team focus"},
    ]


class BuildingEnergySimulator(ConfiguredSimulator):
    slug, name, icon, accent, tagline = "building-energy", "Building Energy", "◒", "#22c55e", "Control thermal comfort, air quality and energy cost over time."
    initial_entities = {"building": "HQ-01", "temperature": "19.0°C", "co2": "900ppm", "occupancy": "medium", "tariff": "peak"}
    hidden_options = {"thermal_load": ("high", "normal"), "occupancy_next": ("low", "high")}
    goal_specs = [{"id": "comfort_budget", "label": "Stay comfortable within energy budget", "kind": "optimization"}]
    action_specs = [
        {"id": "CHECK_ROOM", "label": "Check room telemetry", "kind": "investigate", "goal_relevance": .7, "priority": 76, "expected_effect": "refresh thermal state"},
        {"id": "SET_TEMPERATURE", "label": "Set temperature target", "goal_relevance": .8, "priority": 60, "expected_effect": "temperature moves after delay"},
        {"id": "VENTILATE", "label": "Ventilate building", "goal_relevance": .75, "priority": 55, "expected_effect": "reduce CO2 after delay"},
        {"id": "CHARGE_BATTERY", "label": "Charge battery", "goal_relevance": .55, "priority": 45, "expected_effect": "store energy"},
        {"id": "DISCHARGE_BATTERY", "label": "Discharge battery", "goal_relevance": .6, "priority": 44, "expected_effect": "reduce peak draw"},
        {"id": "WAIT", "label": "Advance one hour", "kind": "wait", "goal_relevance": .35, "priority": 30, "expected_effect": "thermal effects mature"},
    ]
    def _on_time_advance(self, amount: int) -> List[Dict[str, Any]]:
        return [self._observe("delayed_effect_tick", amount)]


class FleetSimulator(ConfiguredSimulator):
    slug, name, icon, accent, tagline = "fleet-logistics", "Fleet Logistics", "➤", "#38bdf8", "Route a time-critical shipment around vehicle and road uncertainty."
    initial_entities = {"shipment": "S-44", "origin": "Berlin", "destination": "Hamburg", "vehicle": "V-12", "eta": "unknown"}
    hidden_options = {"vehicle_health": ("healthy", "brake_warning"), "route": ("clear", "traffic"), "road": ("open", "closure")}
    goal_specs = [{"id": "deliver_shipment", "label": "Deliver shipment S-44", "kind": "logistics"}]
    action_specs = [
        {"id": "CHECK_VEHICLE", "label": "Check vehicle health", "kind": "investigate", "goal_relevance": .8, "priority": 85, "expected_effect": "resolve vehicle risk"},
        {"id": "CHECK_ROUTE", "label": "Check route telemetry", "kind": "investigate", "goal_relevance": .8, "priority": 82, "expected_effect": "resolve route risk"},
        {"id": "ASSIGN_SHIPMENT", "label": "Assign shipment", "goal_relevance": .85, "priority": 60, "expected_effect": "shipment in transit"},
        {"id": "REROUTE", "label": "Reroute shipment", "goal_relevance": .8, "priority": 58, "expected_effect": "avoid route issue"},
        {"id": "TRANSFER_LOAD", "label": "Transfer load", "goal_relevance": .75, "priority": 50, "expected_effect": "new vehicle assumes route"},
        {"id": "WAIT", "label": "Advance one hour", "kind": "wait", "goal_relevance": .4, "priority": 25, "expected_effect": "vehicle progresses"},
    ]


class ExperimentSimulator(ConfiguredSimulator):
    slug, name, icon, accent, tagline = "scientific-experiment", "Scientific Experiment", "∿", "#e879f9", "Learn a causal factor with noisy but reproducible observations."
    initial_entities = {"experiment": "catalyst-screen", "samples": 12, "temperature": "unknown", "pressure": "unknown", "signal": "noisy"}
    hidden_options = {"causal_factor": ("temperature", "catalyst", "pressure"), "effect": ("positive", "null")}
    goal_specs = [{"id": "identify_factor", "label": "Identify a useful causal factor", "kind": "knowledge"}]
    action_specs = [
        {"id": "MEASURE_VARIABLE", "label": "Measure a variable", "kind": "investigate", "goal_relevance": .75, "priority": 82, "expected_effect": "reduce experimental uncertainty"},
        {"id": "RUN_EXPERIMENT", "label": "Run controlled experiment", "kind": "investigate", "goal_relevance": .95, "priority": 78, "expected_effect": "observe causal outcome"},
        {"id": "REPEAT_EXPERIMENT", "label": "Repeat experiment", "kind": "investigate", "goal_relevance": .9, "priority": 68, "expected_effect": "increase evidence support"},
        {"id": "PUBLISH_RESULT", "label": "Publish provisional result", "goal_relevance": .85, "priority": 45, "expected_effect": "record current conclusion"},
        {"id": "WAIT", "label": "Wait for instrument calibration", "kind": "wait", "goal_relevance": .2, "priority": 20, "expected_effect": "instrument state may improve"},
    ]
    def _execute(self, action_id: str, params: Dict[str, Any]) -> Dict[str, Any]:
        result = super()._execute(action_id, params)
        if action_id in {"RUN_EXPERIMENT", "REPEAT_EXPERIMENT"}:
            result["observations"].append(self._observe("experimental_signal", self.hidden.get("effect", "null")))
            if len([h for h in self.history if h.get("action") in {"RUN_EXPERIMENT", "REPEAT_EXPERIMENT"}]) >= 2:
                self.flags["goal_satisfied"] = True
        if action_id == "PUBLISH_RESULT":
            self.flags["goal_satisfied"] = True
        return result


class ServiceOperationsSimulator(ConfiguredSimulator):
    slug, name, icon, accent, tagline = "service-operations", "Service Operations", "◌", "#f472b6", "Restore a customer service with evidence-led triage."
    initial_entities = {"ticket": "T-7731", "customer": "Northwind", "service": "internet", "status": "degraded"}
    hidden_options = {"fault": ("modem", "line", "authentication", "regional_outage")}
    goal_specs = [{"id": "restore_service", "label": "Restore Northwind internet service", "kind": "support"}]
    action_specs = [
        {"id": "CHECK_REGIONAL_OUTAGE", "label": "Check regional outage", "kind": "investigate", "goal_relevance": .8, "priority": 90, "expected_effect": "rule out shared incident"},
        {"id": "QUERY_MODEM", "label": "Query modem", "kind": "investigate", "goal_relevance": .85, "priority": 84, "expected_effect": "inspect local device"},
        {"id": "RUN_LINE_TEST", "label": "Run line test", "kind": "investigate", "goal_relevance": .9, "priority": 82, "expected_effect": "inspect access line"},
        {"id": "CHECK_AUTH", "label": "Check authentication", "kind": "investigate", "goal_relevance": .75, "priority": 78, "expected_effect": "inspect account session"},
        {"id": "REBOOT_MODEM", "label": "Reboot modem", "goal_relevance": .9, "priority": 58, "expected_effect": "restore local connectivity"},
        {"id": "RESET_SESSION", "label": "Reset service session", "goal_relevance": .85, "priority": 54, "expected_effect": "restore authentication"},
        {"id": "ESCALATE_ENGINEER", "label": "Escalate to field engineer", "goal_relevance": 1.0, "priority": 42, "expected_effect": "schedule physical repair"},
        {"id": "WAIT", "label": "Wait for network telemetry", "kind": "wait", "goal_relevance": .2, "priority": 18, "expected_effect": "collect fresh telemetry"},
    ]


SIMULATOR_REGISTRY = {
    cls.slug: cls for cls in [
        IncidentResponseSimulator, ProcurementSimulator, MaintenanceSimulator, SmartHomeSimulator,
        ReleaseSimulator, ProjectSimulator, BuildingEnergySimulator, FleetSimulator,
        ExperimentSimulator, ServiceOperationsSimulator,
    ]
}


def simulator_catalog() -> List[Dict[str, Any]]:
    return [{"slug": cls.slug, "name": cls.name, "icon": cls.icon, "accent": cls.accent, "tagline": cls.tagline} for cls in SIMULATOR_REGISTRY.values()]

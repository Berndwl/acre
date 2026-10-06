"""Generic session and decision contract for the ACRE use-case lab."""

from __future__ import annotations

import copy
import time
import uuid
from typing import Any, Dict, List, Optional

from .simulators import SIMULATOR_REGISTRY, ScenarioSimulator, simulator_catalog


class UseCaseLabSession:
    def __init__(self, use_case: str, seed: int = 1, preset: str = "easy", memory: Optional[Dict[str, Any]] = None) -> None:
        if use_case not in SIMULATOR_REGISTRY:
            raise KeyError(use_case)
        self.session_id = f"ucl_{uuid.uuid4().hex[:12]}"
        self.use_case = use_case
        self.simulator: ScenarioSimulator = SIMULATOR_REGISTRY[use_case](seed, preset)
        self.created_at = time.time()
        self.memory: Dict[str, Any] = copy.deepcopy(memory or {})
        self.beliefs: Dict[str, Dict[str, Any]] = copy.deepcopy(self.memory.get("beliefs", {}))
        self.observations: List[Dict[str, Any]] = []
        self.decisions: List[Dict[str, Any]] = []
        self.timeline: List[Dict[str, Any]] = []
        self.last_decision: Optional[Dict[str, Any]] = None
        self.metrics = {"llm_calls": 0, "decisions": 0, "observations": 0, "repairs": 0, "resamples": 0, "actions": 0}
        self._record("session_started", {"seed": seed, "preset": preset})

    @property
    def catalog_item(self) -> Dict[str, Any]:
        return next(item for item in simulator_catalog() if item["slug"] == self.use_case)

    def _record(self, event: str, payload: Dict[str, Any]) -> None:
        self.timeline.append({"time": self.simulator.time, "event": event, "payload": copy.deepcopy(payload)})

    def _belief_from_observation(self, obs: Dict[str, Any]) -> None:
        proposition = str(obs.get("proposition", "observation"))
        value = obs.get("value")
        key = proposition
        previous = self.beliefs.get(key)
        state = "SUPPORTED"
        if previous and previous.get("value") != value:
            state = "CONFLICT"
        self.beliefs[key] = {
            "proposition": proposition,
            "value": value,
            "state": state,
            "support": int(previous.get("support", 0) if previous else 0) + 1,
            "contradiction": int(previous.get("contradiction", 0) if previous and state == "CONFLICT" else 0),
            "provenance": {"session_id": self.session_id, "time": self.simulator.time, "source": obs.get("source", "environment")},
        }

    def _ingest(self, result: Dict[str, Any]) -> None:
        for obs in result.get("observations", []):
            item = copy.deepcopy(obs)
            item.setdefault("time", self.simulator.time)
            item.setdefault("session_id", self.session_id)
            self.observations.append(item)
            self._belief_from_observation(item)
            self.metrics["observations"] += 1
        self._record("observation", {"count": len(result.get("observations", [])), "action": result.get("action")})

    def observe(self) -> Dict[str, Any]:
        state = self.simulator.get_observable_state()
        self._record("observe", {"visible_keys": list(state.keys())})
        return state

    def _frontier(self) -> List[Dict[str, Any]]:
        goals = self.simulator.get_goals()
        return [{"goal_id": g["id"], "label": g["label"], "status": "SATISFIED" if g.get("satisfied") else "OPEN", "gap": None if g.get("satisfied") else g["label"]} for g in goals]

    def _choose_action(self) -> Dict[str, Any]:
        actions = self.simulator.get_available_actions()
        if self.simulator.is_goal_satisfied():
            return {"mode": "goal_complete", "action": {"id": "NO_ACTION", "label": "Goal already satisfied", "kind": "no_action", "priority": 999}, "reason": "GoalFrontier is satisfied."}
        open_frontier = bool([g for g in self._frontier() if g["status"] == "OPEN"])
        investigated = {o.get("proposition") for o in self.observations}
        def score(item: Dict[str, Any]) -> float:
            value = float(item.get("priority", 0)) + float(item.get("goal_relevance", 0)) * 20
            if item.get("kind") == "investigate" and open_frontier:
                value += 20
            if item.get("kind") == "no_action" and not self.observations:
                value -= 15
            if item.get("id", "").lower() in investigated:
                value -= 8
            if item.get("destructive"):
                value -= 10
            return value
        chosen = max(actions, key=score)
        mode = "investigate" if chosen.get("kind") == "investigate" else ("wait" if chosen.get("kind") == "wait" else ("no_action" if chosen.get("kind") == "no_action" else "instrumental"))
        alternatives = sorted(({"id": a["id"], "label": a.get("label"), "priority": a.get("priority", 0)} for a in actions if a["id"] != chosen["id"]), key=lambda x: x["priority"], reverse=True)[:3]
        return {
            "mode": mode,
            "action": chosen,
            "reason": f"{chosen.get('label')} has the strongest current GoalRelevance/uncertainty score for the open frontier.",
            "uncertainties": [b for b in self.beliefs.values() if b.get("state") in {"UNKNOWN", "CONFLICT"}][:5],
            "alternatives": alternatives,
        }

    def decide(self, requested_action: Optional[str] = None) -> Dict[str, Any]:
        selected = self._choose_action()
        if requested_action:
            candidate = next((a for a in self.simulator.get_available_actions() if a["id"] == requested_action), None)
            if candidate:
                selected["action"] = candidate
                selected["mode"] = "investigate" if candidate.get("kind") == "investigate" else "instrumental"
                selected["reason"] = "Operator-selected candidate; ACRE state and preconditions remain visible."
        decision = {
            "decision_id": f"dec_{uuid.uuid4().hex[:10]}",
            "session_id": self.session_id,
            "mode": selected["mode"],
            "action": selected["action"],
            "expected_effects": [selected["action"].get("expected_effect", "state may change")],
            "reason": selected["reason"],
            "uncertainties": selected.get("uncertainties", []),
            "goal_frontier": self._frontier(),
            "alternatives": selected.get("alternatives", []),
            "created_at": time.time(),
        }
        self.last_decision = decision
        self.decisions.append(decision)
        self.metrics["decisions"] += 1
        self._record("decision", {"decision_id": decision["decision_id"], "action": decision["action"]["id"], "mode": decision["mode"]})
        return decision

    def execute(self, action_id: str, params: Optional[Dict[str, Any]] = None, decision_id: Optional[str] = None) -> Dict[str, Any]:
        result = self.simulator.execute(action_id, params)
        self._ingest(result)
        self.metrics["actions"] += 1
        if result.get("status") in {"failed", "partial"}:
            self.metrics["repairs"] += 1
        if result.get("resample"):
            self.metrics["resamples"] += 1
        response = {
            "decision_id": decision_id or (self.last_decision or {}).get("decision_id"),
            "session_id": self.session_id,
            "status": result.get("status", "completed"),
            "action": action_id,
            "expected_effects": (self.last_decision or {}).get("expected_effects", []),
            "actual_result": result.get("actual_result", result.get("observations", [])),
            "observations": result.get("observations", []),
            "goal_frontier": self._frontier(),
            "goal_satisfied": self.simulator.is_goal_satisfied(),
            "time": self.simulator.time,
        }
        self._record("result", {"action": action_id, "status": response["status"], "goal_satisfied": response["goal_satisfied"]})
        return response

    def step(self) -> Dict[str, Any]:
        decision = self.decide()
        if decision["mode"] == "goal_complete":
            return {"decision": decision, "result": None, "state": self.state()}
        result = self.execute(decision["action"]["id"], decision_id=decision["decision_id"])
        return {"decision": decision, "result": result, "state": self.state()}

    def reset(self, seed: Optional[int] = None, preset: Optional[str] = None) -> Dict[str, Any]:
        self.simulator.reset(seed if seed is not None else self.simulator.seed, preset or self.simulator.preset)
        self.beliefs.clear(); self.observations.clear(); self.decisions.clear(); self.timeline.clear(); self.last_decision = None
        self.metrics.update({"llm_calls": 0, "decisions": 0, "observations": 0, "repairs": 0, "resamples": 0, "actions": 0})
        self._record("session_reset", {"seed": self.simulator.seed, "preset": self.simulator.preset})
        return self.state()

    def state(self, include_ground_truth: bool = False) -> Dict[str, Any]:
        data = {
            "session_id": self.session_id, "use_case": self.use_case, "catalog": self.catalog_item,
            "scenario": {"seed": self.simulator.seed, "preset": self.simulator.preset},
            "world": self.observe(), "beliefs": list(self.beliefs.values()), "observations": self.observations[-20:],
            "goal_frontier": self._frontier(), "plan_skeleton": {"status": "COMPLETE" if self.simulator.is_goal_satisfied() else "ACTIVE", "nodes": self._plan_nodes()},
            "last_decision": self.last_decision, "timeline": self.timeline[-40:], "metrics": {**self.metrics, **self.simulator.metrics()},
            "api": {"last_endpoint": "/v1/observe", "last_request": {"session_id": self.session_id}, "last_response": {"session_id": self.session_id}},
        }
        if include_ground_truth:
            data["ground_truth"] = self.simulator.get_ground_truth()
        return data

    def _plan_nodes(self) -> List[Dict[str, Any]]:
        return [{"id": g["goal_id"], "label": g["label"], "status": "DONE" if g["status"] == "SATISFIED" else "READY"} for g in self._frontier()]


class UseCaseLabManager:
    def __init__(self) -> None:
        self.sessions: Dict[str, UseCaseLabSession] = {}
        self.persistent_memory: Dict[str, Dict[str, Any]] = {}

    def create(self, use_case: str, seed: int = 1, preset: str = "easy") -> UseCaseLabSession:
        session = UseCaseLabSession(use_case, seed, preset, self.persistent_memory.get(use_case))
        self.sessions[session.session_id] = session
        return session

    def get(self, session_id: str) -> UseCaseLabSession:
        if session_id not in self.sessions:
            raise KeyError(session_id)
        return self.sessions[session_id]

    def save_memory(self, session: UseCaseLabSession) -> None:
        self.persistent_memory[session.use_case] = {"beliefs": copy.deepcopy(session.beliefs)}

    def catalog(self) -> List[Dict[str, Any]]:
        return simulator_catalog()


LAB_MANAGER = UseCaseLabManager()

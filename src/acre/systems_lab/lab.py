"""Session manager and experiment orchestration for ACRE Systems Lab."""

from __future__ import annotations

import copy
import uuid
from typing import Any, Dict, List, Optional

from .contracts import Provenance
from .playgrounds import PLAYGROUND_REGISTRY, playground_catalog


class SystemsLabSession:
    def __init__(self, playground: str, seed: int = 1) -> None:
        if playground not in PLAYGROUND_REGISTRY:
            raise KeyError(playground)
        self.session_id = f"sys_session_{uuid.uuid4().hex[:10]}"
        self.playground = PLAYGROUND_REGISTRY[playground](seed)
        self.last_decision: Dict[str, Any] = {}

    def state(self, include_ground_truth: bool = False) -> Dict[str, Any]:
        data = self.playground.state()
        data["session_id"] = self.session_id
        data["last_decision"] = copy.deepcopy(self.last_decision)
        data["provenance_legend"] = {p.name: p.value for p in Provenance}
        if not include_ground_truth:
            data["ground_truth"] = {"hidden": True}
        return data

    def step(self, action: Optional[str] = None, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        if action is None:
            recommendation = self.playground.recommend_action()
            candidate = recommendation["action"]
            action = candidate["id"]
            self.last_decision = {"action": candidate, "mode": recommendation["mode"], "reason": recommendation["reason"]}
        else:
            candidate = next((x for x in self.playground.get_available_actions() if x["id"] == action), {"id": action, "label": action})
            self.last_decision = {"action": candidate, "mode": "operator_selected", "reason": "Operator selected this valid adapter action."}
        result = self.playground.execute(action, params or {})
        return {"session_id": self.session_id, "decision": copy.deepcopy(self.last_decision), "result": result, "state": self.state()}


class LearningSession:
    """Provider-neutral active-learning contract used by the race teacher API."""

    def __init__(self, learner_id: str, goal: Dict[str, Any], seed: int = 1) -> None:
        self.learning_id = f"learning_{uuid.uuid4().hex[:10]}"
        self.learner_id = learner_id
        self.goal = goal
        self.seed = seed
        self.observations: List[Dict[str, Any]] = []
        self.results: List[Dict[str, Any]] = []
        self.hypotheses: List[Dict[str, Any]] = []
        self.experiments: List[Dict[str, Any]] = []

    def observe(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        self.observations.extend(payload.get("observations", []))
        self.experiments = copy.deepcopy(payload.get("available_experiments", self.experiments))
        return self.state()

    def next_experiment(self) -> Dict[str, Any]:
        failures = [o for o in self.observations if o.get("result", {}).get("crash")]
        section = failures[-1].get("context", {}).get("track_section", "hairpin_3") if failures else "hairpin_3"
        candidates = [e for e in self.experiments if e.get("track_section") == section]
        chosen = candidates[0] if candidates else (self.experiments[0] if self.experiments else {"id": "exp_default", "track_section": section, "entry_speed": 110})
        hypothesis = {"statement": f"Entry speed above the current threshold causes instability in {section}.", "state": "partially_supported", "provenance": Provenance.ACRE_BELIEVED.value}
        if hypothesis not in self.hypotheses: self.hypotheses.append(hypothesis)
        return {"learning_id": self.learning_id, "next_experiment": chosen, "mode": "information_gain", "reason": {"summary": "Failure is concentrated in the selected section and the safe transition remains unresolved."}, "hypotheses": self.hypotheses, "unknowns": ["maximum stable entry speed"]}

    def result(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        self.results.append(copy.deepcopy(payload))
        return self.state()

    def state(self) -> Dict[str, Any]:
        return {"learning_id": self.learning_id, "learner_id": self.learner_id, "goal": self.goal, "observations": self.observations, "results": self.results, "hypotheses": self.hypotheses, "available_experiments": self.experiments, "provenance": Provenance.ACRE_BELIEVED.value}


class SystemsLabManager:
    def __init__(self) -> None:
        self.sessions: Dict[str, SystemsLabSession] = {}
        self.learning_sessions: Dict[str, LearningSession] = {}

    def create(self, playground: str, seed: int = 1) -> SystemsLabSession:
        session = SystemsLabSession(playground, seed)
        self.sessions[session.session_id] = session
        return session

    def get(self, session_id: str) -> SystemsLabSession:
        if session_id not in self.sessions: raise KeyError(session_id)
        return self.sessions[session_id]

    def evaluate(self, playground: str, seeds: Optional[List[int]] = None) -> Dict[str, Any]:
        if playground not in PLAYGROUND_REGISTRY: raise KeyError(playground)
        return PLAYGROUND_REGISTRY[playground](seeds[0] if seeds else 1).run_evaluation(seeds or [1, 2, 3, 4, 5])

    def create_learning(self, learner_id: str, goal: Dict[str, Any], seed: int = 1) -> LearningSession:
        session = LearningSession(learner_id, goal, seed)
        self.learning_sessions[session.learning_id] = session
        return session

    def get_learning(self, learning_id: str) -> LearningSession:
        if learning_id not in self.learning_sessions: raise KeyError(learning_id)
        return self.learning_sessions[learning_id]

    def catalog(self) -> List[Dict[str, Any]]:
        return playground_catalog()


SYSTEMS_LAB = SystemsLabManager()

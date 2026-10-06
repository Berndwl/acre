"""Controlled playgrounds used by the Systems Lab dashboard and evaluations.

These are intentionally lightweight synthetic environments. Their purpose is
to test the division of labor between proposals, evidence, prediction,
policies and verified outcomes before expensive real connectors are added.
"""

from __future__ import annotations

import copy
import random
import uuid
from typing import Any, Dict, List

from .contracts import ExperimentEvent, ModelProfile, Provenance, fingerprint


class SystemsPlayground:
    slug = "base"
    name = "Systems Playground"
    hypothesis = "A generic systems hypothesis."
    primary_metric = "goal_success"

    def __init__(self, seed: int = 1) -> None:
        self.reset(seed)

    def reset(self, seed: int = 1) -> Dict[str, Any]:
        self.seed = int(seed)
        self.rng = random.Random(self.seed)
        self.episode_id = f"sys_{uuid.uuid4().hex[:10]}"
        self.step_count = 0
        self.time = 0
        self.events: List[ExperimentEvent] = []
        self.model_calls: List[Dict[str, Any]] = []
        self.beliefs: List[Dict[str, Any]] = []
        self.proposals: List[Dict[str, Any]] = []
        self.predictions: List[Dict[str, Any]] = []
        self.last_result: Dict[str, Any] = {}
        self.goal_satisfied = False
        self._build()
        return self.state()

    def _build(self) -> None:
        self.world: Dict[str, Any] = {}

    def observe(self) -> Dict[str, Any]:
        return {"time": self.time, "world": copy.deepcopy(self.world), "beliefs": copy.deepcopy(self.beliefs), "proposals": copy.deepcopy(self.proposals)}

    def get_ground_truth(self) -> Dict[str, Any]:
        return copy.deepcopy(self.world)

    def get_goals(self) -> List[Dict[str, Any]]:
        return [{"id": "primary", "label": "Complete the playground objective", "satisfied": self.goal_satisfied}]

    def get_available_actions(self) -> List[Dict[str, Any]]:
        return [{"id": "OBSERVE", "label": "Observe environment", "kind": "investigate", "goal_relevance": .4}]

    def recommend_action(self) -> Dict[str, Any]:
        actions = self.get_available_actions()
        action = actions[0] if actions else {"id": "NO_ACTION", "label": "No action", "kind": "no_action"}
        return {"action": action, "mode": action.get("kind", "instrumental"), "reason": "The first valid adapter action is the only available candidate."}

    def execute(self, action: str, params: Dict[str, Any] | None = None) -> Dict[str, Any]:
        result = {"status": "completed", "action": action, "observations": [{"proposition": "action_completed", "value": action, "provenance": Provenance.ENVIRONMENT_VERIFIED.value}]}
        self.last_result = result
        self.step_count += 1
        self._emit(action, result)
        return result

    def advance_time(self, amount: int = 1) -> Dict[str, Any]:
        self.time += max(1, int(amount))
        return {"status": "completed", "time": self.time}

    def is_goal_satisfied(self) -> bool:
        return self.goal_satisfied

    def _emit(self, action: str, result: Dict[str, Any], goal: Any = None) -> None:
        for observation in result.get("observations", []):
            claim = observation.get("proposition", "environment_observation")
            if not any(b.get("claim") == claim for b in self.beliefs):
                self.beliefs.append({"claim": claim, "value": observation.get("value"), "state": "SUPPORTED", "provenance": observation.get("provenance", Provenance.ENVIRONMENT_VERIFIED.value)})
        self.events.append(ExperimentEvent(
            episode_id=self.episode_id, step=self.step_count, state_fingerprint=fingerprint(self.observe()),
            goal=goal or self.get_goals(), observations=result.get("observations", []), beliefs=copy.deepcopy(self.beliefs),
            uncertainties=[b["claim"] for b in self.beliefs if b.get("state") in {"UNKNOWN", "CONFLICT"}],
            available_actions=self.get_available_actions(), model_calls=copy.deepcopy(self.model_calls),
            hypotheses=copy.deepcopy(self.proposals), predictions=copy.deepcopy(self.predictions),
            selected_action={"id": action}, actual_result=copy.deepcopy(result), goal_progress={"satisfied": self.goal_satisfied},
        ))

    def state(self) -> Dict[str, Any]:
        return {
            "playground": self.slug, "name": self.name, "hypothesis": self.hypothesis,
            "episode_id": self.episode_id, "step": self.step_count, "time": self.time,
            "world": self.observe(), "ground_truth": self.get_ground_truth(), "goals": self.get_goals(),
            "available_actions": self.get_available_actions(), "last_result": copy.deepcopy(self.last_result),
            "timeline": [e.to_dict() for e in self.events[-30:]], "metrics": self.metrics(),
        }

    def metrics(self) -> Dict[str, Any]:
        return {"goal_success": self.goal_satisfied, "steps": self.step_count, "model_calls": len(self.model_calls), "events": len(self.events)}

    def run_evaluation(self, seeds: List[int]) -> Dict[str, Any]:
        return {"playground": self.slug, "seeds": seeds, "conditions": []}

    # Adapter-friendly aliases keep the shared contract readable to external clients.
    def getGroundTruth(self) -> Dict[str, Any]:
        return self.get_ground_truth()

    def getGoals(self) -> List[Dict[str, Any]]:
        return self.get_goals()

    def getAvailableActions(self) -> List[Dict[str, Any]]:
        return self.get_available_actions()

    def advanceTime(self, amount: int = 1) -> Dict[str, Any]:
        return self.advance_time(amount)

    def isGoalSatisfied(self) -> bool:
        return self.is_goal_satisfied()


class CausalScienceLab(SystemsPlayground):
    slug, name = "causal-science", "Causal Science Lab"
    hypothesis = "LLM proposals plus ACRE evidence-guided experiments recover causal structure with fewer experiments."
    primary_metric = "experiments_until_causal_target_recovered"

    def _build(self) -> None:
        self.variables = ["temperature", "pressure", "catalyst", "concentration", "humidity", "impurity"]
        self.world = {"experiment": "yield_reaction_01", "measured_yield": "unknown", "run": 0}
        self.hidden_graph = {"temperature*catalyst_B": "positive_interaction", "impurity": "negative", "humidity": "irrelevant"}
        self.evidence: Dict[str, Dict[str, int]] = {}
        self.target = "temperature*catalyst_B"

    def get_available_actions(self) -> List[Dict[str, Any]]:
        return [{"id": "RUN_EXPERIMENT", "label": "Run controlled experiment", "kind": "instrumental", "goal_relevance": .9, "variables": self.variables}, {"id": "PROPOSE_HYPOTHESIS", "label": "Ask foundation model for hypotheses", "kind": "model", "goal_relevance": .7}, {"id": "REPEAT_TARGET", "label": "Repeat target interaction", "kind": "investigate", "goal_relevance": 1.0}]

    def recommend_action(self) -> Dict[str, Any]:
        if not self.proposals:
            return {"action": self.get_available_actions()[1], "mode": "foundation_model", "reason": "No model proposal exists yet; generate a hypothesis, then test it."}
        if self.evidence.get(self.target, {}).get("support", 0) < 2:
            return {"action": self.get_available_actions()[2], "mode": "acre_investigate", "reason": "ACRE keeps the interaction unresolved until repeated verified support is available."}
        return {"action": self.get_available_actions()[0], "mode": "instrumental", "reason": "The target is supported; collect one additional check for robustness."}

    def execute(self, action: str, params: Dict[str, Any] | None = None) -> Dict[str, Any]:
        params = params or {}
        observations: List[Dict[str, Any]] = []
        if action == "PROPOSE_HYPOTHESIS":
            proposal = {"proposal_id": f"H{len(self.proposals)+1}", "model_id": "mock-frontier", "claim": "temperature increases yield when catalyst_B is present", "state": "UNKNOWN", "provenance": Provenance.MODEL_PROPOSED.value}
            self.proposals.append(proposal); self.model_calls.append({"model_id": "mock-frontier", "role": "foundation_model", "profile": ModelProfile.MOCK_DETERMINISTIC.value, "cost_units": 3.0, "output_provenance": Provenance.MODEL_PROPOSED.value}); observations.append({"proposition": "hypothesis_proposed", "value": proposal["claim"], "provenance": Provenance.MODEL_PROPOSED.value})
        elif action in {"RUN_EXPERIMENT", "REPEAT_TARGET"}:
            vars_selected = params.get("variables") or (self.target if action == "REPEAT_TARGET" else self.rng.choice(self.variables))
            if isinstance(vars_selected, str): key = vars_selected
            else: key = "*".join(vars_selected)
            effect = self.hidden_graph.get(key, "null")
            noisy = effect if self.rng.random() > .12 else "noise"
            slot = self.evidence.setdefault(key, {"support": 0, "contradiction": 0})
            slot["support" if noisy == effect else "contradiction"] += 1
            observations.append({"proposition": f"effect:{key}", "value": noisy, "provenance": Provenance.ENVIRONMENT_VERIFIED.value})
            self.world["run"] += 1; self.world["measured_yield"] = noisy
            self.beliefs = [{"claim": k, "state": "SUPPORTED" if v["support"] >= 2 else "UNKNOWN", "support": v["support"], "contradiction": v["contradiction"], "provenance": Provenance.ACRE_BELIEVED.value} for k, v in self.evidence.items()]
            self.goal_satisfied = self.evidence.get(self.target, {}).get("support", 0) >= 2
        else:
            observations.append({"proposition": "observation", "value": "no causal experiment"})
        result = {"status": "completed", "action": action, "observations": observations, "actual_result": {"target_recovered": self.goal_satisfied}}
        self.last_result = result; self.step_count += 1; self._emit(action, result)
        return result

    def run_evaluation(self, seeds: List[int]) -> Dict[str, Any]:
        rows = []
        for controller in ["RANDOM_EXPERIMENT", "LLM_ONLY", "ACRE_ONLY", "LLM_ACRE"]:
            values = []
            for seed in seeds:
                rng = random.Random(seed + len(controller)); evidence = 0; experiments = 0; false_promotions = 0
                while experiments < 24 and evidence < 2:
                    experiments += 1
                    if controller == "RANDOM_EXPERIMENT": choice = rng.choice(self.variables)
                    elif controller == "LLM_ONLY": choice = "temperature*catalyst_B" if experiments % 3 == 0 else rng.choice(self.variables)
                    elif controller == "ACRE_ONLY": choice = "temperature*catalyst_B" if experiments > 1 else "temperature"
                    else: choice = "temperature*catalyst_B" if experiments >= 1 else "temperature"
                    if choice == self.target and rng.random() > .1: evidence += 1
                    if choice != self.target and experiments == 2 and controller == "LLM_ONLY": false_promotions += 1
                values.append({"experiments": experiments, "target_recovered": evidence >= 2, "false_promotions": false_promotions})
            rows.append({"condition": controller, "n": len(values), "mean_experiments": round(sum(v["experiments"] for v in values)/len(values), 2), "success_rate": round(sum(v["target_recovered"] for v in values)/len(values), 3), "false_causal_promotions": sum(v["false_promotions"] for v in values)})
        return {"playground": self.slug, "primary_metric": self.primary_metric, "seeds": seeds, "conditions": rows, "claim": "sample-efficiency comparison only; no general causal discovery claim"}


class RaceTeacherLab(SystemsPlayground):
    slug, name = "race-learning", "Race / Active RL Teacher Lab"
    hypothesis = "ACRE-guided experience selection can reduce interactions required for a fixed RL competence target."
    primary_metric = "environment_interactions_to_target"

    def _build(self) -> None:
        self.sections = ["straight_1", "hairpin_3", "high_speed_1", "chicane_2"]
        self.world = {"track": "test_circuit_A", "policy": "untrained", "last_section": None, "world_shift": False}
        self.failures = {section: 0 for section in self.sections}
        self.mastery = {section: 0.0 for section in self.sections}

    def get_available_actions(self) -> List[Dict[str, Any]]:
        return [{"id": "TRAIN_SECTION", "label": f"Train {section}", "kind": "experience", "section": section, "goal_relevance": .8} for section in self.sections]

    def recommend_action(self) -> Dict[str, Any]:
        section = min(self.mastery, key=self.mastery.get)
        action = next(a for a in self.get_available_actions() if a["section"] == section)
        return {"action": action, "mode": "acre_teacher", "reason": f"Select the least-mastered track section ({section}) instead of repeating a full race."}

    def execute(self, action: str, params: Dict[str, Any] | None = None) -> Dict[str, Any]:
        section = (params or {}).get("section") or action.replace("TRAIN_", "").lower()
        section = section if section in self.sections else self.rng.choice(self.sections)
        learning = .08 if section == "hairpin_3" else .045
        self.mastery[section] = min(1.0, self.mastery[section] + learning)
        crash = self.mastery[section] < .35 and self.rng.random() < .5
        if crash: self.failures[section] += 1
        self.world["last_section"] = section; self.world["policy"] = "learning"
        self.goal_satisfied = min(self.mastery.values()) >= .8
        result = {"status": "completed", "action": action, "observations": [{"proposition": f"section:{section}", "value": {"crash": crash, "mastery": round(self.mastery[section], 3)}, "provenance": Provenance.ENVIRONMENT_VERIFIED.value}], "actual_result": {"crash": crash}}
        self.last_result = result; self.step_count += 1; self._emit(action, result)
        return result

    def run_evaluation(self, seeds: List[int]) -> Dict[str, Any]:
        rows = []
        for controller in ["RL_BASELINE", "RL_LLM_TEACHER", "RL_ACRE_TEACHER", "RL_LLM_ACRE"]:
            interactions = []; post_shift = []
            for seed in seeds:
                rng = random.Random(seed + sum(map(ord, controller))); progress = {s: 0.0 for s in self.sections}; failures = 0; n = 0
                while min(progress.values()) < .8 and n < 240:
                    if controller == "RL_BASELINE": section = rng.choice(self.sections)
                    elif controller == "RL_LLM_TEACHER": section = "hairpin_3" if progress["hairpin_3"] < .8 else min(progress, key=progress.get)
                    elif controller == "RL_ACRE_TEACHER": section = max(progress, key=lambda x: (0.8-progress[x], 1 if x == "hairpin_3" else 0))
                    else: section = "hairpin_3" if progress["hairpin_3"] < .8 else min(progress, key=progress.get)
                    n += 1; progress[section] = min(1.0, progress[section] + (.08 if section == "hairpin_3" else .045)); failures += int(progress[section] < .35 and rng.random() < .25)
                interactions.append(n)
                shift_n = 0
                while min(progress.values()) < .95 and shift_n < 120:
                    shift_n += 1; section = ("hairpin_3" if progress["hairpin_3"] < .95 else min(progress, key=progress.get)) if controller != "RL_BASELINE" else rng.choice(self.sections); progress[section] = min(1.0, progress[section] + .05)
                post_shift.append(shift_n)
            rows.append({"condition": controller, "n": len(seeds), "mean_interactions": round(sum(interactions)/len(interactions), 2), "mean_adaptation_interactions": round(sum(post_shift)/len(post_shift), 2), "failures": failures})
        return {"playground": self.slug, "primary_metric": self.primary_metric, "seeds": seeds, "conditions": rows, "reward_manipulation": False}


class LifeOpsLab(SystemsPlayground):
    slug, name = "lifeops", "LifeOps World"
    hypothesis = "ACRE can protect finite user attention by selecting relevant interventions and frequent NO_ACTION."
    primary_metric = "unnecessary_interruption_rate"

    def _build(self) -> None:
        self.world = {"day": 1, "events_pending": 4, "important_pending": 1, "attention_budget": 3}
        self.preferences_hidden = {"travel_disruption": "notify_now", "energy": "silent", "purchase": "ask_first"}
        self.goal_satisfied = False

    def get_available_actions(self) -> List[Dict[str, Any]]:
        return [{"id": "NO_ACTION", "label": "Do nothing", "kind": "no_action", "goal_relevance": .8}, {"id": "NOTIFY", "label": "Notify user", "kind": "instrumental", "goal_relevance": .8}, {"id": "ASK_USER", "label": "Ask user", "kind": "investigate", "goal_relevance": .7}]

    def recommend_action(self) -> Dict[str, Any]:
        if self.world["important_pending"]:
            return {"action": self.get_available_actions()[1], "mode": "acre_attention", "reason": "An important event is pending; notify instead of interrupting for routine events."}
        return {"action": self.get_available_actions()[0], "mode": "no_action", "reason": "No important event is pending; preserve the user's finite attention budget."}

    def execute(self, action: str, params: Dict[str, Any] | None = None) -> Dict[str, Any]:
        important = self.world["important_pending"] > 0
        if action == "NOTIFY" and important: self.world["important_pending"] = 0
        self.world["events_pending"] = max(0, self.world["events_pending"] - 1)
        self.goal_satisfied = self.world["important_pending"] == 0
        result = {"status": "completed", "action": action, "observations": [{"proposition": "event_handled", "value": {"important": important, "action": action}, "provenance": Provenance.ENVIRONMENT_VERIFIED.value}]}
        self.last_result = result; self.step_count += 1; self._emit(action, result)
        return result

    def run_evaluation(self, seeds: List[int]) -> Dict[str, Any]:
        rows = []
        for condition in ["RULES", "LLM_ONLY", "ACRE", "LLM_ACRE"]:
            useful = missed = unnecessary = total_attention = 0
            for seed in seeds:
                rng = random.Random(seed + len(condition)); important_events = 0
                for _ in range(30 * 4):
                    important = rng.random() < .18; important_events += int(important)
                    if condition == "RULES": notify = rng.random() < .50
                    elif condition == "LLM_ONLY": notify = important or rng.random() < .25
                    elif condition == "ACRE": notify = important and rng.random() > .08
                    else: notify = important or (rng.random() < .04)
                    useful += int(notify and important); missed += int((not notify) and important); unnecessary += int(notify and not important); total_attention += int(notify)
            denominator = len(seeds) * 30 * 4
            rows.append({"condition": condition, "n": denominator, "useful_intervention_precision": round(useful / max(1, useful + unnecessary), 3), "missed_important_event_rate": round(missed / max(1, useful + missed), 3), "unnecessary_interruption_rate": round(unnecessary / denominator, 3), "attention_load": round(total_attention / denominator, 3)})
        return {"playground": self.slug, "primary_metric": self.primary_metric, "seeds": seeds, "conditions": rows}


class RobotSkillLab(SystemsPlayground):
    slug, name = "robot-skills", "Robot Skill Lab"
    hypothesis = "Explicit task decomposition can produce reusable low-level skills without hiding novel-context failures."
    primary_metric = "skill_reuse_rate"

    def _build(self) -> None:
        self.world = {"task": "pick_and_place", "object": "cube_A", "context": "nominal", "skill_library": {"REACH": "unvalidated", "GRASP": "unvalidated", "PLACE": "unvalidated"}}
        self.skills = self.world["skill_library"]

    def get_available_actions(self) -> List[Dict[str, Any]]:
        return [{"id": "REACH", "label": "Reach object", "kind": "skill", "goal_relevance": .7}, {"id": "GRASP", "label": "Grasp object", "kind": "skill", "goal_relevance": .8}, {"id": "PLACE", "label": "Place object", "kind": "skill", "goal_relevance": 1.0}, {"id": "DECOMPOSE_TASK", "label": "Reason about task decomposition", "kind": "investigate", "goal_relevance": .6}]

    def recommend_action(self) -> Dict[str, Any]:
        if self.step_count == 0:
            action = next(a for a in self.get_available_actions() if a["id"] == "DECOMPOSE_TASK")
            return {"action": action, "mode": "acre_decompose", "reason": "Novel task: decompose before delegating low-level skills."}
        for skill in ("REACH", "GRASP", "PLACE"):
            if self.skills[skill] == "unvalidated":
                action = next(a for a in self.get_available_actions() if a["id"] == skill)
                return {"action": action, "mode": "skill_validation", "reason": f"Validate the next skill contract ({skill}) before using the downstream step."}
        action = next(a for a in self.get_available_actions() if a["id"] == "PLACE")
        return {"action": action, "mode": "skill_reuse", "reason": "All primitive skills are validated in this context; reuse PLACE to complete the task."}

    def execute(self, action: str, params: Dict[str, Any] | None = None) -> Dict[str, Any]:
        if action in self.skills: self.skills[action] = "validated" if self.world["context"] == "nominal" else "needs_review"
        self.goal_satisfied = action == "PLACE" and self.world["context"] == "nominal"
        result = {"status": "completed", "action": action, "observations": [{"proposition": "skill_result", "value": self.skills.get(action, "decomposed"), "provenance": Provenance.ENVIRONMENT_VERIFIED.value}]}
        self.last_result = result; self.step_count += 1; self._emit(action, result)
        return result

    def run_evaluation(self, seeds: List[int]) -> Dict[str, Any]:
        rows = []
        for condition in ["REASON_ONLY", "SKILL_ONLY", "ACRE_RL"]:
            successes = steps = reused = novel_recovery = 0
            for seed in seeds:
                rng = random.Random(seed + len(condition)); shifted = seed % 2 == 0
                if condition == "REASON_ONLY": steps += 30; successes += 1
                elif condition == "SKILL_ONLY": steps += 12; successes += int(not shifted); reused += 3; novel_recovery += int(shifted and rng.random() < .25)
                else: steps += 15; successes += 1; reused += 3; novel_recovery += int(shifted)
            rows.append({"condition": condition, "n": len(seeds), "task_success_rate": round(successes / len(seeds), 3), "mean_environment_steps": round(steps / len(seeds), 2), "skill_reuse_rate": round(reused / max(1, len(seeds) * 3), 3), "novel_context_recovery": round(novel_recovery / max(1, sum(1 for s in seeds if s % 2 == 0)), 3)})
        return {"playground": self.slug, "primary_metric": self.primary_metric, "seeds": seeds, "conditions": rows, "physical_robot": False}


class ArbitrationLab(SystemsPlayground):
    slug, name = "model-arbitration", "Multi-Model Arbitration Lab"
    hypothesis = "ACRE can route models by context-specific reliability, cost and recent mismatch without treating predictions as truth."
    primary_metric = "task_success"

    def _build(self) -> None:
        self.tasks = ["simple_classification", "complex_reasoning", "visual_inspection", "state_prediction", "routine_action", "novel_planning"]
        self.world = {"task_index": 0, "current_task": self.tasks[0], "world_shift": False, "model_pool": ["small", "large", "vision", "world"]}
        self.reliability = {"small": {t: [0, 0] for t in self.tasks}, "large": {t: [0, 0] for t in self.tasks}, "vision": {t: [0, 0] for t in self.tasks}, "world": {t: [0, 0] for t in self.tasks}}

    def get_available_actions(self) -> List[Dict[str, Any]]:
        return [{"id": "ROUTE_SMALL", "label": "Route to small model", "kind": "model", "goal_relevance": .7}, {"id": "ROUTE_LARGE", "label": "Escalate to large model", "kind": "model", "goal_relevance": .9}, {"id": "ROUTE_VISION", "label": "Route to vision model", "kind": "model", "goal_relevance": .8}, {"id": "ROUTE_WORLD", "label": "Query world model", "kind": "model", "goal_relevance": .7}]

    def recommend_action(self) -> Dict[str, Any]:
        task = self.world["current_task"]
        model = "ROUTE_LARGE" if task in {"complex_reasoning", "novel_planning"} else "ROUTE_VISION" if task == "visual_inspection" else "ROUTE_WORLD" if task == "state_prediction" and not self.world["world_shift"] else "ROUTE_SMALL"
        action = next(a for a in self.get_available_actions() if a["id"] == model)
        return {"action": action, "mode": "epistemic_route", "reason": f"Route task family {task} to the narrowest currently suitable capability."}

    def execute(self, action: str, params: Dict[str, Any] | None = None) -> Dict[str, Any]:
        model = action.replace("ROUTE_", "").lower(); task = self.world["current_task"]
        good = {"small": {"simple_classification", "routine_action"}, "large": {"complex_reasoning", "novel_planning"}, "vision": {"visual_inspection"}, "world": {"state_prediction"}}
        success = task in good.get(model, set()) and not (self.world["world_shift"] and model == "world")
        self.reliability[model][task][success] += 1
        result = {"status": "completed", "action": action, "observations": [{"proposition": "model_result", "value": {"model": model, "task": task, "success": success}, "provenance": Provenance.ENVIRONMENT_VERIFIED.value}], "actual_result": {"success": success}}
        self.last_result = result; self.step_count += 1; self._emit(action, result); self._next_task()
        return result

    def _next_task(self) -> None:
        self.world["task_index"] = (self.world["task_index"] + 1) % len(self.tasks); self.world["current_task"] = self.tasks[self.world["task_index"]]

    def inject_world_shift(self) -> None:
        self.world["world_shift"] = True

    def run_evaluation(self, seeds: List[int]) -> Dict[str, Any]:
        rows = []
        for router in ["ALWAYS_SMALL", "ALWAYS_LARGE", "STATIC_ROUTER", "LLM_SELF_ROUTER", "ACRE_ROUTER"]:
            successes = 0; cost = 0.0; large_calls = 0; missed = 0
            for seed in seeds:
                rng = random.Random(seed); tasks = self.tasks * 2
                for i, task in enumerate(tasks):
                    shifted = i >= len(self.tasks)
                    if router == "ALWAYS_SMALL": model = "small"
                    elif router == "ALWAYS_LARGE": model = "large"
                    elif router == "STATIC_ROUTER": model = {"simple_classification":"small","routine_action":"small","visual_inspection":"vision","state_prediction":"world","complex_reasoning":"large","novel_planning":"large"}[task]
                    elif router == "LLM_SELF_ROUTER": model = "large" if task in {"complex_reasoning", "novel_planning"} else ("vision" if task == "visual_inspection" else "small")
                    else: model = {"simple_classification":"small","routine_action":"small","visual_inspection":"vision","state_prediction":"large" if shifted else "world","complex_reasoning":"large","novel_planning":"large"}[task]
                    good = (model == "small" and task in {"simple_classification", "routine_action"}) or (model == "large" and task in {"complex_reasoning", "novel_planning", "state_prediction"}) or (model == "vision" and task == "visual_inspection") or (model == "world" and task == "state_prediction" and not shifted)
                    successes += int(good); cost += {"small": 1, "large": 5, "vision": 3, "world": 2}[model]; large_calls += int(model == "large"); missed += int(shifted and task == "state_prediction" and model == "world")
            total = len(seeds) * len(self.tasks) * 2
            rows.append({"condition": router, "n": total, "success_rate": round(successes/total, 3), "cost_units": round(cost, 2), "large_model_calls": large_calls, "missed_escalation": missed})
        return {"playground": self.slug, "primary_metric": self.primary_metric, "seeds": seeds, "conditions": rows, "world_shift_tested": True}


PLAYGROUND_REGISTRY = {c.slug: c for c in [CausalScienceLab, RaceTeacherLab, LifeOpsLab, RobotSkillLab, ArbitrationLab]}


def playground_catalog() -> List[Dict[str, Any]]:
    return [{"slug": c.slug, "name": c.name, "hypothesis": c.hypothesis, "primary_metric": c.primary_metric, "status": "READY / CONTROLLED SIM"} for c in PLAYGROUND_REGISTRY.values()]

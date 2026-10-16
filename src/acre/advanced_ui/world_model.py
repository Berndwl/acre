"""UI World Models & State-Transition Simulators (Experiment 13).

Models the consequences of UI layout and action choices:
  State_t + Action_t -> Predicted Next State_{t+1} + Outcome
Includes deterministic simulation, learned outcome prediction,
counterfactual branch evaluation, and multi-step UI planning.
"""

from __future__ import annotations

import copy
import math
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

try:
    from acre.advanced_ui.scene_graph import SceneGraph, SceneNode
except ImportError:
    from src.acre.advanced_ui.scene_graph import SceneGraph, SceneNode


@dataclass
class UIState:
    state_id: str
    active_screen: SceneGraph
    user_context: Dict[str, Any] = field(default_factory=dict)
    completed_goals: List[str] = field(default_factory=list)
    pending_goals: List[str] = field(default_factory=list)
    step_number: int = 0


@dataclass
class UIAction:
    action_type: str  # "CLICK_BUTTON", "FILL_SLOT", "NAVIGATE_SCREEN", "CONFIRM_SELECTION"
    target_node_id: str
    payload: Dict[str, Any] = field(default_factory=dict)


@dataclass
class TransitionOutcome:
    next_state: UIState
    reward: float
    is_terminal: bool
    task_completed: bool
    predicted_correction_risk: float
    explanation: str


# ── Variant A: Deterministic UI Simulator ─────────────────────────────────────
class DeterministicUiSimulator:
    """Exact state machine simulator enforcing transition & pre-condition validity."""

    def step(self, state: UIState, action: UIAction) -> TransitionOutcome:
        next_sg = state.active_screen.clone(f"{state.active_screen.graph_id}_step_{state.step_number + 1}")
        next_goals = list(state.pending_goals)
        completed = list(state.completed_goals)
        task_done = False
        correction_risk = 0.0

        if action.action_type == "FILL_SLOT":
            target_node = next_sg.nodes.get(action.target_node_id)
            if target_node:
                target_node.data.update(action.payload)
                target_node.readiness = 1.0
                explanation = f"Filled slot {action.target_node_id} with {action.payload}"
            else:
                explanation = f"Error: target node {action.target_node_id} not found."
                correction_risk = 0.8

        elif action.action_type == "CLICK_BUTTON":
            # If button corresponds to a pending goal, mark completed
            goal_key = action.payload.get("goal") or action.target_node_id
            if goal_key in next_goals:
                next_goals.remove(goal_key)
                completed.append(goal_key)
            task_done = len(next_goals) == 0
            explanation = f"Action clicked: {action.target_node_id} (remaining goals: {len(next_goals)})"

        elif action.action_type == "NAVIGATE_SCREEN":
            explanation = f"Navigated to sub-view {action.payload.get('destination', 'next')}"

        else:
            explanation = f"Default action: {action.action_type}"

        next_state = UIState(
            state_id=f"state_{state.step_number + 1}",
            active_screen=next_sg,
            user_context=copy.deepcopy(state.user_context),
            completed_goals=completed,
            pending_goals=next_goals,
            step_number=state.step_number + 1,
        )

        reward = 1.0 if task_done else 0.2 if len(completed) > len(state.completed_goals) else 0.0
        return TransitionOutcome(
            next_state=next_state,
            reward=reward,
            is_terminal=task_done or (next_state.step_number >= 10),
            task_completed=task_done,
            predicted_correction_risk=correction_risk,
            explanation=explanation,
        )


# ── Variant B: Learned Outcome Predictor ──────────────────────────────────────
class LearnedOutcomePredictor:
    """Predicts probabilistic user behavior: success, correction, and abandonment."""

    def predict_outcome(self, state: UIState, candidate_screen: SceneGraph) -> Dict[str, float]:
        comps = candidate_screen.get_components()
        n_comps = len(comps)

        # Readiness factor
        avg_readiness = sum(c.readiness for c in comps) / max(n_comps, 1)

        # Complexity penalty: screens with >3 cards increase abandonment probability
        complexity = max(0.0, (n_comps - 2) * 0.15)

        # Missing goals penalty
        missing_count = len(state.pending_goals)
        coverage_factor = 1.0 if missing_count <= n_comps else 0.5

        # Calibrated logistic outputs
        p_success = round(max(0.05, min(0.98, avg_readiness * 0.7 + coverage_factor * 0.3 - complexity)), 4)
        p_correction = round(max(0.02, min(0.90, (1.0 - avg_readiness) * 0.6 + complexity * 0.4)), 4)
        p_abandonment = round(max(0.01, min(0.85, complexity * 0.5 + (1.0 - coverage_factor) * 0.3)), 4)

        return {
            "p_task_completed": p_success,
            "p_user_correction": p_correction,
            "p_abandonment": p_abandonment,
            "expected_utility": round(p_success - 1.5 * p_correction - 0.5 * p_abandonment, 4),
        }


# ── Variant C: Counterfactual Evaluation ──────────────────────────────────────
class CounterfactualEvaluator:
    """Simulates competing UI candidate branches from the same state without user exposure."""

    def __init__(self, predictor: Optional[LearnedOutcomePredictor] = None) -> None:
        self.predictor = predictor or LearnedOutcomePredictor()

    def evaluate_candidates(
        self,
        current_state: UIState,
        candidate_screens: List[SceneGraph],
    ) -> Tuple[SceneGraph, Dict[str, Any]]:
        """Simulates each branch and selects the counterfactual winner."""
        evaluations: List[Dict[str, Any]] = []

        for cand in candidate_screens:
            pred = self.predictor.predict_outcome(current_state, cand)
            evaluations.append({
                "graph_id": cand.graph_id,
                "title": cand.title,
                "predictions": pred,
                "utility": pred["expected_utility"],
                "candidate": cand,
            })

        evaluations.sort(key=lambda x: x["utility"], reverse=True)
        winner = evaluations[0]["candidate"]

        summary = {
            "evaluated_branches": len(candidate_screens),
            "winner_graph_id": winner.graph_id,
            "winner_utility": evaluations[0]["utility"],
            "rankings": [
                {"graph_id": e["graph_id"], "utility": e["utility"], "predictions": e["predictions"]}
                for e in evaluations
            ],
        }
        return winner, summary


# ── Variant D: Multi-Step UI Planner ──────────────────────────────────────────
class MultiStepUiPlanner:
    """Plans screen sequences over multi-step workflows: Overview -> Filter -> Detail -> Action."""

    def __init__(self, simulator: Optional[DeterministicUiSimulator] = None) -> None:
        self.simulator = simulator or DeterministicUiSimulator()

    def plan_workflow(self, initial_state: UIState, workflow_steps: Sequence[str]) -> List[TransitionOutcome]:
        """Generates sequential state transitions across predefined workflow phases."""
        current = initial_state
        trajectory: List[TransitionOutcome] = []

        for step_name in workflow_steps:
            # Plan action for current step
            action = UIAction(
                action_type="NAVIGATE_SCREEN" if step_name != workflow_steps[-1] else "CLICK_BUTTON",
                target_node_id=f"action_{step_name.lower()}",
                payload={"phase": step_name, "goal": initial_state.pending_goals[0] if initial_state.pending_goals else "complete"},
            )
            outcome = self.simulator.step(current, action)
            trajectory.append(outcome)
            current = outcome.next_state

            if outcome.is_terminal:
                break

        return trajectory

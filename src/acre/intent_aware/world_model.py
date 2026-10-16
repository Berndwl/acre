"""UI World Model & Multi-Step Interaction Simulation (Experiment 8).

Defines:
State + UI Action -> Predicted Next State + Outcome

Simulates multi-step interactive generative UI workflows:
1. Calendar / Event Workflow: PREVIEW -> CALENDAR_VIEW -> EDIT_FORM -> CONFIRMATION
2. Financial / Analytics Workflow: OVERVIEW -> FILTER_PERIOD -> DETAIL_BREAKDOWN -> ACTION
3. Task / Productivity Workflow: LIST_VIEW -> SORT_FILTER -> ITEM_ACTION -> CONFIRMATION

Evaluates:
- Transition accuracy and state invariants
- Outcome prediction (task completion probability vs correction risk)
- Counterfactual branch evaluation (comparing candidate UI paths offline)
"""

from __future__ import annotations

import copy
import enum
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

from acre.advanced_ui.scene_graph import SceneGraph, SceneNode
from acre.intent_aware.schemas import ActionMode


class WorkflowStep(str, enum.Enum):
    PREVIEW = "preview"
    CALENDAR_VIEW = "calendar_view"
    DETAIL = "detail"
    EDIT = "edit"
    CONFIRMATION = "confirmation"
    COMPLETED = "completed"
    ABORTED = "aborted"


class ActionType(str, enum.Enum):
    VIEW_DETAILS = "view_details"
    EDIT_SLOT = "edit_slot"
    CONFIRM_COMMIT = "confirm_commit"
    DISMISS = "dismiss"
    SELECT_ITEM = "select_item"
    GO_BACK = "go_back"
    CORRECT_SLOT = "correct_slot"


@dataclass
class UIWorkflowState:
    """State of an interactive multi-step UI session."""
    session_id: str
    current_step: WorkflowStep
    active_components: List[str]
    bound_data: Dict[str, Any]
    unresolved_fields: List[str] = field(default_factory=list)
    action_mode: ActionMode = ActionMode.PREVIEW
    step_history: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def clone(self) -> "UIWorkflowState":
        return copy.deepcopy(self)


@dataclass
class UIAction:
    """An action taken by the user or proposed by the agent."""
    action_type: ActionType
    target_component: Optional[str] = None
    payload: Dict[str, Any] = field(default_factory=dict)
    rationale: str = ""


@dataclass
class TransitionOutcome:
    """Predicted transition outcome from applying an action to a UI state."""
    next_state: UIWorkflowState
    is_valid_transition: bool
    predicted_success_prob: float
    predicted_correction_risk: float
    explanation: str
    recommended_next_action: Optional[ActionType] = None
    latency_ms: float = 0.0


@dataclass
class CounterfactualCandidate:
    """A candidate UI branch evaluated offline without user display."""
    branch_id: str
    description: str
    components: List[str]
    intent_coverage: float
    cognitive_load_score: float  # lower is better
    unresolved_field_penalty: float
    overall_utility: float
    is_recommended: bool = False


class UIWorldModel:
    """Simulates UI state transitions, predicts task outcomes, and evaluates counterfactual branches."""

    # Deterministic State Transition Matrix:
    # CurrentStep + ActionType -> NextStep
    TRANSITION_RULES: Dict[Tuple[WorkflowStep, ActionType], WorkflowStep] = {
        (WorkflowStep.PREVIEW, ActionType.VIEW_DETAILS): WorkflowStep.DETAIL,
        (WorkflowStep.PREVIEW, ActionType.EDIT_SLOT): WorkflowStep.EDIT,
        (WorkflowStep.PREVIEW, ActionType.CONFIRM_COMMIT): WorkflowStep.CONFIRMATION,
        (WorkflowStep.PREVIEW, ActionType.DISMISS): WorkflowStep.ABORTED,
        (WorkflowStep.DETAIL, ActionType.EDIT_SLOT): WorkflowStep.EDIT,
        (WorkflowStep.DETAIL, ActionType.CONFIRM_COMMIT): WorkflowStep.CONFIRMATION,
        (WorkflowStep.DETAIL, ActionType.GO_BACK): WorkflowStep.PREVIEW,
        (WorkflowStep.EDIT, ActionType.CONFIRM_COMMIT): WorkflowStep.CONFIRMATION,
        (WorkflowStep.EDIT, ActionType.CORRECT_SLOT): WorkflowStep.EDIT,
        (WorkflowStep.EDIT, ActionType.GO_BACK): WorkflowStep.PREVIEW,
        (WorkflowStep.CONFIRMATION, ActionType.CONFIRM_COMMIT): WorkflowStep.COMPLETED,
        (WorkflowStep.CONFIRMATION, ActionType.DISMISS): WorkflowStep.ABORTED,
        (WorkflowStep.CONFIRMATION, ActionType.GO_BACK): WorkflowStep.EDIT,
    }

    def __init__(self) -> None:
        pass

    def step(self, state: UIWorkflowState, action: UIAction) -> TransitionOutcome:
        """Executes a transition step on the UI state, predicting outcomes."""
        t0 = time.perf_counter()
        next_step = self.TRANSITION_RULES.get((state.current_step, action.action_type))
        
        is_valid = next_step is not None
        if not is_valid:
            # Fallback staying in same step with error explanation
            next_state = state.clone()
            latency = (time.perf_counter() - t0) * 1000
            return TransitionOutcome(
                next_state=next_state,
                is_valid_transition=False,
                predicted_success_prob=0.1,
                predicted_correction_risk=0.9,
                explanation=f"Illegal transition: {state.current_step.value} cannot perform {action.action_type.value}",
                latency_ms=latency,
            )

        next_state = state.clone()
        next_state.current_step = next_step
        next_state.step_history.append(f"{state.current_step.value} -> {action.action_type.value} -> {next_step.value}")

        # Apply payload mutations to bound data
        if action.payload:
            for k, v in action.payload.items():
                next_state.bound_data[k] = v
                if k in next_state.unresolved_fields:
                    next_state.unresolved_fields.remove(k)

        # Outcome Prediction
        success_prob, correction_risk, explanation, rec_action = self.predict_outcome(next_state)
        latency = (time.perf_counter() - t0) * 1000

        return TransitionOutcome(
            next_state=next_state,
            is_valid_transition=True,
            predicted_success_prob=round(success_prob, 3),
            predicted_correction_risk=round(correction_risk, 3),
            explanation=explanation,
            recommended_next_action=rec_action,
            latency_ms=round(latency, 3),
        )

    def predict_outcome(
        self, state: UIWorkflowState
    ) -> Tuple[float, float, str, Optional[ActionType]]:
        """Predicts task completion probability and correction risk based on state properties."""
        num_unresolved = len(state.unresolved_fields)
        has_required_slots = True
        
        # Check critical slots by step
        if state.current_step == WorkflowStep.COMPLETED:
            return 1.0, 0.0, "Workflow successfully finalized without pending mutations.", None

        if state.current_step == WorkflowStep.CONFIRMATION:
            if num_unresolved > 0:
                return (
                    0.45,
                    0.55,
                    f"Confirmation reached with {num_unresolved} unresolved field(s): {state.unresolved_fields}. Risk of user correction.",
                    ActionType.EDIT_SLOT,
                )
            return 0.95, 0.05, "All required fields confirmed and validated. Ready to commit.", ActionType.CONFIRM_COMMIT

        if state.current_step == WorkflowStep.EDIT:
            return 0.70, 0.30, "User is actively refining slot values.", ActionType.CONFIRM_COMMIT

        if state.current_step == WorkflowStep.PREVIEW:
            if num_unresolved > 0:
                return (
                    0.75,
                    0.25,
                    f"Preview rendered with {num_unresolved} optional/unresolved fields. Safe for user review.",
                    ActionType.VIEW_DETAILS,
                )
            return 0.90, 0.10, "Clean preview with complete extraction.", ActionType.CONFIRM_COMMIT

        return 0.80, 0.20, f"State {state.current_step.value} is operational.", ActionType.CONFIRM_COMMIT

    def evaluate_counterfactuals(
        self,
        query: str,
        candidates: Sequence[Dict[str, Any]],
        unresolved_fields: Optional[List[str]] = None,
    ) -> List[CounterfactualCandidate]:
        """Evaluates multiple candidate UI compositions without rendering them to the user.
        
        Scores candidates on:
        - Intent coverage (how many extracted needs are addressed)
        - Cognitive load (number of components and complexity)
        - Safety margin (unresolved fields penalty)
        """
        unresolved = unresolved_fields or []
        evaluated: List[CounterfactualCandidate] = []

        for cand in candidates:
            branch_id = cand.get("branch_id", "branch_default")
            desc = cand.get("description", "")
            comps = cand.get("components", [])
            coverage = cand.get("intent_coverage", 1.0)

            # Cognitive load penalty: 1-2 components optimal (load 0.1), >3 increases load
            n_comps = len(comps)
            if n_comps == 1:
                cog_load = 0.1
            elif n_comps <= 3:
                cog_load = 0.25
            else:
                cog_load = 0.15 * n_comps

            # Unresolved penalty
            unres_penalty = 0.15 * len(unresolved) if cand.get("has_unresolved_bindings", False) else 0.0

            # Action safety: penalize premature commit mode without preview
            safety_penalty = 0.3 if cand.get("action_mode") == ActionMode.COMMIT.value else 0.0

            utility = max(0.0, (coverage * 0.5) + (1.0 - cog_load) * 0.3 - unres_penalty - safety_penalty)

            evaluated.append(
                CounterfactualCandidate(
                    branch_id=branch_id,
                    description=desc,
                    components=comps,
                    intent_coverage=round(coverage, 3),
                    cognitive_load_score=round(cog_load, 3),
                    unresolved_field_penalty=round(unres_penalty, 3),
                    overall_utility=round(utility, 3),
                )
            )

        # Sort descending by utility and mark top candidate as recommended
        evaluated.sort(key=lambda x: x.overall_utility, reverse=True)
        if evaluated:
            evaluated[0].is_recommended = True

        return evaluated

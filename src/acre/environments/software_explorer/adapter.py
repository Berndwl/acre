"""
Software Explorer Adapter: Connects simulated state machines to ACRE Core.
Supports state exploration, differential exploration (Version A vs B),
and regression hunting.
"""

from __future__ import annotations
import random
from typing import Dict, List, Any, Optional, Tuple

from src.acre.environments.base import AcreEnvironment
from src.acre.environments.software_explorer.apps import (
    SimulatedAuthApp,
    SimulatedShoppingCartApp,
    SimulatedFeatureFlagsApp,
)
from src.acre.core.types import Observation, Action, ProvenanceRecord
from src.acre.core.statuses import ProvenanceType


class SoftwareExplorerAdapter(AcreEnvironment):
    """
    Adapter exposing Software state machines and APIs to ACRE.
    """

    PRESETS = [
        "Authentication",
        "Shopping Cart",
        "Feature Flags",
        "Quote API",
        "Regression Hunt",
    ]

    def __init__(self, preset_name: str = "Authentication", seed: int = 42, differential_mode: bool = False):
        super().__init__(name=f"SoftwareExplorer_{preset_name}", domain="Software_State_Machine")
        self.preset_name = preset_name
        self.seed = seed
        self.differential_mode = differential_mode or (preset_name == "Regression Hunt")

        # Active target apps
        if preset_name in ("Authentication", "Regression Hunt"):
            self._app_v_a = SimulatedAuthApp(with_regression=False)
            self._app_v_b = SimulatedAuthApp(with_regression=True) # Regressed: 2 invalid logins locks
            self._active_app = self._app_v_b if self.differential_mode else self._app_v_a
            self.states_pool = SimulatedAuthApp.STATES
            self.actions_pool = SimulatedAuthApp.ACTIONS
        elif preset_name == "Shopping Cart":
            self._app_v_a = SimulatedShoppingCartApp(with_regression=False)
            self._app_v_b = SimulatedShoppingCartApp(with_regression=True)
            self._active_app = self._app_v_a
            self.states_pool = SimulatedShoppingCartApp.STATES
            self.actions_pool = SimulatedShoppingCartApp.ACTIONS
        else: # Feature Flags
            self._app_flags = SimulatedFeatureFlagsApp()
            self._active_app = self._app_flags
            self.states_pool = ["NORMAL_OPERATIONS", "STANDARD_CHECKOUT", "NEW_CHECKOUT_ACTIVE", "EXPERIMENTAL_PRICING", "RUNTIME_EXCEPTION_500"]
            self.actions_pool = ["toggle_flag_a", "toggle_flag_b", "toggle_flag_c", "toggle_flag_d", "send_request"]

        # Tracked discovery progress
        self.discovered_states: set = set()
        self.discovered_transitions: List[Dict[str, str]] = []
        self.detected_regressions: List[Dict[str, Any]] = []

    def reset(self, seed: Optional[int] = None) -> Dict[str, Any]:
        if seed is not None:
            self.seed = seed
        self._active_app.reset()
        if hasattr(self, "_app_v_a"):
            self._app_v_a.reset()
        if hasattr(self, "_app_v_b"):
            self._app_v_b.reset()
        self.discovered_states.clear()
        self.discovered_transitions.clear()
        self.detected_regressions.clear()
        return self.public_state()

    def initial_observations(self) -> List[Observation]:
        curr_state = getattr(self._active_app, "current_state", "INITIAL")
        self.discovered_states.add(curr_state)
        return [
            Observation(
                id="obs_initial_state",
                variable=curr_state,
                value=1,
                source="application_state_monitor",
                cost=1,
                provenance=ProvenanceRecord(
                    origin_type=ProvenanceType.DIRECT_OBSERVATION,
                    source_entity="software_runtime",
                ),
            )
        ]

    def available_actions(self) -> List[Action]:
        actions: List[Action] = []
        for act_name in self.actions_pool:
            cost = 1
            if "timeout" in act_name or "request" in act_name:
                cost = 2
            actions.append(Action(
                id=f"act_{act_name}",
                action_type="execute_transition",
                target=act_name,
                cost=cost,
                rationale=f"Execute software action '{act_name}' to discover reachable state",
            ))
        return actions

    def execute(self, action: Action) -> Tuple[List[Observation], Dict[str, Any]]:
        act_name = action.target
        prev_state = getattr(self._active_app, "current_state", "UNKNOWN")

        # In differential regression hunt mode, execute on both vA and vB!
        is_regression_found = False
        if self.differential_mode and hasattr(self, "_app_v_a") and hasattr(self, "_app_v_b"):
            trans_a = self._app_v_a.execute_action(act_name)
            trans_b = self._app_v_b.execute_action(act_name)
            new_state = trans_b.to_state
            out_msg = trans_b.output_message

            if trans_a.to_state != trans_b.to_state or trans_a.output_message != trans_b.output_message:
                is_regression_found = True
                reg_record = {
                    "action": act_name,
                    "state_vA": trans_a.to_state,
                    "state_vB": trans_b.to_state,
                    "msg_vA": trans_a.output_message,
                    "msg_vB": trans_b.output_message,
                }
                self.detected_regressions.append(reg_record)
        elif hasattr(self._active_app, "execute_action"):
            trans = self._active_app.execute_action(act_name)
            new_state = trans.to_state
            out_msg = trans.output_message
        else: # Flags
            if act_name.startswith("toggle_"):
                flag_name = act_name.replace("toggle_", "")
                self._active_app.toggle_flag(flag_name)
                new_state = self._active_app.current_state
                out_msg = f"Toggled {flag_name} to {self._active_app.flags.get(flag_name)}"
            else: # send_request
                res = self._active_app.test_system_request()
                new_state = res["system_state"]
                out_msg = res["message"]

        self.discovered_states.add(new_state)
        trans_record = {"from": prev_state, "action": act_name, "to": new_state}
        if trans_record not in self.discovered_transitions:
            self.discovered_transitions.append(trans_record)

        # Generate observations
        obs = [
            Observation(
                id=f"obs_trans_{act_name}_{new_state}",
                variable=new_state,
                value=1,
                source=f"action_{act_name}",
                cost=action.cost,
                provenance=ProvenanceRecord(
                    origin_type=ProvenanceType.INTERVENTION_OUTCOME,
                    source_entity=act_name,
                    notes=out_msg,
                ),
            )
        ]

        meta = {
            "from_state": prev_state,
            "action_executed": act_name,
            "to_state": new_state,
            "message": out_msg,
            "is_regression": is_regression_found,
            "total_regressions_found": len(self.detected_regressions),
        }
        return obs, meta

    def public_state(self) -> Dict[str, Any]:
        curr = getattr(self._active_app, "current_state", "UNKNOWN")
        return {
            "current_state": curr,
            "variables": list(self.states_pool),
            "discovered_states": list(self.discovered_states),
            "discovered_transitions": list(self.discovered_transitions),
            "unexplored_states": list(set(self.states_pool) - self.discovered_states),
            "detected_regressions_count": len(self.detected_regressions),
            "detected_regressions": list(self.detected_regressions),
        }

    def evaluation_state(self) -> Dict[str, Any]:
        """Evaluation only: returns ground truth state machine topology."""
        return {
            "preset_name": self.preset_name,
            "total_ground_truth_states": len(self.states_pool),
            "states": self.states_pool,
            "differential_mode": self.differential_mode,
            "true_regressions_count": 1 if self.differential_mode else 0,
        }

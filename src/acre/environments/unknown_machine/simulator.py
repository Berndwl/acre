"""
Unknown Machine Simulator: Procedural Hidden Machine Simulator.
Contains black-box input-to-output mechanics with internal states, delays, toggles,
and non-linear combinations.
STRICT ENCAPSULATION: Hidden rules are strictly private.
"""

from __future__ import annotations
import random
from typing import Dict, List, Any, Optional, Tuple, Callable
from dataclasses import dataclass, field


@dataclass
class HiddenMechanicRule:
    """Internal definition of a hidden machine mechanic."""
    mechanic_type: str                      # DIRECT, AND, OR, XOR, NOT, THRESHOLD, INHIBITION, CONDITIONAL, DELAY, STATEFUL_TOGGLE, MEDIATED, REDUNDANT_PATH
    inputs: List[str]                       # Variable names involved
    target_output: str                      # Affected output or internal state
    description: str                        # Human readable formula (for reveal mode only)
    threshold: int = 2                      # For THRESHOLD type
    inhibitor_var: Optional[str] = None     # For INHIBITION type
    condition_state: Optional[str] = None   # For CONDITIONAL type


class HiddenMachineSimulator:
    """
    Physical simulation of an unknown electronic / mechanical black box.
    Inputs: X1..X5
    Outputs: Y1..Y3
    Internal Registers: S1..S2 (Hidden states), Z1 (Mediator)
    """

    PRESETS = [
        "Simple Logic",
        "Hidden Inhibitor",
        "Multi-Hop Machine",
        "Stateful Toggle",
        "Conditional Trap",
        "Adversarial Mystery",
    ]

    def __init__(self, preset_name: str = "Hidden Inhibitor", seed: int = 42):
        self.preset_name = preset_name
        self.seed = seed
        self.input_vars = ["X1", "X2", "X3", "X4", "X5"]
        self.output_vars = ["Y1", "Y2", "Y3"]
        self.hidden_states = ["S1", "S2"]
        self.mediator_vars = ["Z1"]

        # Private simulator state
        self._inputs: Dict[str, int] = {k: 0 for k in self.input_vars}
        self._outputs: Dict[str, int] = {k: 0 for k in self.output_vars}
        self._internal_state: Dict[str, int] = {k: 0 for k in self.hidden_states}
        self._mediators: Dict[str, int] = {k: 0 for k in self.mediator_vars}
        self._delay_buffers: Dict[str, int] = {k: 0 for k in self.output_vars}

        # Private ground truth rules
        self._hidden_rules: List[HiddenMechanicRule] = []
        self._build_preset(preset_name, seed)

    def _build_preset(self, preset_name: str, seed: int):
        """Constructs the hidden mechanics for the selected preset."""
        rng = random.Random(seed)
        self._hidden_rules.clear()

        if preset_name == "Simple Logic":
            # X1 -> Y1; X2 AND X3 -> Y2; X4 OR X5 -> Y3
            self._hidden_rules = [
                HiddenMechanicRule("DIRECT", ["X1"], "Y1", "X1 -> Y1"),
                HiddenMechanicRule("AND", ["X2", "X3"], "Y2", "X2 AND X3 -> Y2"),
                HiddenMechanicRule("OR", ["X4", "X5"], "Y3", "X4 OR X5 -> Y3"),
            ]
        elif preset_name == "Hidden Inhibitor":
            # X1 -> Y1, but X3 inhibits Y1!
            # X2 -> Y2; X4 XOR X5 -> Y3
            self._hidden_rules = [
                HiddenMechanicRule("INHIBITION", ["X1"], "Y1", "X1 -> Y1 unless X3 inhibits", inhibitor_var="X3"),
                HiddenMechanicRule("DIRECT", ["X2"], "Y2", "X2 -> Y2"),
                HiddenMechanicRule("XOR", ["X4", "X5"], "Y3", "X4 XOR X5 -> Y3"),
            ]
        elif preset_name == "Multi-Hop Machine":
            # X2 -> Z1 -> Y3 (mediated)
            # X1 AND X4 -> Y1; NOT X3 -> Y2
            self._hidden_rules = [
                HiddenMechanicRule("MEDIATED", ["X2"], "Y3", "X2 -> Z1 -> Y3"),
                HiddenMechanicRule("AND", ["X1", "X4"], "Y1", "X1 AND X4 -> Y1"),
                HiddenMechanicRule("NOT", ["X3"], "Y2", "NOT X3 -> Y2"),
            ]
        elif preset_name == "Stateful Toggle":
            # X4 pulses toggle internal state S1; Y2 activates only if S1 = 1 AND X1 = 1
            # X2 -> Y1; X3 OR X5 -> Y3
            self._hidden_rules = [
                HiddenMechanicRule("STATEFUL_TOGGLE", ["X4"], "S1", "X4 toggles internal register S1"),
                HiddenMechanicRule("CONDITIONAL", ["X1"], "Y2", "X1 -> Y2 ONLY when S1 = 1", condition_state="S1"),
                HiddenMechanicRule("DIRECT", ["X2"], "Y1", "X2 -> Y1"),
                HiddenMechanicRule("OR", ["X3", "X5"], "Y3", "X3 OR X5 -> Y3"),
            ]
        elif preset_name == "Conditional Trap":
            # X1 appears to drive Y1, but ONLY if X2 is secretly set!
            # THRESHOLD(X3, X4, X5 >= 2) -> Y2
            # X2 XOR X5 -> Y3
            self._hidden_rules = [
                HiddenMechanicRule("CONDITIONAL", ["X1"], "Y1", "X1 -> Y1 ONLY if X2 == 1", condition_state="X2"),
                HiddenMechanicRule("THRESHOLD", ["X3", "X4", "X5"], "Y2", "count(X3,X4,X5) >= 2 -> Y2", threshold=2),
                HiddenMechanicRule("XOR", ["X2", "X5"], "Y3", "X2 XOR X5 -> Y3"),
            ]
        else: # "Adversarial Mystery"
            # Complex combination: X1 XOR X2 -> Y1; X3 inhibits Y2; X5 toggles S1; Y3 delayed
            self._hidden_rules = [
                HiddenMechanicRule("XOR", ["X1", "X2"], "Y1", "X1 XOR X2 -> Y1"),
                HiddenMechanicRule("INHIBITION", ["X4"], "Y2", "X4 -> Y2 unless X3 inhibits", inhibitor_var="X3"),
                HiddenMechanicRule("STATEFUL_TOGGLE", ["X5"], "S1", "X5 toggles internal state S1"),
                HiddenMechanicRule("CONDITIONAL", ["X3"], "Y3", "X3 -> Y3 if S1 == 1", condition_state="S1"),
            ]

        self._evaluate_physics()

    def reset(self, seed: Optional[int] = None):
        """Resets inputs, internal registers, and delay buffers."""
        if seed is not None:
            self.seed = seed
            self._build_preset(self.preset_name, seed)

        self._inputs = {k: 0 for k in self.input_vars}
        self._internal_state = {k: 0 for k in self.hidden_states}
        self._mediators = {k: 0 for k in self.mediator_vars}
        self._delay_buffers = {k: 0 for k in self.output_vars}
        self._evaluate_physics()

    def set_input(self, var: str, value: int):
        """Sets input variable to 0 or 1."""
        if var in self._inputs:
            old_val = self._inputs[var]
            self._inputs[var] = 1 if value else 0
            # If stateful toggle input changed from 0 to 1, flip target state
            for r in self._hidden_rules:
                if r.mechanic_type == "STATEFUL_TOGGLE" and var in r.inputs and old_val == 0 and self._inputs[var] == 1:
                    self._internal_state[r.target_output] = 1 - self._internal_state.get(r.target_output, 0)

            self._evaluate_physics()

    def toggle_input(self, var: str):
        """Toggles an input variable."""
        if var in self._inputs:
            self.set_input(var, 1 - self._inputs[var])

    def multi_set(self, assignments: Dict[str, int]):
        """Sets multiple inputs simultaneously."""
        for var, val in assignments.items():
            if var in self._inputs:
                self.set_input(var, val)

    def _evaluate_physics(self):
        """Evaluates internal circuit mechanics and determines output values."""
        # Reset intermediate and outputs
        new_outputs = {k: 0 for k in self.output_vars}
        self._mediators = {k: 0 for k in self.mediator_vars}

        for rule in self._hidden_rules:
            mtype = rule.mechanic_type
            in_vals = [self._inputs.get(v, 0) for v in rule.inputs]

            if mtype == "DIRECT":
                if in_vals and in_vals[0] == 1:
                    new_outputs[rule.target_output] = 1
            elif mtype == "AND":
                if all(v == 1 for v in in_vals):
                    new_outputs[rule.target_output] = 1
            elif mtype == "OR":
                if any(v == 1 for v in in_vals):
                    new_outputs[rule.target_output] = 1
            elif mtype == "XOR":
                if sum(in_vals) % 2 == 1:
                    new_outputs[rule.target_output] = 1
            elif mtype == "NOT":
                if in_vals and in_vals[0] == 0:
                    new_outputs[rule.target_output] = 1
            elif mtype == "THRESHOLD":
                if sum(in_vals) >= rule.threshold:
                    new_outputs[rule.target_output] = 1
            elif mtype == "INHIBITION":
                activator = in_vals[0] if in_vals else 0
                inhibitor = self._inputs.get(rule.inhibitor_var, 0)
                if activator == 1 and inhibitor == 0:
                    new_outputs[rule.target_output] = 1
            elif mtype == "CONDITIONAL":
                activator = in_vals[0] if in_vals else 0
                cond_val = self._internal_state.get(rule.condition_state, self._inputs.get(rule.condition_state, 0))
                if activator == 1 and cond_val == 1:
                    new_outputs[rule.target_output] = 1
            elif mtype == "MEDIATED":
                activator = in_vals[0] if in_vals else 0
                if activator == 1:
                    self._mediators["Z1"] = 1
                    new_outputs[rule.target_output] = 1
            elif mtype == "REDUNDANT_PATH":
                if any(v == 1 for v in in_vals):
                    new_outputs[rule.target_output] = 1

        self._outputs = new_outputs

    # --- Agent Public Interface ---
    def get_public_state(self) -> Dict[str, Any]:
        """Returns the public state visible to the agent."""
        return {
            "inputs": dict(self._inputs),
            "outputs": dict(self._outputs),
            "variables": self.input_vars + self.output_vars,
            "input_variables": list(self.input_vars),
            "output_variables": list(self.output_vars),
        }

    # --- Oracle / Evaluation Only Interface ---
    def get_evaluation_ground_truth(self) -> Dict[str, Any]:
        """
        Returns complete ground truth for scoring and reveal mode.
        Strictly forbidden to call during normal agent discovery.
        """
        return {
            "preset_name": self.preset_name,
            "seed": self.seed,
            "hidden_rules": [
                {
                    "mechanic_type": r.mechanic_type,
                    "inputs": r.inputs,
                    "target_output": r.target_output,
                    "description": r.description,
                    "inhibitor_var": r.inhibitor_var,
                    "condition_state": r.condition_state,
                }
                for r in self._hidden_rules
            ],
            "internal_state": dict(self._internal_state),
            "mediators": dict(self._mediators),
        }

"""
Unknown Machine Adapter: Connects HiddenMachineSimulator to ACRE Core.
Implements AcreEnvironment, handles experimental action generation, and scores
predictions on unseen input configurations.
"""

from __future__ import annotations
import itertools
import random
from typing import Dict, List, Any, Optional, Tuple

from src.acre.environments.base import AcreEnvironment
from src.acre.environments.unknown_machine.simulator import HiddenMachineSimulator
from src.acre.core.types import Observation, Action, ProvenanceRecord
from src.acre.core.statuses import ProvenanceType


class UnknownMachineAdapter(AcreEnvironment):
    """
    Adapter exposing Unknown Machine to ACRE without leaking internal mechanics.
    """

    def __init__(self, preset_name: str = "Hidden Inhibitor", seed: int = 42):
        super().__init__(name=f"UnknownMachine_{preset_name}", domain="Unknown_Circuit_Mechanics")
        self.preset_name = preset_name
        self.seed = seed
        self._simulator = HiddenMachineSimulator(preset_name=preset_name, seed=seed)

    def reset(self, seed: Optional[int] = None) -> Dict[str, Any]:
        """Resets the machine simulator."""
        if seed is not None:
            self.seed = seed
        self._simulator.reset(self.seed)
        return self.public_state()

    def initial_observations(self) -> List[Observation]:
        """Observes initial static outputs for default zeroed inputs."""
        pub = self._simulator.get_public_state()
        obs_list = []
        for out_var, val in pub["outputs"].items():
            obs_list.append(Observation(
                id=f"obs_init_{out_var}",
                variable=out_var,
                value=val,
                source="output_sensor",
                cost=1,
                provenance=ProvenanceRecord(
                    origin_type=ProvenanceType.DIRECT_OBSERVATION,
                    source_entity="machine_output_bus",
                ),
            ))
        return obs_list

    def available_actions(self) -> List[Action]:
        """Generates permissible experimental actions with costs."""
        actions: List[Action] = []
        pub = self._simulator.get_public_state()
        inputs = pub["input_variables"]
        outputs = pub["output_variables"]

        # Action: Set input X_i = 1 (cost 1)
        for x in inputs:
            current_val = pub["inputs"].get(x, 0)
            target_val = 1 - current_val
            actions.append(Action(
                id=f"act_set_{x}_{target_val}",
                action_type="set_input",
                target=x,
                parameters={"value": target_val},
                cost=1,
                rationale=f"Set input {x} = {target_val} to observe circuit response",
            ))

        # Action: Toggle input X_i (cost 1)
        for x in inputs:
            actions.append(Action(
                id=f"act_toggle_{x}",
                action_type="toggle",
                target=x,
                cost=1,
                rationale=f"Toggle state of input pin {x}",
            ))

        # Action: Multi-variable paired test (cost 3)
        # e.g. set X1=1 AND X2=1
        for i in range(len(inputs) - 1):
            x1, x2 = inputs[i], inputs[i + 1]
            actions.append(Action(
                id=f"act_multi_{x1}_{x2}",
                action_type="multi_set",
                target=f"{x1}+{x2}",
                parameters={"assignments": {x1: 1, x2: 1}},
                cost=3,
                rationale=f"Simultaneously set {x1}=1 and {x2}=1 to test logic gates (AND/OR)",
            ))

        # Action: Observe specific output pin (cost 1)
        for y in outputs:
            actions.append(Action(
                id=f"act_obs_{y}",
                action_type="observe",
                target=y,
                cost=1,
                rationale=f"Query voltage on output sensor {y}",
            ))

        # Action: Reset machine to initial state (cost 2)
        actions.append(Action(
            id="act_reset_machine",
            action_type="reset",
            target="machine",
            cost=2,
            rationale="Reset all machine inputs and internal registers to ground state",
        ))

        return actions

    def execute(self, action: Action) -> Tuple[List[Observation], Dict[str, Any]]:
        """Executes the action on the simulator and returns observed readings."""
        if action.action_type == "set_input":
            var = action.target
            val = action.parameters.get("value", 1)
            self._simulator.set_input(var, val)
        elif action.action_type == "toggle":
            self._simulator.toggle_input(action.target)
        elif action.action_type == "multi_set":
            assignments = action.parameters.get("assignments", {})
            self._simulator.multi_set(assignments)
        elif action.action_type == "reset":
            self._simulator.reset()

        # Collect observations of all output pins after action
        pub = self._simulator.get_public_state()
        new_obs: List[Observation] = []

        for out_var, val in pub["outputs"].items():
            new_obs.append(Observation(
                id=f"obs_{action.id}_{out_var}",
                variable=out_var,
                value=val,
                source=f"response_to_{action.id}",
                cost=action.cost,
                provenance=ProvenanceRecord(
                    origin_type=ProvenanceType.INTERVENTION_OUTCOME,
                    source_entity=action.target,
                ),
            ))

        meta = {
            "action_id": action.id,
            "cost": action.cost,
            "inputs_state": dict(pub["inputs"]),
            "outputs_state": dict(pub["outputs"]),
        }
        return new_obs, meta

    def public_state(self) -> Dict[str, Any]:
        """Returns public state visible to the agent."""
        return self._simulator.get_public_state()

    def evaluation_state(self) -> Dict[str, Any]:
        """Evaluation only: returns hidden ground truth."""
        return self._simulator.get_evaluation_ground_truth()

    # --- Reveal Mode & Unseen Prediction Scoring ---
    def evaluate_unseen_predictions(
        self,
        discovered_rules: List[Dict[str, Any]],
        test_samples_count: int = 8,
    ) -> Dict[str, Any]:
        """
        Tests the agent's discovered rules against unseen input configurations.
        Uses a cloned simulator so active world state is not modified.
        """
        eval_gt = self._simulator.get_evaluation_ground_truth()
        inputs = self._simulator.input_vars
        outputs = self._simulator.output_vars

        # Generate deterministic unseen test vectors
        rng = random.Random(self.seed + 999)
        test_vectors = []
        for _ in range(test_samples_count):
            vec = {x: rng.choice([0, 1]) for x in inputs}
            test_vectors.append(vec)

        correct_predictions = 0
        total_predictions = len(test_vectors) * len(outputs)
        abstentions = 0

        # Clone simulator for evaluating ground truth outputs
        test_sim = HiddenMachineSimulator(preset_name=self.preset_name, seed=self.seed)

        for vec in test_vectors:
            test_sim.reset()
            test_sim.multi_set(vec)
            gt_outputs = test_sim.get_public_state()["outputs"]

            # Predict outputs using agent's discovered rules
            for y in outputs:
                gt_val = gt_outputs[y]
                # Check if agent discovered a rule targeting y
                matching_rules = [r for r in discovered_rules if r.get("consequent") == y]

                if not matching_rules:
                    # Agent abstains from predicting
                    abstentions += 1
                    predicted_val = 0 # Default conservative guess
                else:
                    # If any rule's antecedents match the test vector, predict 1
                    pred_active = False
                    for r in matching_rules:
                        ants = r.get("antecedents", [])
                        if ants and all(vec.get(var, 0) == 1 for var, pol in ants):
                            pred_active = True
                            break
                    predicted_val = 1 if pred_active else 0

                if predicted_val == gt_val:
                    correct_predictions += 1

        accuracy = correct_predictions / max(1, total_predictions)

        # Ground truth comparison
        true_rules = eval_gt["hidden_rules"]
        recovered_count = 0
        for tr in true_rules:
            tgt = tr["target_output"]
            for dr in discovered_rules:
                if dr.get("consequent") == tgt:
                    recovered_count += 1
                    break

        mechanic_recovery = recovered_count / max(1, len(true_rules))

        return {
            "prediction_accuracy": round(accuracy, 3),
            "correct_predictions": correct_predictions,
            "total_predictions": total_predictions,
            "abstentions": abstentions,
            "mechanic_recovery_rate": round(mechanic_recovery, 3),
            "recovered_mechanics": recovered_count,
            "total_true_mechanics": len(true_rules),
        }

    def compare_discovered_vs_true(self, discovered_rules: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Categorizes discovered hypotheses vs ground-truth mechanics for reveal mode:
        Correct, False, Missed, and Unresolved.
        """
        eval_gt = self._simulator.get_evaluation_ground_truth()
        true_rules = eval_gt["hidden_rules"]

        correct = []
        false_promotions = []
        missed = []

        discovered_targets = {r.get("consequent") for r in discovered_rules}

        for tr in true_rules:
            tgt = tr["target_output"]
            # Find matching discovered rule
            matches = [r for r in discovered_rules if r.get("consequent") == tgt]
            if matches:
                correct.append({
                    "mechanic": tr["description"],
                    "discovered_rule": matches[0].get("name", str(matches[0])),
                })
            else:
                missed.append({
                    "mechanic": tr["description"],
                    "target": tgt,
                })

        for dr in discovered_rules:
            consequent = dr.get("consequent")
            if not any(tr["target_output"] == consequent for tr in true_rules):
                false_promotions.append(dr)

        return {
            "preset_name": self.preset_name,
            "true_mechanics_count": len(true_rules),
            "discovered_rules_count": len(discovered_rules),
            "correct_mechanics": correct,
            "missed_mechanics": missed,
            "false_promotions": false_promotions,
            "true_rules_detailed": true_rules,
        }

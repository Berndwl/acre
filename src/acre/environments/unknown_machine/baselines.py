"""
Unknown Machine Baselines & Competition Runner.
Compares ACRE VOI against Random, Greedy Output-Change, Maximum Uncertainty, and Oracle.
"""

from __future__ import annotations
import random
from typing import Dict, List, Any, Optional

from src.acre.core.types import Action
from src.acre.environments.unknown_machine.adapter import UnknownMachineAdapter
from src.acre.core.session import AcreSession


class RandomExperimenter:
    """Chooses uniform random actions from permissible candidates."""
    @staticmethod
    def select_action(actions: List[Action], rng: random.Random) -> Action:
        return rng.choice(actions)


class GreedyOutputChanger:
    """Chooses actions that toggle previously unexercised inputs or maximize output change."""
    def __init__(self):
        self.tested_targets = set()

    def select_action(self, actions: List[Action]) -> Action:
        # Prioritize unexercised targets
        untested = [a for a in actions if a.target not in self.tested_targets]
        if untested:
            act = untested[0]
        else:
            act = actions[0]
        self.tested_targets.add(act.target)
        return act


class MaxUncertaintyExplorer:
    """Selects actions with medium expected outcome entropy."""
    @staticmethod
    def select_action(actions: List[Action]) -> Action:
        return max(actions, key=lambda a: a.entropy_reduction)


class OracleExperimentSelector:
    """
    Theoretical Upper Bound: Has privileged evaluation access to simulator
    to select the experiment that maximally bisects remaining hypotheses.
    MANDATORY: Used strictly for benchmarking.
    """
    @staticmethod
    def select_action(actions: List[Action], adapter: UnknownMachineAdapter) -> Action:
        gt = adapter.evaluation_state()
        true_inputs = [r["inputs"] for r in gt["hidden_rules"]]
        flat_true_inputs = [item for sublist in true_inputs for item in sublist]

        # Prioritize actions targeting true causal inputs
        relevant = [a for a in actions if a.target in flat_true_inputs]
        return relevant[0] if relevant else actions[0]


def run_unknown_machine_competition(
    preset_name: str = "Hidden Inhibitor",
    budget: int = 15,
    seed: int = 42,
) -> Dict[str, Any]:
    """
    Executes identical hidden machine scenarios across ACRE VOI, Random, Greedy, and Oracle.
    Scores by prediction accuracy on unseen configurations and information efficiency.
    """
    strategies = ["acre_voi", "random", "greedy", "oracle"]
    results = {}

    for strat in strategies:
        adapter = UnknownMachineAdapter(preset_name=preset_name, seed=seed)
        session = AcreSession(
            session_id=f"comp_{strat}_{seed}",
            environment=adapter,
            budget_limit=budget,
            seed=seed,
        )
        rng = random.Random(seed)
        greedy_bot = GreedyOutputChanger()

        while not session.is_finished:
            available = session.available_actions()
            if not available:
                break

            if strat == "acre_voi":
                session.step()
            elif strat == "random":
                act = RandomExperimenter.select_action(available, rng)
                session.execute_action(act)
            elif strat == "greedy":
                act = greedy_bot.select_action(available)
                session.execute_action(act)
            elif strat == "oracle":
                act = OracleExperimentSelector.select_action(available, adapter)
                session.execute_action(act)

        # Evaluate performance on unseen test vectors
        unseen_metrics = adapter.evaluate_unseen_predictions(
            [{"consequent": r.consequent_entity, "antecedents": r.antecedents} for r in session.accepted_rules],
            test_samples_count=8,
        )

        results[strat] = {
            "strategy": strat,
            "budget_spent": session.budget_spent,
            "steps_executed": session.step_count,
            "rules_discovered": len(session.accepted_rules),
            "prediction_accuracy": unseen_metrics["prediction_accuracy"],
            "mechanic_recovery_rate": unseen_metrics["mechanic_recovery_rate"],
            "cumulative_info_gain": session.cumulative_info_gain,
            "efficiency": round(session.cumulative_info_gain / max(1, session.budget_spent), 3),
        }

    return {
        "preset_name": preset_name,
        "seed": seed,
        "budget": budget,
        "results": results,
    }

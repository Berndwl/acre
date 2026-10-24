"""Inspectable user response oracles for clarification simulations."""

from __future__ import annotations

import random
from typing import Dict, Optional

from .contracts import ClarificationTask, QuestionAction


class UserOracle:
    """Base inspectable oracle that answers questions about a task's true configuration."""

    def __init__(self, task: ClarificationTask, name: str = "CooperativeOracle"):
        self.task = task
        self.name = name

    def answer(self, question: QuestionAction) -> Optional[str]:
        """Returns the user response for a asked question.
        
        Returns None or '__N_A__' if the field is not applicable to the true configuration.
        """
        field_id = question.field_id
        true_val = self.task.true_configuration.field_values.get(field_id)
        return true_val


class NoisyUserOracle(UserOracle):
    """User oracle that occasionally answers 'UNKNOWN' (skip) or makes a mistake."""

    def __init__(
        self,
        task: ClarificationTask,
        unknown_prob: float = 0.10,
        noise_prob: float = 0.05,
        seed: int = 42,
    ):
        super().__init__(task, name="NoisyOracle")
        self.unknown_prob = unknown_prob
        self.noise_prob = noise_prob
        self.rng = random.Random(seed)

    def answer(self, question: QuestionAction) -> Optional[str]:
        roll = self.rng.random()
        if roll < self.unknown_prob:
            return "UNKNOWN"

        true_val = self.task.true_configuration.field_values.get(question.field_id)
        if true_val is None:
            return "__N_A__"

        if roll < self.unknown_prob + self.noise_prob:
            # Pick a wrong alternative from options
            alts = [opt for opt in question.valid_options if opt != true_val]
            if alts:
                return self.rng.choice(alts)

        return true_val


class AdversarialInconsistentUserOracle(UserOracle):
    """User oracle that intentionally provides contradictory answers to test robustness."""

    def __init__(self, task: ClarificationTask, contradiction_turn: int = 2):
        super().__init__(task, name="AdversarialContradictoryOracle")
        self.contradiction_turn = contradiction_turn
        self.current_turn = 0

    def answer(self, question: QuestionAction) -> Optional[str]:
        self.current_turn += 1
        true_val = self.task.true_configuration.field_values.get(question.field_id)
        if self.current_turn >= self.contradiction_turn:
            # Force an impossible / contradictory value
            return "__IMPOSSIBLE_CONTRADICTORY_VALUE__"
        return true_val

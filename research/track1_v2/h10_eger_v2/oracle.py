"""Inspectable user response oracles for H10 v2 clarification simulations.

The oracle ONLY receives the question action, returns ONLY the answer to the asked field,
and NEVER exposes the hidden gold configuration to the selector.
"""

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
        field_id = question.field_id
        true_val = self.task.true_configuration.field_values.get(field_id)
        return true_val


class NoisyUserOracle(UserOracle):
    """User oracle that occasionally answers 'UNKNOWN' (skip) or makes an error."""

    def __init__(
        self,
        task: ClarificationTask,
        unknown_prob: float = 0.15,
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
            return "__IMPOSSIBLE_CONTRADICTORY_VALUE__"
        return true_val


class RefusalUserOracle(UserOracle):
    """User oracle that refuses / skips every question."""

    def __init__(self, task: ClarificationTask):
        super().__init__(task, name="RefusalOracle")

    def answer(self, question: QuestionAction) -> Optional[str]:
        return "UNKNOWN"

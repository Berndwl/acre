"""Support selection strategies for active distillation: Random vs Uncertainty-based."""
from __future__ import annotations

import math
import random
from typing import List, Sequence, Tuple
from .gates import EscalationItem
from .models import PredictionResult


class SupportSelector:
    @staticmethod
    def select_random(items: Sequence[EscalationItem], budget: int, seed: int = 42) -> List[EscalationItem]:
        if len(items) <= budget:
            return list(items)
        rng = random.Random(seed)
        return rng.sample(list(items), budget)

    @staticmethod
    def select_uncertainty(
        items_with_pred: Sequence[Tuple[EscalationItem, PredictionResult]],
        budget: int,
    ) -> List[EscalationItem]:
        """Selects items where the student model was most uncertain.

        Uncertainty is quantified by Margin = P(top_1) - P(top_2).
        Smaller margin implies higher ambiguity.
        """
        if len(items_with_pred) <= budget:
            return [it for it, _ in items_with_pred]

        scored: List[Tuple[float, EscalationItem]] = []
        for item, pred in items_with_pred:
            probs = sorted(pred.probabilities.values(), reverse=True)
            margin = probs[0] - (probs[1] if len(probs) > 1 else 0.0)
            scored.append((margin, item))

        # Sort ascending by margin (most ambiguous / uncertain first)
        scored.sort(key=lambda x: x[0])
        return [it for _, it in scored[:budget]]

"""Support selection policies: Random vs Uncertainty-based."""
from __future__ import annotations

import random
from typing import List, Sequence, Tuple
from .gates import PrequentialEvent
from .models import SelectivePrediction


class SupportSelector:
    @staticmethod
    def select_random(items: Sequence[PrequentialEvent], budget: int, seed: int = 42) -> List[PrequentialEvent]:
        if len(items) <= budget:
            return list(items)
        rng = random.Random(seed)
        return rng.sample(list(items), budget)

    @staticmethod
    def select_uncertainty(
        items_with_pred: Sequence[Tuple[PrequentialEvent, SelectivePrediction]],
        budget: int,
    ) -> List[PrequentialEvent]:
        """Selects items where the student was most uncertain (smallest margin between top-1 and top-2)."""
        if len(items_with_pred) <= budget:
            return [it for it, _ in items_with_pred]

        # Sort ascending by margin (lowest confidence difference first)
        scored = sorted(items_with_pred, key=lambda pair: pair[1].margin)
        return [it for it, _ in scored[:budget]]

"""Online Exemplar Feedback Store & Memory-Augmented Retrieval.

Allows user corrections, ghost promotions, and modal choices to immediately adapt
retrieval rankings through a persistent k-NN exemplar memory cache without model retraining.
"""

from __future__ import annotations

import json
import math
import os
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from threading import RLock
from typing import Any, Dict, List, Optional, Sequence, Tuple

from src.acre.retrieval_ui.retriever import RetrievedCandidate, _dot, _l2_normalize


@dataclass
class FeedbackExemplar:
    query: str
    confirmed_intent: str
    vector: List[float]
    timestamp: float
    source: str = "USER_SELECTION"  # "USER_SELECTION", "GHOST_PROMOTION", "CHOOSE_MODAL"


class FeedbackMemoryStore:
    """Stores user interaction exemplars and boosts retrieval ranking via memory similarity."""

    def __init__(
        self,
        *,
        max_exemplars: int = 500,
        similarity_threshold: float = 0.82,
        boost_weight: float = 0.15,
        storage_path: Optional[str] = None,
    ) -> None:
        self.max_exemplars = max_exemplars
        self.similarity_threshold = similarity_threshold
        self.boost_weight = boost_weight
        self.storage_path = Path(storage_path) if storage_path else None
        self._exemplars: List[FeedbackExemplar] = []
        self._lock = RLock()
        self.load()

    def record_feedback(
        self,
        query: str,
        confirmed_intent: str,
        query_vector: Sequence[float],
        source: str = "USER_SELECTION",
    ) -> None:
        """Stores a confirmed user choice as an exemplar."""
        with self._lock:
            dim = len(query_vector)
            norm_vec = _l2_normalize(query_vector, dim)
            exemplar = FeedbackExemplar(
                query=query,
                confirmed_intent=confirmed_intent,
                vector=norm_vec,
                timestamp=time.time(),
                source=source,
            )
            # Remove any identical query to avoid duplicate bloat
            self._exemplars = [e for e in self._exemplars if e.query.lower() != query.lower()]
            self._exemplars.append(exemplar)

            if len(self._exemplars) > self.max_exemplars:
                self._exemplars.pop(0)

            self.save()

    def augment_candidates(
        self,
        query_vector: Sequence[float],
        base_candidates: List[RetrievedCandidate],
    ) -> Tuple[List[RetrievedCandidate], Dict[str, float]]:
        """Applies memory-based similarity boosts to base candidates."""
        with self._lock:
            if not self._exemplars:
                return base_candidates, {}

            dim = len(query_vector)
            norm_q = _l2_normalize(query_vector, dim)

            # Find matching exemplars above similarity threshold
            intent_boosts: Dict[str, float] = {}
            for ex in self._exemplars:
                if len(ex.vector) != dim:
                    continue
                sim = _dot(norm_q, ex.vector)
                if sim >= self.similarity_threshold:
                    # Exponential boost proportional to similarity excess
                    excess = (sim - self.similarity_threshold) / (1.0 - self.similarity_threshold + 1e-6)
                    boost = self.boost_weight * excess
                    intent_boosts[ex.confirmed_intent] = max(intent_boosts.get(ex.confirmed_intent, 0.0), boost)

            if not intent_boosts:
                return base_candidates, {}

            augmented: List[RetrievedCandidate] = []
            for cand in base_candidates:
                boost = intent_boosts.get(cand.component_id, 0.0)
                new_score = round(min(1.0, cand.score + boost), 4)
                augmented.append(
                    RetrievedCandidate(
                        component_id=cand.component_id,
                        title=cand.title,
                        score=new_score,
                        matched_prototype=cand.matched_prototype if boost == 0 else f"{cand.matched_prototype} [+feedback {boost:.2f}]",
                        is_composite=cand.is_composite,
                        sub_component_ids=cand.sub_component_ids,
                        category=cand.category,
                    )
                )

            augmented.sort(key=lambda x: x.score, reverse=True)
            return augmented, intent_boosts

    def save(self) -> None:
        if not self.storage_path:
            return
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        data = [asdict(e) for e in self._exemplars]
        self.storage_path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    def load(self) -> None:
        if not self.storage_path or not self.storage_path.is_file():
            return
        try:
            raw = json.loads(self.storage_path.read_text(encoding="utf-8"))
            self._exemplars = [FeedbackExemplar(**item) for item in raw]
        except Exception:
            self._exemplars = []

    def clear(self) -> None:
        with self._lock:
            self._exemplars.clear()
            self.save()

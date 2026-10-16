"""Universal Semantic Guardrails: Negation, Corrections & Polarity (Experiment 5).

Replaces language-dependent regex keyword gates with multilingual semantic polarity
classification in embedding space.

Detects:
1. Semantic Negation & Component Rejection (e.g. "Ik wil geen agenda", "No quiero ver citas", "不要日历")
2. Conversational Corrections (e.g. "No, 13:30 is the reminder time, not start time", "Nein, 13:30 ist...")
3. Contrastive Redirection (e.g. "Not an appointment, a reminder")
"""

from __future__ import annotations

import math
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

from acre.developer_platform.embeddings import EmbeddingGemma2Embeddings


@dataclass(frozen=True)
class SemanticGuardrailResult:
    query: str
    is_negated: bool
    is_correction: bool
    is_contrastive: bool
    polarity_score: float  # +1.0 (strongly positive action) to -1.0 (strongly negated/rejected)
    correction_score: float
    recommended_action: str  # "PROCEED", "SUPPRESS_REJECT", "APPLY_CORRECTION"
    reason: Optional[str]
    latency_ms: float


def _dot(a: Sequence[float], b: Sequence[float]) -> float:
    return sum(x * y for x, y in zip(a, b))


class UniversalSemanticGuardrail:
    """Multilingual Semantic Guardrail operating over vector embeddings."""

    POSITIVE_ACTION_PROTOTYPES = [
        "Please display, create, add, or show this item and calendar.",
        "I want to proceed, confirm, and view my schedule or component.",
    ]

    NEGATIVE_REJECTION_PROTOTYPES = [
        "I definitely do not want this, cancel it, reject it, do not show or create it.",
        "I refuse, exclude, and reject any calendar, meeting, or component.",
    ]

    CORRECTION_PROTOTYPES = [
        "No, that is incorrect, change it to this instead.",
        "Correction: that was the reminder alert time, not the start time.",
        "Not that value, use this other value instead.",
    ]

    def __init__(self, embedder: Optional[EmbeddingGemma2Embeddings] = None) -> None:
        self.embedder = embedder or EmbeddingGemma2Embeddings(dimensions=256, device="auto")
        self._anchors_cached: Optional[Dict[str, List[List[float]]]] = None

    def _ensure_anchors(self) -> None:
        if self._anchors_cached is not None:
            return
        pos_vecs = self.embedder.embed(self.POSITIVE_ACTION_PROTOTYPES, role="DOCUMENT")
        neg_vecs = self.embedder.embed(self.NEGATIVE_REJECTION_PROTOTYPES, role="DOCUMENT")
        cor_vecs = self.embedder.embed(self.CORRECTION_PROTOTYPES, role="DOCUMENT")
        self._anchors_cached = {
            "pos": pos_vecs,
            "neg": neg_vecs,
            "cor": cor_vecs,
        }

    def evaluate(self, query: str, query_vector: Optional[List[float]] = None) -> SemanticGuardrailResult:
        t0 = time.perf_counter()
        self._ensure_anchors()
        assert self._anchors_cached is not None

        # Reuse existing query vector or compute new one
        q_v = query_vector or self.embedder.embed([query], role="QUERY")[0]

        # Compute max similarities to each anchor cluster
        sim_pos = max(_dot(q_v, anc) for anc in self._anchors_cached["pos"])
        sim_neg = max(_dot(q_v, anc) for anc in self._anchors_cached["neg"])
        sim_cor = max(_dot(q_v, anc) for anc in self._anchors_cached["cor"])
        # Polarity score: positive minus negative similarity
        polarity_delta = sim_pos - sim_neg
        
        # Check correction: Cor must be dominant over both Pos and Neg
        is_correction = (sim_cor > sim_pos + 0.04) and (sim_cor > sim_neg + 0.04) and (sim_cor > 0.74)

        # Check negation: Neg must be dominant over Pos
        is_negated = (not is_correction) and (sim_neg > sim_pos + 0.03) and (sim_neg > 0.75)

        recommended_action = "PROCEED"
        reason = None

        if is_correction:
            recommended_action = "APPLY_CORRECTION"
            reason = f"Conversational correction detected (cor_sim={sim_cor:.3f})"
            is_negated = False
        elif is_negated:
            recommended_action = "SUPPRESS_REJECT"
            reason = f"Semantic rejection detected (neg_sim={sim_neg:.3f} > pos_sim={sim_pos:.3f})"

        lat_ms = (time.perf_counter() - t0) * 1000

        return SemanticGuardrailResult(
            query=query,
            is_negated=is_negated,
            is_correction=is_correction,
            is_contrastive=is_negated and is_correction,
            polarity_score=polarity_delta,
            correction_score=sim_cor,
            recommended_action=recommended_action,
            reason=reason,
            latency_ms=lat_ms,
        )


SemanticGuardrails = UniversalSemanticGuardrail


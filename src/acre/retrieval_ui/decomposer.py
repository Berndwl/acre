"""Multi-Intent Span Decomposer for Retrieval-First Generative UI.

Decomposes complex, multi-intent requests into constituent task spans,
detects composite patterns, and handles conjunction merging without LLM latency.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from typing import Any, List, Optional, Tuple

from src.acre.retrieval_ui.retriever import ComponentRetriever, RetrievalResult


@dataclass(frozen=True)
class IntentSpan:
    span_index: int
    text: str
    retrieval: RetrievalResult
    primary_intent: str
    confidence: float


@dataclass(frozen=True)
class DecompositionResult:
    original_query: str
    is_multi_intent: bool
    spans: List[IntentSpan]
    matched_composite_pattern: Optional[str] = None
    composite_confidence: Optional[float] = None
    latency_ms: float = 0.0


# Multi-intent splitting regex delimiters (English and Dutch)
CONJUNCTION_PATTERN = re.compile(
    r"(?:\s+(?:and(?:\s+also)?|en(?:\s+ook)?|plus|afterwards|daarna|then|vervolgens)\s+|;\s*|\n+)",
    flags=re.IGNORECASE,
)


class MultiIntentDecomposer:
    """Decomposes compound user inputs into distinct semantic task spans."""

    def __init__(
        self,
        retriever: ComponentRetriever,
        *,
        composite_threshold: float = 0.72,
        span_min_words: int = 2,
    ) -> None:
        self.retriever = retriever
        self.composite_threshold = composite_threshold
        self.span_min_words = span_min_words

    def decompose(self, query: str) -> DecompositionResult:
        t0 = time.perf_counter()
        clean = query.strip()

        # Step 1: Check top retrieval across all items (atomic and composite)
        all_retrieval = self.retriever.retrieve(clean, top_k=5, filter_composites=None)
        top_overall = all_retrieval.top_candidate

        if (
            top_overall
            and top_overall.is_composite
            and top_overall.score >= self.composite_threshold
            and not all_retrieval.ambiguous
        ):
            # The compound query directly triggers a known composite pattern
            latency = round((time.perf_counter() - t0) * 1000, 3)
            return DecompositionResult(
                original_query=clean,
                is_multi_intent=True,
                spans=[
                    IntentSpan(
                        span_index=0,
                        text=clean,
                        retrieval=all_retrieval,
                        primary_intent=top_overall.component_id,
                        confidence=top_overall.score,
                    )
                ],
                matched_composite_pattern=top_overall.component_id,
                composite_confidence=top_overall.score,
                latency_ms=latency,
            )

        # Step 2: Conjunction splitting
        raw_parts = [p.strip(" ,.;") for p in CONJUNCTION_PATTERN.split(clean)]
        valid_parts = [p for p in raw_parts if len(p.split()) >= self.span_min_words]

        # Fast path: single-intent
        if len(valid_parts) <= 1:
            retrieval = self.retriever.retrieve(clean, top_k=5, filter_composites=False)
            top = retrieval.top_candidate
            latency = round((time.perf_counter() - t0) * 1000, 3)
            return DecompositionResult(
                original_query=clean,
                is_multi_intent=False,
                spans=[
                    IntentSpan(
                        span_index=0,
                        text=clean,
                        retrieval=retrieval,
                        primary_intent=top.component_id if top else "note",
                        confidence=top.score if top else 0.0,
                    )
                ],
                latency_ms=latency,
            )

        # Step 3: Multi-intent spans evaluation
        spans: List[IntentSpan] = []
        for idx, part in enumerate(valid_parts):
            span_retrieval = self.retriever.retrieve(part, top_k=3, filter_composites=False)
            top = span_retrieval.top_candidate
            spans.append(
                IntentSpan(
                    span_index=idx,
                    text=part,
                    retrieval=span_retrieval,
                    primary_intent=top.component_id if top else "note",
                    confidence=top.score if top else 0.0,
                )
            )

        # Step 4: Coalescence / merging of adjacent identical intents
        # e.g. "buy milk and eggs" + "buy bread" -> merge into single todo
        merged_spans: List[IntentSpan] = []
        for span in spans:
            if merged_spans and merged_spans[-1].primary_intent == span.primary_intent:
                prev = merged_spans.pop()
                combined_text = f"{prev.text}, {span.text}"
                combined_retrieval = self.retriever.retrieve(combined_text, top_k=3, filter_composites=False)
                c_top = combined_retrieval.top_candidate
                merged_spans.append(
                    IntentSpan(
                        span_index=prev.span_index,
                        text=combined_text,
                        retrieval=combined_retrieval,
                        primary_intent=c_top.component_id if c_top else prev.primary_intent,
                        confidence=c_top.score if c_top else prev.confidence,
                    )
                )
            else:
                merged_spans.append(span)

        is_multi = len(merged_spans) > 1
        latency = round((time.perf_counter() - t0) * 1000, 3)

        return DecompositionResult(
            original_query=clean,
            is_multi_intent=is_multi,
            spans=merged_spans,
            latency_ms=latency,
        )

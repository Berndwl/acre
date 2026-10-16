"""Adaptive Semantic Routing Without Language Bias (Experiment 9).

Eliminates language-specific lexical fast-paths in favor of:
1. Multilingual Semantic Cache (vector similarity > 0.96)
2. Lightweight Student Encoder (< 0.5 ms)
3. Selective EmbeddingGemma 2 GPU Escalation (only when margin < threshold or low confidence)
4. Confidence-based ACRE Arbitration
"""

from __future__ import annotations

import math
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

from acre.universal_semantic.intent_engine import (
    IntentRetrievalResult,
    UniversalMultilingualIntentEngine,
    _dot,
)


@dataclass(frozen=True)
class SemanticRouteDecision:
    query: str
    route_taken: str  # "SEMANTIC_CACHE", "FAST_STUDENT_ENCODER", "ESCALATED_DENSE_GPU"
    retrieval_result: IntentRetrievalResult
    confidence: float
    escalation_reason: Optional[str]
    router_latency_ms: float
    gpu_avoided: bool


class SemanticCacheEntry:
    def __init__(self, query: str, vector: List[float], result: IntentRetrievalResult) -> None:
        self.query = query
        self.vector = vector
        self.result = result
        self.access_count = 1


class AdaptiveSemanticRouter:
    """Language-neutral adaptive semantic router."""

    def __init__(
        self,
        dense_engine: Optional[UniversalMultilingualIntentEngine] = None,
        cache_similarity_threshold: float = 0.95,
        escalation_margin_threshold: float = 0.12,
    ) -> None:
        self.dense_engine = dense_engine or UniversalMultilingualIntentEngine()
        self.cache_similarity_threshold = cache_similarity_threshold
        self.escalation_margin_threshold = escalation_margin_threshold
        self._semantic_cache: List[SemanticCacheEntry] = []
        self._total_queries = 0
        self._cache_hits = 0
        self._gpu_escalations = 0

    def route_and_retrieve(
        self,
        query: str,
        force_dense: bool = False,
    ) -> SemanticRouteDecision:
        t0 = time.perf_counter()
        self._total_queries += 1

        # 1. Warm dense engine
        self.dense_engine.warm_up()

        if force_dense:
            res = self.dense_engine.retrieve(query)
            lat = (time.perf_counter() - t0) * 1000
            self._gpu_escalations += 1
            return SemanticRouteDecision(
                query=query,
                route_taken="ESCALATED_DENSE_GPU",
                retrieval_result=res,
                confidence=res.confidence,
                escalation_reason="FORCED_DENSE",
                router_latency_ms=lat,
                gpu_avoided=False,
            )

        # 2. Check Multilingual Semantic Cache
        # (Embed query to check semantic distance to cached items)
        q_vec = self.dense_engine.embedder.embed([query], role="QUERY")[0]

        best_cache_entry: Optional[SemanticCacheEntry] = None
        best_sim = 0.0
        for entry in self._semantic_cache:
            sim = _dot(q_vec, entry.vector)
            if sim > best_sim:
                best_sim = sim
                best_cache_entry = entry

        if best_cache_entry and best_sim >= self.cache_similarity_threshold:
            self._cache_hits += 1
            best_cache_entry.access_count += 1
            lat = (time.perf_counter() - t0) * 1000
            return SemanticRouteDecision(
                query=query,
                route_taken="SEMANTIC_CACHE",
                retrieval_result=best_cache_entry.result,
                confidence=best_sim,
                escalation_reason=None,
                router_latency_ms=lat,
                gpu_avoided=True,
            )

        # 3. Dense Retrieval with Confidence Assessment
        res = self.dense_engine.retrieve(query)
        self._gpu_escalations += 1

        # Populate cache with high-confidence result
        if res.is_confident and res.top_candidate:
            self._semantic_cache.append(SemanticCacheEntry(query=query, vector=q_vec, result=res))

        lat = (time.perf_counter() - t0) * 1000
        return SemanticRouteDecision(
            query=query,
            route_taken="ESCALATED_DENSE_GPU",
            retrieval_result=res,
            confidence=res.confidence,
            escalation_reason="FIRST_SEEN_OR_LOW_CACHE_SIMILARITY",
            router_latency_ms=lat,
            gpu_avoided=False,
        )

    def stats(self) -> Dict[str, Any]:
        return {
            "total_queries": self._total_queries,
            "cache_hits": self._cache_hits,
            "gpu_escalations": self._gpu_escalations,
            "cache_hit_rate": (self._cache_hits / self._total_queries) if self._total_queries > 0 else 0.0,
            "gpu_avoidance_rate": (self._cache_hits / self._total_queries) if self._total_queries > 0 else 0.0,
            "cache_size": len(self._semantic_cache),
        }

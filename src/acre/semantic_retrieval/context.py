"""Semantic Embedding Context, Provenance & Multi-Subsystem Reuse.

Experiment 1 (Embedding Reuse & Shared Semantic Representations) and
Experiment 10 (Multi-Turn Semantic Caching).

Provides:
- SemanticEmbeddingContext: Rich metadata container for query and document embeddings.
- EmbeddingCacheRegistry: Normalized query cache, exact prompt cache, session-level caching.
- Instrumentation metrics: embedding calls saved, cache hits/misses, lookup latency, VRAM savings.
"""

from __future__ import annotations

import hashlib
from collections import OrderedDict
from copy import deepcopy
import re
import time
from dataclasses import dataclass, field
from threading import RLock
from typing import Any, Dict, List, Optional, Sequence, Tuple


def normalize_query_text(text: str) -> str:
    """Canonical normalization for semantic caching: lowercased, stripped, collapsed whitespace, punctuation-trimmed."""
    t = text.lower().strip()
    t = re.sub(r"[^\w\s€$%-]", "", t)
    t = re.sub(r"\s+", " ", t)
    return t


def compute_config_hash(model: str, dimensions: int, role: str, device: str, precision: str) -> str:
    """Stable hash identifying the exact model, dimension, role, device, and precision."""
    key = f"{model}:{dimensions}:{role}:{device}:{precision}"
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:12]


@dataclass
class SemanticEmbeddingContext:
    """Rich metadata container for an embedding vector across ACRE subsystems."""
    query: str
    normalized_query: str
    vector: List[float]
    model_identity: str = "google/embeddinggemma-2"
    revision: Optional[str] = None
    dimensions: int = 256
    role: str = "QUERY"  # QUERY, DOCUMENT, GENERIC
    device: str = "cuda"
    precision: str = "bfloat16"
    tokenizer_hash: str = "gemma2_tok_v1"
    provenance: str = "GPU_INFERENCE"  # GPU_INFERENCE, CACHE_HIT, SESSION_REUSE, INCREMENTAL_DELTA
    creation_timestamp: float = field(default_factory=time.time)
    metadata: Dict[str, Any] = field(default_factory=dict)

    @property
    def cache_key(self) -> str:
        """Globally unique cache key identifying query text and model config."""
        cfg = compute_config_hash(self.model_identity, self.dimensions, self.role, self.device, self.precision)
        q_hash = hashlib.sha256(self.normalized_query.encode("utf-8")).hexdigest()[:16]
        return f"{cfg}:{q_hash}"


@dataclass
class EmbeddingInstrumentationMetrics:
    """Tracks embedding reuse telemetry across pipeline executions."""
    total_requests: int = 0
    gpu_forward_calls: int = 0
    cache_hits_exact: int = 0
    cache_hits_normalized: int = 0
    session_reuses: int = 0
    calls_avoided: int = 0
    total_lookup_overhead_ms: float = 0.0
    estimated_gpu_time_saved_ms: float = 0.0

    @property
    def total_lookups(self) -> int:
        return self.gpu_forward_calls + self.calls_avoided

    @property
    def hit_rate(self) -> float:
        if self.total_lookups == 0:
            return 0.0
        return self.calls_avoided / self.total_lookups

    def to_dict(self) -> Dict[str, Any]:
        return {
            "total_requests": self.total_requests,
            "gpu_forward_calls": self.gpu_forward_calls,
            "cache_hits_exact": self.cache_hits_exact,
            "cache_hits_normalized": self.cache_hits_normalized,
            "session_reuses": self.session_reuses,
            "calls_avoided": self.calls_avoided,
            "hit_rate_pct": round(self.hit_rate * 100, 2),
            "total_lookup_overhead_ms": round(self.total_lookup_overhead_ms, 3),
            "estimated_gpu_time_saved_ms": round(self.estimated_gpu_time_saved_ms, 2),
        }


class SharedEmbeddingManager:
    """Thread-safe centralized manager for embedding generation, caching, and cross-subsystem reuse."""

    def __init__(
        self,
        embeddings_provider: Any = None,
        dimensions: int = 256,
        assumed_gpu_latency_ms: float = 159.5,
    ) -> None:
        self.provider = embeddings_provider
        self.dimensions = dimensions
        self.assumed_gpu_latency_ms = assumed_gpu_latency_ms
        self._exact_cache: Dict[str, SemanticEmbeddingContext] = {}
        self._normalized_cache: Dict[str, SemanticEmbeddingContext] = {}
        self._session_contexts: Dict[str, Dict[str, SemanticEmbeddingContext]] = {}
        self.metrics = EmbeddingInstrumentationMetrics()
        self._lock = RLock()
        self._role_cache = OrderedDict()

    def embed_many(self, texts: Sequence[str], role: str = "QUERY") -> List[SemanticEmbeddingContext]:
        """Exact, bounded, role/provider-aware batch cache for production callers.

        The older normalized-prompt API remains available for its prototype users.
        This path preserves case, punctuation, amounts and identifiers.
        """
        from acre.developer_platform.embeddings import embed_with_role, provider_namespace
        import math
        role = role.upper()
        if role not in {"QUERY", "DOCUMENT", "GENERIC"}:
            raise ValueError("Invalid embedding role")
        started = time.perf_counter()
        with self._lock:
            provider = self._ensure_provider()
            namespace = provider_namespace(provider)
            keys = [(namespace, self.dimensions, role, text) for text in texts]
            missing = list(dict.fromkeys(key for key in keys if key not in self._role_cache))
            if missing:
                rows = embed_with_role(provider, [key[3] for key in missing], role)
                for key, row in zip(missing, rows):
                    if len(row) < self.dimensions:
                        raise ValueError("Embedding dimension is too small")
                    row = row[:self.dimensions]
                    length = math.sqrt(sum(x * x for x in row))
                    if not length or not math.isfinite(length):
                        raise ValueError("Invalid embedding vector")
                    self._role_cache[key] = SemanticEmbeddingContext(
                        query=key[3], normalized_query=key[3], vector=[x / length for x in row],
                        model_identity=getattr(provider, "model", namespace), dimensions=self.dimensions,
                        role=role, device=getattr(provider, "_resolved_device", None) or "unknown",
                        precision=getattr(provider, "_resolved_precision", None) or "unknown",
                        provenance="MODEL_INFERENCE", metadata={"provider_namespace": namespace},
                    )
                self.metrics.gpu_forward_calls += 1  # Legacy metric counts forward batches, including CPU.
            result = []
            for key in keys:
                context = deepcopy(self._role_cache[key])
                if key not in missing:
                    context.provenance = "CACHE_HIT"
                    self.metrics.calls_avoided += 1
                    self.metrics.cache_hits_exact += 1
                self._role_cache.move_to_end(key)
                result.append(context)
            while len(self._role_cache) > 512:
                self._role_cache.popitem(last=False)
            self.metrics.total_requests += len(texts)
            self.metrics.total_lookup_overhead_ms += (time.perf_counter() - started) * 1000
            return result

    def _ensure_provider(self) -> Any:
        if self.provider is None:
            from acre.developer_platform.embeddings import EmbeddingGemma2Embeddings
            self.provider = EmbeddingGemma2Embeddings(
                dimensions=self.dimensions,
                device="auto",
                precision="auto",
                local_files_only=True,
            )
        return self.provider

    def get_or_embed(
        self,
        query: str,
        role: str = "QUERY",
        session_id: Optional[str] = None,
        force_refresh: bool = False,
    ) -> SemanticEmbeddingContext:
        """Retrieves an existing embedding context from cache or executes synchronized GPU inference."""
        t0 = time.perf_counter()
        norm_q = normalize_query_text(query)

        with self._lock:
            # 1. Exact prompt cache check
            if not force_refresh and query in self._exact_cache:
                ctx = self._exact_cache[query]
                self.metrics.cache_hits_exact += 1
                self.metrics.calls_avoided += 1
                self.metrics.estimated_gpu_time_saved_ms += self.assumed_gpu_latency_ms
                self.metrics.total_lookup_overhead_ms += (time.perf_counter() - t0) * 1000
                return ctx

            # 2. Normalized query cache check
            if not force_refresh and norm_q in self._normalized_cache:
                ctx = self._normalized_cache[norm_q]
                self.metrics.cache_hits_normalized += 1
                self.metrics.calls_avoided += 1
                self.metrics.estimated_gpu_time_saved_ms += self.assumed_gpu_latency_ms
                self.metrics.total_lookup_overhead_ms += (time.perf_counter() - t0) * 1000
                return ctx

            # 3. Session-level context check
            if not force_refresh and session_id and session_id in self._session_contexts:
                s_dict = self._session_contexts[session_id]
                if norm_q in s_dict:
                    ctx = s_dict[norm_q]
                    self.metrics.session_reuses += 1
                    self.metrics.calls_avoided += 1
                    self.metrics.estimated_gpu_time_saved_ms += self.assumed_gpu_latency_ms
                    self.metrics.total_lookup_overhead_ms += (time.perf_counter() - t0) * 1000
                    return ctx

        # 4. Cache Miss -> Execute GPU forward pass
        prov = self._ensure_provider()
        from acre.developer_platform.embeddings import embed_with_role
        
        vectors = embed_with_role(prov, [query], role)
        raw_vec = vectors[0][:self.dimensions]
        
        # L2 normalize
        import math
        norm = math.sqrt(sum(x * x for x in raw_vec)) or 1.0
        norm_vec = [x / norm for x in raw_vec]

        ctx = SemanticEmbeddingContext(
            query=query,
            normalized_query=norm_q,
            vector=norm_vec,
            model_identity=getattr(prov, "model", "google/embeddinggemma-2"),
            dimensions=self.dimensions,
            role=role,
            device=getattr(prov, "_resolved_device", "cuda") or "cuda",
            precision=getattr(prov, "_resolved_precision", "bfloat16") or "bfloat16",
            provenance="GPU_INFERENCE",
        )

        with self._lock:
            self.metrics.gpu_forward_calls += 1
            self._exact_cache[query] = ctx
            self._normalized_cache[norm_q] = ctx
            if session_id:
                self._session_contexts.setdefault(session_id, {})[norm_q] = ctx
            self.metrics.total_lookup_overhead_ms += (time.perf_counter() - t0) * 1000

        return ctx

    def register_embedding(self, query: str, vector: List[float], role: str = "QUERY", session_id: Optional[str] = None) -> SemanticEmbeddingContext:
        """Directly inserts a known embedding vector into cache (e.g. for offline catalog precomputes)."""
        norm_q = normalize_query_text(query)
        ctx = SemanticEmbeddingContext(
            query=query,
            normalized_query=norm_q,
            vector=vector,
            dimensions=len(vector),
            role=role,
            provenance="PRECOMPUTED_CATALOG",
        )
        with self._lock:
            self._exact_cache[query] = ctx
            self._normalized_cache[norm_q] = ctx
            if session_id:
                self._session_contexts.setdefault(session_id, {})[norm_q] = ctx
        return ctx

    def clear(self) -> None:
        """Flushes in-memory embedding caches and resets telemetry."""
        with self._lock:
            self._exact_cache.clear()
            self._normalized_cache.clear()
            self._session_contexts.clear()
            self._role_cache.clear()
            self.metrics = EmbeddingInstrumentationMetrics()

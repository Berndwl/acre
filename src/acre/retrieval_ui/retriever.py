"""Dense Component and Pattern Retriever for Generative UI.

Supports multi-prototype indexing, prototype pooling (MaxSim / Centroid / Top2-Mean),
Matryoshka representation scaling (128d, 256d, 512d, 768d), and precomputed vector caching.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from threading import RLock
from typing import Any, Dict, List, Optional, Sequence, Tuple

from src.acre.retrieval_ui.components import ALL_COMPONENTS, COMPONENT_REGISTRY, ComponentSpec


@dataclass(frozen=True)
class RetrievedCandidate:
    component_id: str
    title: str
    score: float
    matched_prototype: str
    is_composite: bool
    sub_component_ids: List[str]
    category: str


@dataclass(frozen=True)
class RetrievalResult:
    query: str
    candidates: List[RetrievedCandidate]
    top_candidate: Optional[RetrievedCandidate]
    margin: float  # Score gap between rank 1 and rank 2
    ambiguous: bool
    latency_ms: float
    dimensions: int
    pooling_strategy: str


def _dot(a: Sequence[float], b: Sequence[float]) -> float:
    return sum(float(x) * float(y) for x, y in zip(a, b))


def _l2_normalize(vector: Sequence[float], dim: int) -> List[float]:
    truncated = [float(x) for x in vector[:dim]]
    norm = math.sqrt(sum(x * x for x in truncated))
    if not norm or not math.isfinite(norm):
        return [0.0] * dim
    return [x / norm for x in truncated]


class ComponentRetriever:
    """Precomputed dense catalog retriever using role-aware embeddings."""

    def __init__(
        self,
        embeddings_provider: Any = None,
        *,
        catalog: Optional[List[ComponentSpec]] = None,
        dimensions: int = 256,
        pooling_strategy: str = "MAX_SIM",  # "MAX_SIM", "CENTROID", "TOP2_MEAN"
        ambiguity_margin: float = 0.05,
        feedback_store: Optional[Any] = None,
    ) -> None:
        self.catalog = catalog or ALL_COMPONENTS
        self.dimensions = dimensions
        self.pooling_strategy = pooling_strategy.upper()
        self.ambiguity_margin = ambiguity_margin
        self.feedback_store = feedback_store
        self._provider = embeddings_provider
        self._lock = RLock()

        # Indexed structure: list of (component_id, prototype_text, vector)
        self._prototype_records: List[Tuple[str, str, List[float]]] = []
        # Centroid vectors per component: component_id -> normalized centroid
        self._centroids: Dict[str, List[float]] = {}
        self._indexed = False

    def _ensure_provider(self) -> Any:
        if self._provider is None:
            from src.acre.developer_platform.embeddings import EmbeddingGemma2Embeddings
            self._provider = EmbeddingGemma2Embeddings(
                dimensions=768,
                device="auto",
                precision="auto",
                local_files_only=True,
            )
        if hasattr(self._provider, "dimensions") and self._provider.dimensions < self.dimensions:
            self._provider.dimensions = max(768, self.dimensions)
        return self._provider

    # Class-level cache of raw un-truncated prototype vectors
    _RAW_CACHE: Dict[Tuple[str, str], List[float]] = {}

    def index(self, force_reindex: bool = False) -> None:
        """Precomputes and caches normalized prototype vectors for all catalog items."""
        with self._lock:
            if self._indexed and not force_reindex:
                return

            provider = self._ensure_provider()
            records_to_embed: List[Tuple[str, str]] = []
            for spec in self.catalog:
                records_to_embed.append((spec.id, spec.description))
                for proto in spec.prototypes:
                    records_to_embed.append((spec.id, proto))

            missing_records = [r for r in records_to_embed if r not in ComponentRetriever._RAW_CACHE or len(ComponentRetriever._RAW_CACHE[r]) < self.dimensions]
            if missing_records:
                texts = [r[1] for r in missing_records]
                from src.acre.developer_platform.embeddings import embed_with_role
                raw_vectors = embed_with_role(provider, texts, "DOCUMENT")
                for r, vec in zip(missing_records, raw_vectors):
                    ComponentRetriever._RAW_CACHE[r] = list(vec)

            self._prototype_records = []
            component_vectors: Dict[str, List[List[float]]] = {}

            for (cid, proto) in records_to_embed:
                raw_vec = ComponentRetriever._RAW_CACHE[(cid, proto)]
                norm_vec = _l2_normalize(raw_vec, self.dimensions)
                self._prototype_records.append((cid, proto, norm_vec))
                component_vectors.setdefault(cid, []).append(norm_vec)

            # Compute centroids
            self._centroids = {}
            for cid, vecs in component_vectors.items():
                dim_len = len(vecs[0]) if vecs else self.dimensions
                mean_vec = [sum(v[i] for v in vecs) / len(vecs) for i in range(dim_len)]
                self._centroids[cid] = _l2_normalize(mean_vec, self.dimensions)

            self._indexed = True

    def retrieve(
        self,
        query: str,
        *,
        top_k: int = 5,
        filter_composites: Optional[bool] = None,
    ) -> RetrievalResult:
        """Scores all catalog components against the query in <1ms (once indexed)."""
        import time
        t0 = time.perf_counter()

        self.index()
        provider = self._ensure_provider()

        from src.acre.developer_platform.embeddings import embed_with_role
        q_vectors = embed_with_role(provider, [query], "QUERY")
        q_vec = _l2_normalize(q_vectors[0], self.dimensions)

        # Score per component according to pooling strategy
        component_scores: Dict[str, Tuple[float, str]] = {}  # cid -> (score, best_proto)

        if self.pooling_strategy == "CENTROID":
            for cid, c_vec in self._centroids.items():
                sim = _dot(q_vec, c_vec)
                component_scores[cid] = (sim, "centroid")
        else:
            # MAX_SIM or TOP2_MEAN
            proto_sims: Dict[str, List[Tuple[float, str]]] = {}
            for cid, proto, p_vec in self._prototype_records:
                sim = _dot(q_vec, p_vec)
                proto_sims.setdefault(cid, []).append((sim, proto))

            for cid, sims in proto_sims.items():
                sorted_sims = sorted(sims, key=lambda x: x[0], reverse=True)
                if self.pooling_strategy == "TOP2_MEAN" and len(sorted_sims) >= 2:
                    score = (sorted_sims[0][0] + sorted_sims[1][0]) / 2.0
                    component_scores[cid] = (score, sorted_sims[0][1])
                else:
                    component_scores[cid] = (sorted_sims[0][0], sorted_sims[0][1])

        # Filter composites if requested
        ranked_items = []
        for cid, (score, best_proto) in component_scores.items():
            spec = COMPONENT_REGISTRY.get(cid)
            if not spec:
                continue
            if filter_composites is not None:
                if filter_composites and not spec.is_composite:
                    continue
                if not filter_composites and spec.is_composite:
                    continue
            ranked_items.append((score, cid, best_proto, spec))

        ranked_items.sort(key=lambda x: x[0], reverse=True)

        candidates = [
            RetrievedCandidate(
                component_id=spec.id,
                title=spec.title,
                score=round(score, 4),
                matched_prototype=best_proto,
                is_composite=spec.is_composite,
                sub_component_ids=list(spec.sub_component_ids),
                category=spec.category,
            )
            for score, cid, best_proto, spec in ranked_items[:top_k]
        ]
        if self.feedback_store:
            candidates, _ = self.feedback_store.augment_candidates(q_vec, candidates)

        top_cand = candidates[0] if candidates else None
        margin = round(candidates[0].score - candidates[1].score, 4) if len(candidates) >= 2 else 1.0
        ambiguous = margin < self.ambiguity_margin if len(candidates) >= 2 else False

        latency = round((time.perf_counter() - t0) * 1000, 3)

        return RetrievalResult(
            query=query,
            candidates=candidates,
            top_candidate=top_cand,
            margin=margin,
            ambiguous=ambiguous,
            latency_ms=latency,
            dimensions=self.dimensions,
            pooling_strategy=self.pooling_strategy,
        )

"""Local retrieval -> typed wireframe -> UI. No autoregressive model in this path."""
from __future__ import annotations

from collections import OrderedDict
import json
from pathlib import Path
import re
from threading import RLock
import time

import numpy as np

from .catalog import CATALOG, fingerprint
from .contracts import GenerateRequest

INDEX = Path(__file__).with_name("catalog.npz")
STOP = set("a an the de het een van voor met mijn me mij ik je we wij dit dat die deze toon show maak create make geef give please graag en and of or op in per to een als is zijn naar wil zou kunnen kunnen you your aan bij".split())


def tokens(text):
    aliases = {"grafieken": "grafiek", "tabellen": "tabel", "formulieren": "formulier"}
    return {aliases.get(word, word) for word in re.findall(r"[\w-]+", text.casefold())} - STOP


class EdgeEngine:
    def __init__(self, provider=None, index_path=INDEX):
        self._provider = provider
        self.index_path = Path(index_path)
        self._vectors = None
        self._namespace = None
        self._lock = RLock()
        self._queries = OrderedDict()
        self._failure = None
        self._retry_after = 0.0
        self._embedding_manager = None

    def embeddings(self):
        """Share the provider and exact-role cache with review routing and graph search."""
        from acre.semantic_retrieval.context import SharedEmbeddingManager
        with self._lock:
            provider = self.provider()
            if self._embedding_manager is None or self._embedding_manager.provider is not provider:
                self._embedding_manager = SharedEmbeddingManager(provider, dimensions=getattr(provider, 'dimensions', 256))
            return self._embedding_manager

    def provider(self):
        if self._provider is None:
            from acre.developer_platform.embeddings import EmbeddingGemma2Embeddings
            self._provider = EmbeddingGemma2Embeddings(dimensions=256, local_files_only=True, text_only=True)
        return self._provider

    def warmup(self):
        """Load local weights and run an embedding before serving the first visitor."""
        result = self.generate(GenerateRequest(prompt="Toon een dashboard"))
        if result["diagnostics"]["fallback"]:
            raise RuntimeError("GenUI Edge Gemma warmup failed: " + result["diagnostics"]["fallback"])
        return result["diagnostics"]

    @staticmethod
    def normalize(rows):
        rows = np.asarray(rows, dtype=np.float32)
        if rows.ndim != 2 or not np.isfinite(rows).all():
            raise ValueError("Invalid embedding matrix")
        norms = np.linalg.norm(rows, axis=1, keepdims=True)
        if (norms <= 0).any():
            raise ValueError("Zero embedding vector")
        return rows / norms

    def prepare(self, persist=False):
        from acre.developer_platform.embeddings import embed_with_role, provider_namespace
        with self._lock:
            provider = self.provider()
            namespace = provider_namespace(provider)
            if self._vectors is not None and namespace == self._namespace:
                return
            manifest = {"catalog": fingerprint(), "provider": namespace, "ids": [item["id"] for item in CATALOG]}
            vectors = None
            if self.index_path.is_file():
                try:
                    with np.load(self.index_path, allow_pickle=False) as index:
                        if json.loads(str(index["manifest"].item())) == manifest:
                            vectors = self.normalize(index["vectors"])
                            if vectors.shape[0] != len(CATALOG):
                                vectors = None
                except (ValueError, KeyError, OSError):
                    vectors = None
            if vectors is None:
                vectors = self.normalize([ctx.vector for ctx in self.embeddings().embed_many([item["description"] for item in CATALOG], "DOCUMENT")])
            if persist:
                np.savez_compressed(self.index_path, vectors=vectors, manifest=json.dumps(manifest))
            self._vectors, self._namespace = vectors, namespace
            self._queries.clear()
            self._failure = None

    def retrieve(self, clauses, mode):
        started = time.perf_counter()
        semantic, cache_hit, fallback = None, False, None
        if mode == "hybrid":
            with self._lock:
                if time.monotonic() < self._retry_after:
                    fallback = self._failure
                else:
                    try:
                        from acre.developer_platform.embeddings import embed_with_role
                        self.prepare()
                        key = (self._namespace, tuple(clauses))
                        cache_hit = key in self._queries
                        if cache_hit:
                            semantic = self._queries[key].copy()
                            self._queries.move_to_end(key)
                        else:
                            query = self.normalize([ctx.vector for ctx in self.embeddings().embed_many(clauses, "QUERY")])
                            semantic = query @ self._vectors.T
                            self._queries[key] = semantic.copy()
                            if len(self._queries) > 256:
                                self._queries.popitem(last=False)
                    except Exception as exc:
                        # Failure is observable; never present lexical matches as Gemma output.
                        fallback = type(exc).__name__
                        self._failure, self._retry_after = fallback, time.monotonic() + 30
        rankings = []
        for i, clause in enumerate(clauses):
            words = tokens(clause)
            ranked = []
            for j, item in enumerate(CATALOG):
                overlap = words & tokens(item["description"] + " " + item["id"])
                lexical = min(1.0, len(overlap) / max(1, min(3, len(words))))
                dense = float(semantic[i, j]) if semantic is not None else None
                score = lexical if dense is None else 0.45 * lexical + 0.55 * max(0, dense)
                ranked.append({"component": item["id"], "score": round(score, 4), "lexical": round(lexical, 4), "semantic": round(dense, 4) if dense is not None else None, "matches": sorted(overlap)})
            rankings.append(sorted(ranked, key=lambda x: x["score"], reverse=True))
        return rankings, {"mode": "hybrid" if semantic is not None else "lexical", "model": getattr(self._provider, "model", None) if semantic is not None else None, "cache_hit": cache_hit, "fallback": fallback, "retrieval_ms": round((time.perf_counter() - started) * 1000, 2), "score_kind": "ranking_score_not_probability", "location": "local-service"}

    def generate(self, request: GenerateRequest):
        from .planner import Planner
        return Planner(self).generate(request)


ENGINE = EdgeEngine()

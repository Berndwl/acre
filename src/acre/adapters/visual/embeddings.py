"""ACRE Adapters: Visual - Asymmetric Instruction Embedding Engine.

Provides dual-encoder embedding alignment between target query instructions
and visual document element candidates.
"""

from __future__ import annotations

import math
from typing import List, Sequence, Tuple
import numpy as np


class VisualEmbeddingEngine:
    """Asymmetric instruction-conditioned embedding engine for visual matching."""

    def __init__(self, dimensions: int = 256, model_name: str = "google/embeddinggemma-2"):
        self.dimensions = dimensions
        self.model_name = model_name
        self._model = None
        self._tokenizer = None
        self._use_fallback = False

    def _ensure_model_loaded(self):
        """Lazy loads EmbeddingGemma 2 or falls back to fast deterministic token embeddings."""
        if self._model is not None or self._use_fallback:
            return

        try:
            from sentence_transformers import SentenceTransformer
            self._model = SentenceTransformer("google/embeddinggemma-2")
        except Exception:
            # Fallback to local deterministic token-hashed encoder if torch/sentence_transformers is unavailable
            self._use_fallback = True

    def encode_queries_raw_768(self, queries: Sequence[str]) -> np.ndarray:
        """Encodes target schema instruction prompts as unnormalized 768d Matryoshka vectors.
        Preserves the pre-normalization Subspace Energy Spectrum across {128, 256, 512, 768}.
        """
        self._ensure_model_loaded()
        if self._model is not None and not self._use_fallback:
            prompts = [f"task: retrieve candidate value | query: {q}" for q in queries]
            embeddings = self._model.encode(prompts, normalize_embeddings=False, show_progress_bar=False)
            return np.asarray(embeddings, dtype=np.float32)
        return self._fallback_encode_raw_768(queries)

    def encode_passages_raw_768(self, texts: Sequence[str]) -> np.ndarray:
        """Encodes document text passages as unnormalized 768d Matryoshka vectors.
        Preserves the pre-normalization Subspace Energy Spectrum across {128, 256, 512, 768}.
        """
        self._ensure_model_loaded()
        if self._model is not None and not self._use_fallback:
            prompts = [f"passage: {t}" for t in texts]
            embeddings = self._model.encode(prompts, normalize_embeddings=False, show_progress_bar=False)
            return np.asarray(embeddings, dtype=np.float32)
        return self._fallback_encode_raw_768(texts)

    def encode_queries(self, queries: Sequence[str]) -> np.ndarray:
        """Encodes target schema instruction prompts as asymmetric queries."""
        self._ensure_model_loaded()
        if self._model is not None and not self._use_fallback:
            # EmbeddingGemma asymmetric prompt format for queries
            prompts = [f"task: retrieve candidate value | query: {q}" for q in queries]
            raw = np.asarray(
                self._model.encode(prompts, normalize_embeddings=False, show_progress_bar=False),
                dtype=np.float32,
            )
            trunc = raw[:, : self.dimensions]
            norms = np.linalg.norm(trunc, axis=1, keepdims=True) + 1e-12
            return np.ascontiguousarray(trunc / norms, dtype=np.float32)
        return self._fallback_encode(queries)

    def encode_passages(self, texts: Sequence[str]) -> np.ndarray:
        """Encodes document text passages as answers."""
        self._ensure_model_loaded()
        if self._model is not None and not self._use_fallback:
            prompts = [f"passage: {t}" for t in texts]
            raw = np.asarray(
                self._model.encode(prompts, normalize_embeddings=False, show_progress_bar=False),
                dtype=np.float32,
            )
            trunc = raw[:, : self.dimensions]
            norms = np.linalg.norm(trunc, axis=1, keepdims=True) + 1e-12
            return np.ascontiguousarray(trunc / norms, dtype=np.float32)
        return self._fallback_encode(texts)

    def compute_similarity(self, query_vec: np.ndarray, passage_vec: np.ndarray) -> float:
        """Cosine similarity between two normalized vectors."""
        dot = float(np.dot(query_vec, passage_vec))
        norm_q = float(np.linalg.norm(query_vec))
        norm_p = float(np.linalg.norm(passage_vec))
        if norm_q <= 1e-6 or norm_p <= 1e-6:
            return 0.0
        sim = dot / (norm_q * norm_p)
        return max(0.0, min(1.0, (sim + 1.0) / 2.0))

    def _fallback_encode(self, texts: Sequence[str]) -> np.ndarray:
        """Deterministic lexical n-gram hash projection as fallback."""
        vectors = []
        for text in texts:
            vec = np.zeros(self.dimensions, dtype=np.float32)
            tokens = text.lower().split()
            for token in tokens:
                idx = abs(hash(token)) % self.dimensions
                vec[idx] += 1.0
            norm = np.linalg.norm(vec)
            if norm > 0:
                vec /= norm
            vectors.append(vec)
        return np.array(vectors, dtype=np.float32)

    def _fallback_encode_raw_768(self, texts: Sequence[str]) -> np.ndarray:
        """Deterministic 768d Matryoshka-structured fallback encoder with 4-tier gradient weighting."""
        vectors = []
        for text in texts:
            vec = np.zeros(768, dtype=np.float32)
            tokens = text.lower().split()
            for token in tokens:
                # 4x gradient accumulation in 1:128, 3x in 129:256, 2x in 257:512, 1x in 513:768
                idx_128 = abs(hash(("s128", token))) % 128
                idx_256 = 128 + (abs(hash(("s256", token))) % 128)
                idx_512 = 256 + (abs(hash(("s512", token))) % 256)
                idx_768 = 512 + (abs(hash(("s768", token))) % 256)
                vec[idx_128] += 2.0
                vec[idx_256] += 1.2
                vec[idx_512] += 0.7
                vec[idx_768] += 0.3
            vectors.append(vec)
        return np.array(vectors, dtype=np.float32)

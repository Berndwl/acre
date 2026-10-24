"""Frozen embedding providers for schema matching.
"""

from __future__ import annotations

import hashlib
import math
import os
from pathlib import Path
from typing import Dict, List, Optional, Protocol, Sequence


DEFAULT_EMBEDDING_GEMMA_PATH = Path(
    "C:/Users/bernd/.cache/huggingface/hub/models--google--embeddinggemma-2/snapshots/914f7f89142e33e77833254d9c9b90c3cef7303b"
)


class FrozenEmbeddingModel(Protocol):
    model_name: str
    dimension: int

    def embed(self, texts: Sequence[str]) -> List[List[float]]: ...


def normalize_vector(vec: Sequence[float]) -> List[float]:
    norm = math.sqrt(sum(x * x for x in vec))
    if norm < 1e-12:
        return [0.0] * len(vec)
    return [float(x / norm) for x in vec]


def cosine_similarity(v1: Sequence[float], v2: Sequence[float]) -> float:
    dot = sum(a * b for a, b in zip(v1, v2))
    norm1 = math.sqrt(sum(a * a for a in v1))
    norm2 = math.sqrt(sum(b * b for b in v2))
    if norm1 < 1e-12 or norm2 < 1e-12:
        return 0.0
    val = dot / (norm1 * norm2)
    return float(max(0.0, min(1.0, (val + 1.0) / 2.0)))  # Scaled to [0, 1]


class DeterministicFallbackEmbeddingModel:
    """Lightweight, deterministic semantic feature-hashing embedder.
    
    Used for unit testing, smoke tests, and fast offline evaluation.
    """
    def __init__(self, dimension: int = 256) -> None:
        self.model_name = "deterministic_feature_hasher_256"
        self.dimension = dimension
        self._cache: Dict[str, List[float]] = {}

    def embed(self, texts: Sequence[str]) -> List[List[float]]:
        results = []
        for text in texts:
            if text in self._cache:
                results.append(self._cache[text])
                continue

            # Deterministic feature hashing over character tri-grams and word tokens
            vec = [0.0] * self.dimension
            tokens = text.lower().split()
            for token in tokens:
                # Word hash
                h_word = int(hashlib.sha256(token.encode("utf-8")).hexdigest(), 16)
                idx = h_word % self.dimension
                vec[idx] += 1.0

                # 3-gram hashes
                padded = f"^{token}$"
                for i in range(max(1, len(padded) - 2)):
                    gram = padded[i:i + 3]
                    h_gram = int(hashlib.md5(gram.encode("utf-8")).hexdigest(), 16)
                    idx_gram = h_gram % self.dimension
                    vec[idx_gram] += 0.5

            normed = normalize_vector(vec)
            self._cache[text] = normed
            results.append(normed)
        return results


class EmbeddingGemmaFrozenProvider:
    """Frozen embedding provider wrapping Google EmbeddingGemma 2 via SentenceTransformers."""

    def __init__(
        self,
        model_path: Optional[str] = None,
        device: Optional[str] = None,
    ) -> None:
        path = Path(model_path) if model_path else DEFAULT_EMBEDDING_GEMMA_PATH
        self.model_path = path
        self.model_name = f"google/embeddinggemma-2:{path.name[:8]}"
        self._cache: Dict[str, List[float]] = {}

        if not path.exists():
            raise FileNotFoundError(f"Model path does not exist: {path}")

        import torch
        from sentence_transformers import SentenceTransformer

        if device is None:
            device = "cuda" if torch.cuda.is_available() else "cpu"
        self.device = device

        self.model = SentenceTransformer(str(path), device=device)
        self.model.eval()
        for p in self.model.parameters():
            p.requires_grad = False
        
        self.dimension = self.model.get_sentence_embedding_dimension() or 256

    def embed(self, texts: Sequence[str]) -> List[List[float]]:
        uncached = [t for t in texts if t not in self._cache]
        if uncached:
            embeddings = self.model.encode(
                uncached,
                batch_size=32,
                show_progress_bar=False,
                convert_to_numpy=True,
                normalize_embeddings=True,
            )
            for t, emb in zip(uncached, embeddings):
                self._cache[t] = [float(x) for x in emb]

        return [self._cache[t] for t in texts]


def get_embedding_provider(
    force_fallback: bool = False,
    model_path: Optional[str] = None,
    device: Optional[str] = None,
) -> FrozenEmbeddingModel:
    """Factory for embedding model with safe fallback."""
    if force_fallback:
        return DeterministicFallbackEmbeddingModel()
    
    path = Path(model_path) if model_path else DEFAULT_EMBEDDING_GEMMA_PATH
    if path.exists():
        try:
            return EmbeddingGemmaFrozenProvider(model_path=str(path), device=device)
        except Exception:
            return DeterministicFallbackEmbeddingModel()
    return DeterministicFallbackEmbeddingModel()

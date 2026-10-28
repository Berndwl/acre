"""Frozen embedding providers for schema matching with explicit cold/warm cache tracking.
"""

from __future__ import annotations

import hashlib
import math
from pathlib import Path
import time
from typing import Dict, List, Optional, Protocol, Sequence, Tuple


DEFAULT_EMBEDDING_GEMMA_PATH = Path(
    "C:/Users/bernd/.cache/huggingface/hub/models--google--embeddinggemma-2/snapshots/914f7f89142e33e77833254d9c9b90c3cef7303b"
)


class FrozenEmbeddingModel(Protocol):
    model_name: str
    dimension: int

    def embed(self, texts: Sequence[str]) -> Tuple[List[List[float]], float]: ...
    def clear_cache(self) -> None: ...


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
    return float(max(0.0, min(1.0, (val + 1.0) / 2.0)))


class DeterministicFallbackEmbeddingModel:
    """Lightweight, deterministic feature-hashing embedder for fast offline evaluation."""

    def __init__(self, dimension: int = 256) -> None:
        self.model_name = "deterministic_feature_hasher_256"
        self.dimension = dimension
        self._cache: Dict[str, List[float]] = {}

    def clear_cache(self) -> None:
        self._cache.clear()

    def embed(self, texts: Sequence[str]) -> Tuple[List[List[float]], float]:
        t0 = time.perf_counter()
        results = []
        for text in texts:
            if text in self._cache:
                results.append(self._cache[text])
                continue

            vec = [0.0] * self.dimension
            tokens = text.lower().split()
            for token in tokens:
                h_word = int(hashlib.sha256(token.encode("utf-8")).hexdigest(), 16)
                vec[h_word % self.dimension] += 1.0

                padded = f"^{token}$"
                for i in range(max(1, len(padded) - 2)):
                    gram = padded[i:i + 3]
                    h_gram = int(hashlib.md5(gram.encode("utf-8")).hexdigest(), 16)
                    vec[h_gram % self.dimension] += 0.5

            normed = normalize_vector(vec)
            self._cache[text] = normed
            results.append(normed)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        return results, elapsed_ms


class EmbeddingGemmaFrozenProvider:
    """Frozen embedding provider wrapping Google EmbeddingGemma 2."""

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
        self.dimension = getattr(self.model, "get_embedding_dimension", lambda: 256)() or 256

    def clear_cache(self) -> None:
        self._cache.clear()

    def embed(self, texts: Sequence[str]) -> Tuple[List[List[float]], float]:
        t0 = time.perf_counter()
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

        results = [self._cache[t] for t in texts]
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        return results, elapsed_ms


def get_embedding_provider(
    force_fallback: bool = False,
    model_path: Optional[str] = None,
    device: Optional[str] = None,
) -> FrozenEmbeddingModel:
    if force_fallback:
        return DeterministicFallbackEmbeddingModel()
    path = Path(model_path) if model_path else DEFAULT_EMBEDDING_GEMMA_PATH
    if path.exists():
        try:
            return EmbeddingGemmaFrozenProvider(model_path=str(path), device=device)
        except Exception:
            return DeterministicFallbackEmbeddingModel()
    return DeterministicFallbackEmbeddingModel()

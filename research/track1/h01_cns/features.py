"""Feature extractor caching role-aware EmbeddingGemma 2 vectors."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Dict, List, Optional, Sequence

import numpy as np


class FeatureExtractor:
    def __init__(self, cache_dir: Optional[str] = None, dimensions: int = 256):
        self.dimensions = dimensions
        if cache_dir:
            self.cache_dir = Path(cache_dir)
        else:
            self.cache_dir = Path(".cache/research-track1/h01_cns/embeddings")
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self._provider = None

    def _get_provider(self):
        if self._provider is None:
            from src.acre.developer_platform.embeddings import EmbeddingGemma2Embeddings
            self._provider = EmbeddingGemma2Embeddings(
                dimensions=self.dimensions,
                local_files_only=True,
                device=os.getenv("ACRE_DECISION_DEVICE", "auto"),
            )
        return self._provider

    def _hash_key(self, text: str, role: str) -> str:
        content = f"{role}:{self.dimensions}:{text}"
        return hashlib.sha256(content.encode("utf-8")).hexdigest()

    def embed_queries(self, queries: Sequence[str]) -> np.ndarray:
        """Embed queries with role QUERY, using persistent disk cache."""
        provider = None
        results: List[List[float]] = []
        missing_indices: List[int] = []
        missing_texts: List[str] = []

        for idx, text in enumerate(queries):
            key = self._hash_key(text, "QUERY")
            cache_file = self.cache_dir / f"{key}.json"
            if cache_file.exists():
                with open(cache_file, "r", encoding="utf-8") as f:
                    results.append(json.load(f))
            else:
                results.append([])
                missing_indices.append(idx)
                missing_texts.append(text)

        if missing_texts:
            provider = self._get_provider()
            vectors = provider.embed(missing_texts, role="QUERY")
            for idx, text, vec in zip(missing_indices, missing_texts, vectors):
                key = self._hash_key(text, "QUERY")
                cache_file = self.cache_dir / f"{key}.json"
                with open(cache_file, "w", encoding="utf-8") as f:
                    json.dump(vec, f)
                results[idx] = vec

        return np.array(results, dtype=np.float32)

    def embed_candidates(self, candidate_texts: Dict[str, str]) -> Dict[str, np.ndarray]:
        """Embed candidate descriptions with role DOCUMENT."""
        ids = list(candidate_texts.keys())
        texts = [candidate_texts[cid] for cid in ids]
        provider = None
        results: Dict[str, np.ndarray] = {}
        missing_ids: List[str] = []
        missing_texts: List[str] = []

        for cid, text in zip(ids, texts):
            key = self._hash_key(text, "DOCUMENT")
            cache_file = self.cache_dir / f"{key}.json"
            if cache_file.exists():
                with open(cache_file, "r", encoding="utf-8") as f:
                    results[cid] = np.array(json.load(f), dtype=np.float32)
            else:
                missing_ids.append(cid)
                missing_texts.append(text)

        if missing_texts:
            provider = self._get_provider()
            vectors = provider.embed(missing_texts, role="DOCUMENT")
            for cid, text, vec in zip(missing_ids, missing_texts, vectors):
                key = self._hash_key(text, "DOCUMENT")
                cache_file = self.cache_dir / f"{key}.json"
                with open(cache_file, "w", encoding="utf-8") as f:
                    json.dump(vec, f)
                results[cid] = np.array(vec, dtype=np.float32)

        return results

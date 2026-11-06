"""Role-aware embedding providers for bounded capability retrieval.

Embedding providers rank already eligible capabilities. They never authorize,
select, execute, or verify a capability.
"""

from __future__ import annotations

import hashlib
import inspect
import json
import math
import os
from threading import RLock
from typing import Any, List, Optional, Protocol, Sequence
from urllib.request import Request, urlopen


EMBEDDING_ROLES = {"QUERY", "DOCUMENT", "GENERIC"}


class EmbeddingProvider(Protocol):
    model: str
    cache_namespace: str

    def embed(self, texts: Sequence[str], *, role: str = "GENERIC") -> List[List[float]]: ...


def provider_namespace(provider: Any) -> str:
    """Return a stable, non-secret namespace for all provider-dependent caches."""
    explicit = getattr(provider, "cache_namespace", None)
    if explicit:
        return str(explicit)
    model = str(getattr(provider, "model", getattr(provider, "model_id", type(provider).__name__)))
    return f"{type(provider).__module__}.{type(provider).__qualname__}:{model}"


def embed_with_role(provider: Any, texts: Sequence[str], role: str) -> List[List[float]]:
    """Call a role-aware provider while retaining old test/provider compatibility."""
    normalized_role = str(role).upper()
    if normalized_role not in EMBEDDING_ROLES:
        raise ValueError(f"Unsupported embedding role {role!r}")
    method = provider.embed
    try:
        parameters = inspect.signature(method).parameters.values()
        role_aware = any(item.name == "role" or item.kind == inspect.Parameter.VAR_KEYWORD for item in parameters)
    except (TypeError, ValueError):
        role_aware = False
    vectors = method(texts, role=normalized_role) if role_aware else method(texts)
    return validate_vectors(vectors, expected_count=len(texts))


def validate_vectors(vectors: Sequence[Sequence[float]], *, expected_count: int) -> List[List[float]]:
    rows = [list(map(float, vector)) for vector in vectors]
    if len(rows) != expected_count:
        raise RuntimeError("Embedding provider returned an incomplete batch")
    dimensions = {len(row) for row in rows}
    if expected_count and (not dimensions or 0 in dimensions or len(dimensions) != 1):
        raise RuntimeError("Embedding provider returned inconsistent dimensions")
    if any(not math.isfinite(value) for row in rows for value in row):
        raise RuntimeError("Embedding provider returned a non-finite value")
    return rows


class OpenAICompatibleEmbeddings:
    """OpenAI-compatible embedding client with optional role prefixes.

    Prefixes are configuration, not model-name heuristics. Providers that expose
    native query/document prompts should use a dedicated adapter instead.
    """

    def __init__(self, base_url: Optional[str] = None, model: Optional[str] = None, timeout: float = 30.0,
                 query_prefix: Optional[str] = None, document_prefix: Optional[str] = None) -> None:
        self.base_url = (base_url or os.getenv("ACRE_EMBEDDINGS_BASE_URL") or "http://127.0.0.1:1234/v1").rstrip("/")
        self.model = model or os.getenv("ACRE_EMBEDDINGS_MODEL") or "text-embedding-nomic-embed-text-v1.5"
        self.timeout = timeout
        self.query_prefix = query_prefix if query_prefix is not None else os.getenv("ACRE_EMBEDDINGS_QUERY_PREFIX", "")
        self.document_prefix = document_prefix if document_prefix is not None else os.getenv("ACRE_EMBEDDINGS_DOCUMENT_PREFIX", "")
        endpoint_hash = hashlib.sha256(self.base_url.encode("utf-8")).hexdigest()[:12]
        prefix_hash = hashlib.sha256(f"{self.query_prefix}\0{self.document_prefix}".encode("utf-8")).hexdigest()[:12]
        self.cache_namespace = f"openai-compatible:{endpoint_hash}:{self.model}:{prefix_hash}"

    def _prepare(self, texts: Sequence[str], role: str) -> List[str]:
        prefix = self.query_prefix if role == "QUERY" else self.document_prefix if role == "DOCUMENT" else ""
        return [prefix + text for text in texts]

    def embed(self, texts: Sequence[str], *, role: str = "GENERIC") -> List[List[float]]:
        normalized_role = str(role).upper()
        if normalized_role not in EMBEDDING_ROLES:
            raise ValueError(f"Unsupported embedding role {role!r}")
        prepared = self._prepare(texts, normalized_role)
        result: List[List[float]] = []
        for offset in range(0, len(prepared), 64):
            batch = prepared[offset:offset + 64]
            request = Request(
                self.base_url + "/embeddings",
                data=json.dumps({"model": self.model, "input": batch}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urlopen(request, timeout=self.timeout) as response:
                body = json.loads(response.read())
            rows = sorted(body.get("data", []), key=lambda row: row.get("index", 0))
            if len(rows) != len(batch):
                raise RuntimeError("Embedding provider returned an incomplete batch")
            result.extend(row["embedding"] for row in rows)
        return validate_vectors(result, expected_count=len(prepared))


class EmbeddingGemma2Embeddings:
    """Lazy SentenceTransformers adapter for ``google/embeddinggemma-2``.

    The adapter uses the model's native SearchQuery and Document prompts,
    truncates Matryoshka vectors when requested, and normalizes after truncation.
    FP16 is deliberately rejected because the model card requires BF16 or FP32.
    """

    SUPPORTED_DIMENSIONS = {128, 256, 512, 768}

    def __init__(self, model: Optional[str] = None, *, dimensions: int = 256, device: str = "auto",
                 precision: str = "auto", batch_size: int = 16, revision: Optional[str] = None,
                 local_files_only: bool = False, text_only: bool = False) -> None:
        if dimensions not in self.SUPPORTED_DIMENSIONS:
            raise ValueError("EmbeddingGemma 2 dimensions must be one of 128, 256, 512 or 768")
        precision = precision.lower().replace("torch.", "")
        if precision in {"fp16", "float16", "half"}:
            raise ValueError("EmbeddingGemma 2 does not support safe FP16 embeddings; use BF16, FP32 or auto")
        if precision not in {"auto", "bf16", "bfloat16", "fp32", "float32"}:
            raise ValueError("precision must be auto, bf16 or fp32")
        self.model = model or os.getenv("ACRE_EMBEDDINGS_MODEL") or "google/embeddinggemma-2"
        self.dimensions = dimensions
        self.device = device
        self.precision = precision
        self.batch_size = batch_size
        self.revision = revision
        self.local_files_only = local_files_only
        self.text_only = text_only
        self.cache_namespace = (
            f"sentence-transformers:{self.model}:{revision or 'default'}:{dimensions}:{device}:{precision}"
            + (":text-only" if text_only else "")
        )
        self._model: Any = None
        self._resolved_device: Optional[str] = None
        self._resolved_precision: Optional[str] = None
        self._load_lock = RLock()
        self._inference_lock = RLock()

    def _load(self) -> None:
        if self._model is not None:
            return
        with self._load_lock:
            if self._model is not None:
                return
            try:
                import torch
                from sentence_transformers import SentenceTransformer
            except ImportError as exc:
                raise RuntimeError(
                    "EmbeddingGemma 2 requires the optional requirements-embeddinggemma2.txt environment"
                ) from exc
            device = self.device
            if device == "auto":
                device = "cuda" if torch.cuda.is_available() else "cpu"
            if self.precision == "auto":
                use_bf16 = device.startswith("cuda") and bool(getattr(torch.cuda, "is_bf16_supported", lambda: False)())
                precision = "bfloat16" if use_bf16 else "float32"
            else:
                precision = "bfloat16" if self.precision in {"bf16", "bfloat16"} else "float32"
            dtype = torch.bfloat16 if precision == "bfloat16" else torch.float32
            kwargs: dict[str, Any] = {
                "device": device,
                "model_kwargs": {"torch_dtype": dtype},
                "local_files_only": self.local_files_only,
            }
            if self.revision:
                kwargs["revision"] = self.revision
            if self.text_only:
                kwargs["config_kwargs"] = {"vision_config": None, "audio_config": None}
            self._model = SentenceTransformer(self.model, **kwargs)
            self._resolved_device = device
            self._resolved_precision = precision

    @staticmethod
    def _normalize(vector: Sequence[float], dimensions: int) -> List[float]:
        row = [float(value) for value in vector[:dimensions]]
        norm = math.sqrt(sum(value * value for value in row))
        if not norm or not math.isfinite(norm):
            raise RuntimeError("EmbeddingGemma 2 returned an invalid vector norm")
        normalized = [value / norm for value in row]
        if any(not math.isfinite(value) for value in normalized):
            raise RuntimeError("EmbeddingGemma 2 returned a non-finite vector")
        return normalized

    def embed(self, texts: Sequence[str], *, role: str = "GENERIC") -> List[List[float]]:
        normalized_role = str(role).upper()
        if normalized_role not in EMBEDDING_ROLES:
            raise ValueError(f"Unsupported embedding role {role!r}")
        if not texts:
            return []
        self._load()
        prompt_name = "SearchQuery" if normalized_role == "QUERY" else "Document" if normalized_role == "DOCUMENT" else None
        kwargs: dict[str, Any] = {
            "batch_size": self.batch_size,
            "convert_to_numpy": True,
            "normalize_embeddings": False,
            "show_progress_bar": False,
        }
        if prompt_name:
            kwargs["prompt_name"] = prompt_name
        with self._inference_lock:
            vectors = self._model.encode(list(texts), **kwargs)
        rows = vectors.tolist() if hasattr(vectors, "tolist") else list(vectors)
        normalized = [self._normalize(row, self.dimensions) for row in rows]
        return validate_vectors(normalized, expected_count=len(texts))

    def embed_images(self, images: Sequence[Any]) -> List[List[float]]:
        """Embed image paths or PIL images without a text prefix, as the model card prescribes."""
        if self.text_only:
            raise RuntimeError("This provider was loaded text-only; create it with text_only=False for images")
        if not images:
            return []
        self._load()
        kwargs: dict[str, Any] = {
            "batch_size": self.batch_size,
            "convert_to_numpy": True,
            "normalize_embeddings": False,
            "show_progress_bar": False,
        }
        with self._inference_lock:
            vectors = self._model.encode([{"image": image} for image in images], **kwargs)
        rows = vectors.tolist() if hasattr(vectors, "tolist") else list(vectors)
        normalized = [self._normalize(row, self.dimensions) for row in rows]
        return validate_vectors(normalized, expected_count=len(images))


def build_embedding_provider_from_env() -> EmbeddingProvider:
    provider = os.getenv("ACRE_EMBEDDINGS_PROVIDER", "OPENAI_COMPATIBLE").strip().upper().replace("-", "_")
    if provider in {"OPENAI", "OPENAI_COMPATIBLE"}:
        return OpenAICompatibleEmbeddings()
    if provider in {"EMBEDDINGGEMMA2", "EMBEDDING_GEMMA_2", "SENTENCE_TRANSFORMERS"}:
        return EmbeddingGemma2Embeddings(
            dimensions=int(os.getenv("ACRE_EMBEDDINGS_DIMENSIONS", "256")),
            device=os.getenv("ACRE_EMBEDDINGS_DEVICE", "auto"),
            precision=os.getenv("ACRE_EMBEDDINGS_PRECISION", "auto"),
            batch_size=int(os.getenv("ACRE_EMBEDDINGS_BATCH_SIZE", "16")),
            revision=os.getenv("ACRE_EMBEDDINGS_REVISION") or None,
            local_files_only=os.getenv("ACRE_EMBEDDINGS_LOCAL_FILES_ONLY", "0").lower() in {"1", "true", "yes"},
        )
    raise ValueError(f"Unsupported ACRE_EMBEDDINGS_PROVIDER {provider!r}")

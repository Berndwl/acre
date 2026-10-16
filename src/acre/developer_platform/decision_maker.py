"""Bounded semantic decisions backed by server-owned semantic providers.

The model may score only caller-supplied identifiers. ACRE remains responsible
for eligibility, authorization, execution, observation, and verification.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
from collections import OrderedDict
from dataclasses import dataclass, field
from pathlib import Path
from threading import RLock
from typing import Any, Callable, Dict, List, Mapping, Optional, Protocol, Sequence


@dataclass(frozen=True)
class DecisionCandidate:
    id: str
    description: str


@dataclass(frozen=True)
class DecisionRequest:
    context: str
    instructions: str = "Select the candidate whose description best satisfies the request."
    normalize_prior: bool = True


@dataclass(frozen=True)
class DecisionResult:
    selected_id: str
    confidence: float
    probabilities: Dict[str, float]
    prediction_set: List[str] = field(default_factory=list)
    provider: str = ""
    confidence_kind: str = "MODEL_PROBABILITY"


class BoundedDecisionProvider(Protocol):
    provider_id: str

    def choose(self, request: DecisionRequest, candidates: Sequence[DecisionCandidate]) -> DecisionResult: ...


class EmbeddingGemma2ChoiceProvider:
    """Bounded local choice provider using role-aware EmbeddingGemma 2 vectors.

    This is the native Python-server option. It ranks only caller-supplied
    choices and exposes normalized similarity probabilities; it is distinct
    from MediaPipe's Web Decision Maker task.
    """

    def __init__(self, embeddings: Any = None, *, ambiguity_margin: float = 0.05,
                 temperature: float = 0.1, max_cached_candidates: int = 512) -> None:
        if ambiguity_margin < 0:
            raise ValueError("ambiguity_margin must be non-negative")
        if temperature <= 0:
            raise ValueError("temperature must be positive")
        if max_cached_candidates < 1:
            raise ValueError("max_cached_candidates must be positive")
        if embeddings is None:
            from .embeddings import EmbeddingGemma2Embeddings
            embeddings = EmbeddingGemma2Embeddings(
                dimensions=int(os.getenv("ACRE_DECISION_DIMENSIONS", os.getenv("ACRE_EMBEDDINGS_DIMENSIONS", "256"))),
                device=os.getenv("ACRE_DECISION_DEVICE", os.getenv("ACRE_EMBEDDINGS_DEVICE", "auto")),
                precision=os.getenv("ACRE_DECISION_PRECISION", os.getenv("ACRE_EMBEDDINGS_PRECISION", "auto")),
                batch_size=int(os.getenv("ACRE_DECISION_BATCH_SIZE", os.getenv("ACRE_EMBEDDINGS_BATCH_SIZE", "16"))),
                revision=os.getenv("ACRE_DECISION_REVISION") or os.getenv("ACRE_EMBEDDINGS_REVISION") or None,
                local_files_only=os.getenv("ACRE_DECISION_LOCAL_FILES_ONLY", os.getenv("ACRE_EMBEDDINGS_LOCAL_FILES_ONLY", "0")).lower() in {"1", "true", "yes"},
            )
        self.embeddings = embeddings
        self.ambiguity_margin = ambiguity_margin
        self.temperature = temperature
        self.max_cached_candidates = max_cached_candidates
        self._candidate_vectors: OrderedDict[str, List[float]] = OrderedDict()
        self._cache_lock = RLock()
        model = str(getattr(embeddings, "model", "google/embeddinggemma-2"))
        dimensions = str(getattr(embeddings, "dimensions", "native"))
        self.provider_id = f"embeddinggemma2-choice:{model}:{dimensions}d"

    @staticmethod
    def _dot(left: Sequence[float], right: Sequence[float]) -> float:
        if len(left) != len(right) or not left:
            raise RuntimeError("Decision embeddings returned inconsistent dimensions")
        value = sum(float(a) * float(b) for a, b in zip(left, right))
        if not math.isfinite(value):
            raise RuntimeError("Decision embeddings returned a non-finite similarity")
        return value

    def choose(self, request: DecisionRequest, candidates: Sequence[DecisionCandidate]) -> DecisionResult:
        if not request.context.strip():
            raise ValueError("decision context must not be empty")
        ids = [item.id for item in candidates]
        if len(ids) < 2 or len(ids) != len(set(ids)):
            raise ValueError("bounded decisions require at least two unique candidates")
        if any(not item.id or not item.description.strip() for item in candidates):
            raise ValueError("decision candidates require non-empty IDs and descriptions")
        from .embeddings import embed_with_role
        query = f"{request.instructions}\n{request.context}"
        query_vector = embed_with_role(self.embeddings, [query], "QUERY")[0]
        descriptions = list(dict.fromkeys(item.description for item in candidates))
        with self._cache_lock:
            missing = [text for text in descriptions if text not in self._candidate_vectors]
        if missing:
            vectors = embed_with_role(self.embeddings, missing, "DOCUMENT")
            with self._cache_lock:
                for text, vector in zip(missing, vectors):
                    self._candidate_vectors[text] = list(vector)
                    self._candidate_vectors.move_to_end(text)
                while len(self._candidate_vectors) > self.max_cached_candidates:
                    self._candidate_vectors.popitem(last=False)
        with self._cache_lock:
            candidate_vectors = []
            for item in candidates:
                vector = list(self._candidate_vectors[item.description])
                self._candidate_vectors.move_to_end(item.description)
                candidate_vectors.append(vector)
        similarities = {item.id:self._dot(query_vector, vector) for item, vector in zip(candidates, candidate_vectors)}
        maximum = max(similarities.values())
        weights = {key:math.exp((value - maximum) / self.temperature) for key, value in similarities.items()}
        total = sum(weights.values())
        probabilities = {key:value / total for key, value in weights.items()}
        ordered = sorted(ids, key=lambda item: (-similarities[item], item))
        selected = ordered[0]
        prediction_set = [item for item in ordered if similarities[selected] - similarities[item] <= self.ambiguity_margin]
        return DecisionResult(
            selected, probabilities[selected], probabilities, prediction_set,
            self.provider_id, "NORMALIZED_SIMILARITY",
        )


def _read(value: Any, name: str, default: Any = None) -> Any:
    if isinstance(value, Mapping):
        return value.get(name, default)
    return getattr(value, name, default)


class MediaPipeEmbeddingGemma2DecisionProvider:
    """Lazy local Decision Maker provider using an EmbeddingGemma 2 LiteRT asset."""

    def __init__(self, model_asset_path: str | os.PathLike[str], *, max_num_tokens: int = 512,
                 max_cached_questions: int = 128,
                 maker_factory: Optional[Callable[[str, int], tuple[Any, Any]]] = None) -> None:
        self.model_asset_path = str(model_asset_path)
        self.max_num_tokens = max_num_tokens
        self.max_cached_questions = max_cached_questions
        self.provider_id = f"mediapipe-decision:embeddinggemma2:{Path(self.model_asset_path).name}"
        self._maker_factory = maker_factory or self._default_maker_factory
        self._maker: Any = None
        self._decision_api: Any = None
        self._questions: OrderedDict[str, Any] = OrderedDict()
        self._lock = RLock()

    @staticmethod
    def _default_maker_factory(model_asset_path: str, max_num_tokens: int) -> tuple[Any, Any]:
        path = Path(model_asset_path)
        if not path.is_file():
            raise FileNotFoundError(
                f"EmbeddingGemma 2 Decision Maker asset not found: {model_asset_path}. "
                "Set ACRE_DECISION_MODEL_PATH to embeddinggemma-2-270m-it.litertlm."
            )
        try:
            from mediapipe.tasks.python.core import base_options
            from mediapipe.tasks.python.decision import decision_maker
        except ImportError as exc:
            raise RuntimeError(
                "MediaPipe Decision Maker requires the optional requirements-embeddinggemma2.txt environment"
            ) from exc
        options = decision_maker.DecisionMakerOptions(
            base_options=base_options.BaseOptions(model_asset_path=str(path)),
            max_num_tokens=max_num_tokens,
        )
        return decision_maker.DecisionMaker.create_from_options(options), decision_maker

    def _ensure_maker(self) -> None:
        if self._maker is not None:
            return
        maker, api = self._maker_factory(self.model_asset_path, self.max_num_tokens)
        self._maker, self._decision_api = maker, api

    @staticmethod
    def _question_key(request: DecisionRequest, candidates: Sequence[DecisionCandidate]) -> str:
        payload = {
            "instructions": request.instructions,
            "normalize_prior": request.normalize_prior,
            "candidates": [(item.id, item.description) for item in candidates],
        }
        return hashlib.sha256(json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")).hexdigest()

    def _question(self, request: DecisionRequest, candidates: Sequence[DecisionCandidate]) -> Any:
        key = self._question_key(request, candidates)
        question = self._questions.get(key)
        if question is not None:
            self._questions.move_to_end(key)
            return question
        question = self._decision_api.ChoiceQuestion(
            instructions=request.instructions,
            criteria={item.id: item.description for item in candidates},
            normalize_prior=request.normalize_prior,
        )
        self._maker.prewarm_choice(question)
        self._questions[key] = question
        while len(self._questions) > self.max_cached_questions:
            self._questions.popitem(last=False)
        return question

    @staticmethod
    def _probabilities(raw: Any, candidate_ids: Sequence[str]) -> Dict[str, float]:
        if isinstance(raw, Mapping):
            probabilities = {str(key): float(value) for key, value in raw.items()}
        else:
            probabilities = {}
            for index, item in enumerate(raw or []):
                key = _read(item, "key", _read(item, "label", candidate_ids[index] if index < len(candidate_ids) else None))
                value = _read(item, "probability", _read(item, "score", None))
                if key is not None and value is not None:
                    probabilities[str(key)] = float(value)
        return {candidate_id: probabilities.get(candidate_id, 0.0) for candidate_id in candidate_ids}

    def choose(self, request: DecisionRequest, candidates: Sequence[DecisionCandidate]) -> DecisionResult:
        if not request.context.strip():
            raise ValueError("decision context must not be empty")
        candidate_ids = [item.id for item in candidates]
        if len(candidate_ids) < 2:
            raise ValueError("bounded decisions require at least two candidates")
        if len(candidate_ids) != len(set(candidate_ids)) or any(not item.id or not item.description.strip() for item in candidates):
            raise ValueError("decision candidates require unique non-empty IDs and descriptions")
        with self._lock:
            self._ensure_maker()
            question = self._question(request, candidates)
            raw = self._maker.evaluate_choice(request.context, question)
        selected_id = str(_read(raw, "selected_key", ""))
        if selected_id not in set(candidate_ids):
            raise RuntimeError("Decision Maker returned an out-of-scope candidate ID")
        probabilities = self._probabilities(_read(raw, "probabilities", {}), candidate_ids)
        confidence = float(_read(raw, "confidence", probabilities.get(selected_id, 0.0)))
        prediction_set = [str(item) for item in (_read(raw, "prediction_set", []) or [])]
        if any(item not in set(candidate_ids) for item in prediction_set):
            raise RuntimeError("Decision Maker returned an out-of-scope prediction set")
        return DecisionResult(
            selected_id, confidence, probabilities, prediction_set,
            self.provider_id, "MODEL_PROBABILITY",
        )

    def close(self) -> None:
        with self._lock:
            if self._maker is not None and hasattr(self._maker, "close"):
                self._maker.close()
            self._maker = None
            self._decision_api = None
            self._questions.clear()


class MediaPipeDecisionMakerReranker:
    """Capability reranker that preserves the bounded reranker contract.

    The historical class name remains part of the internal compatibility
    surface; the provider can be any bounded decision provider.
    """

    def __init__(self, provider: BoundedDecisionProvider,
                 instructions: Optional[str] = None) -> None:
        self.provider = provider
        self.instructions = instructions or os.getenv(
            "ACRE_DECISION_INSTRUCTIONS",
            "Select the capability whose description best satisfies the request.",
        )
        self.model_id = provider.provider_id

    def rerank(self, query: str, candidates: Sequence[Dict[str, str]], limit: int) -> List[Dict[str, Any]]:
        choices = [DecisionCandidate(str(row["capability_id"]), str(row["text"])) for row in candidates]
        result = self.provider.choose(DecisionRequest(query, self.instructions), choices)
        ordered = sorted(choices, key=lambda item: (-result.probabilities.get(item.id, 0.0), item.id))
        return [
            {
                "capability_id": item.id,
                "raw_score": float(result.probabilities.get(item.id, 0.0)),
                "rank": rank,
                "decision_confidence": result.confidence if item.id == result.selected_id else None,
                "prediction_set_member": item.id in result.prediction_set,
            }
            for rank, item in enumerate(ordered[:limit], 1)
        ]


def media_pipe_reranker_from_env() -> MediaPipeDecisionMakerReranker:
    return MediaPipeDecisionMakerReranker(media_pipe_provider_from_env())


def decision_reranker_from_env() -> MediaPipeDecisionMakerReranker:
    return MediaPipeDecisionMakerReranker(decision_provider_from_env())


def media_pipe_provider_from_env() -> MediaPipeEmbeddingGemma2DecisionProvider:
    """Build the configured bounded provider without exposing model paths to API clients."""
    model_path = os.getenv("ACRE_DECISION_MODEL_PATH", "").strip()
    if not model_path:
        model_path = str(Path.cwd() / "models" / "embeddinggemma-2-270m-it.litertlm")
    return MediaPipeEmbeddingGemma2DecisionProvider(
        model_path,
        max_num_tokens=int(os.getenv("ACRE_DECISION_MAX_TOKENS", "512")),
        max_cached_questions=int(os.getenv("ACRE_DECISION_MAX_CACHED_QUESTIONS", "128")),
    )


def decision_provider_from_env(embeddings: Any = None) -> BoundedDecisionProvider:
    """Resolve a server-owned provider profile; clients never supply model paths."""
    provider = os.getenv("ACRE_DECISION_PROVIDER", "EMBEDDINGGEMMA2").strip().upper().replace("-", "_")
    if provider in {"EMBEDDINGGEMMA2", "EMBEDDING_GEMMA_2", "EMBEDDING_CHOICE"}:
        dimensions = int(os.getenv("ACRE_DECISION_DIMENSIONS", os.getenv("ACRE_EMBEDDINGS_DIMENSIONS", "256")))
        device = os.getenv("ACRE_DECISION_DEVICE", os.getenv("ACRE_EMBEDDINGS_DEVICE", "auto"))
        precision = os.getenv("ACRE_DECISION_PRECISION", os.getenv("ACRE_EMBEDDINGS_PRECISION", "auto"))
        if embeddings is not None:
            from .embeddings import EmbeddingGemma2Embeddings
            compatible = (
                isinstance(embeddings, EmbeddingGemma2Embeddings)
                and embeddings.dimensions == dimensions
                and embeddings.device == device
                and embeddings.precision == precision.lower().replace("torch.", "")
            )
            if not compatible:
                embeddings = None
        return EmbeddingGemma2ChoiceProvider(
            embeddings,
            ambiguity_margin=float(os.getenv("ACRE_DECISION_AMBIGUITY_MARGIN", "0.05")),
            temperature=float(os.getenv("ACRE_DECISION_TEMPERATURE", "0.1")),
        )
    if provider in {"MEDIAPIPE", "MEDIAPIPE_DECISION"}:
        return media_pipe_provider_from_env()
    raise ValueError(f"Unsupported ACRE_DECISION_PROVIDER {provider!r}")

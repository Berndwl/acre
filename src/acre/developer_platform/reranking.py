"""Optional, policy-safe capability reranking.

The provider only reorders capability IDs it receives.  Filtering,
authorization, selection, execution, and verification remain elsewhere.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from queue import Empty, Queue
from threading import RLock, Thread
from time import perf_counter
from typing import Any, Dict, List, Protocol, Sequence


class CapabilityReranker(Protocol):
    model_id: str

    def rerank(self, query: str, candidates: Sequence[Dict[str, str]], limit: int) -> List[Dict[str, Any]]: ...


def build_reranker_from_env() -> CapabilityReranker:
    provider = os.getenv("ACRE_CAPABILITY_RERANK_PROVIDER", "CROSS_ENCODER").strip().upper().replace("-", "_")
    if provider in {"CROSS_ENCODER", "BGE"}:
        return TransformersCrossEncoderReranker()
    if provider == "MEDIAPIPE_DECISION":
        from .decision_maker import media_pipe_reranker_from_env
        return media_pipe_reranker_from_env()
    if provider in {"EMBEDDINGGEMMA2", "EMBEDDING_GEMMA_2"}:
        from .decision_maker import EmbeddingGemma2ChoiceProvider, MediaPipeDecisionMakerReranker
        return MediaPipeDecisionMakerReranker(EmbeddingGemma2ChoiceProvider())
    raise ValueError(f"Unsupported ACRE_CAPABILITY_RERANK_PROVIDER {provider!r}")


def build_shadow_reranker_from_env() -> CapabilityReranker | None:
    mode = os.getenv("ACRE_CAPABILITY_DECISION_SHADOW", "OFF").strip().upper().replace("-", "_")
    if mode in {"", "0", "FALSE", "NO", "OFF"}:
        return None
    if mode in {"1", "TRUE", "YES", "ON"}:
        from .decision_maker import decision_reranker_from_env
        return decision_reranker_from_env()
    if mode == "MEDIAPIPE_DECISION":
        from .decision_maker import media_pipe_reranker_from_env
        return media_pipe_reranker_from_env()
    if mode in {"EMBEDDINGGEMMA2", "EMBEDDING_GEMMA_2"}:
        from .decision_maker import EmbeddingGemma2ChoiceProvider, MediaPipeDecisionMakerReranker
        return MediaPipeDecisionMakerReranker(EmbeddingGemma2ChoiceProvider())
    raise ValueError(f"Unsupported ACRE_CAPABILITY_DECISION_SHADOW {mode!r}")


def rerank_with_timeout(provider: CapabilityReranker, query: str, candidates: Sequence[Dict[str, str]],
                        limit: int, timeout_seconds: float) -> List[Dict[str, Any]]:
    """Return promptly on timeout; the optional daemon worker may finish cleanup in the background."""
    result: Queue = Queue(maxsize=1)
    def invoke() -> None:
        try: result.put((True, provider.rerank(query, candidates, limit)))
        except BaseException as exc: result.put((False, exc))
    Thread(target=invoke, name="acre-capability-rerank", daemon=True).start()
    try: ok, value = result.get(timeout=timeout_seconds)
    except Empty as exc: raise TimeoutError(f"Reranker exceeded {timeout_seconds}s timeout") from exc
    if not ok: raise value
    return value


@dataclass(frozen=True)
class RerankPolicy:
    mode: str = "OFF"
    retrieve_top_n: int = 20
    final_top_k: int = 8
    timeout_seconds: float = 5.0
    top_margin_max: float = 0.00055
    cutoff_margin_max: float = 0.00020
    rank_agreement_max: float = 0.45
    near_tie_min: int = 4
    near_tie_band: float = 0.00080
    rule: str = "COMBINED"

    @classmethod
    def from_dict(cls, value: Dict[str, Any] | None, final_top_k: int) -> "RerankPolicy":
        raw = dict(value or {})
        mode = str(raw.pop("mode", os.getenv("ACRE_CAPABILITY_RERANK_MODE", "OFF"))).upper()
        if mode not in {"OFF", "ALWAYS", "CONDITIONAL"}:
            raise ValueError("reranking mode must be OFF, ALWAYS or CONDITIONAL")
        aliases = {
            "retrieveTopN": "retrieve_top_n", "finalTopK": "final_top_k", "timeoutSeconds": "timeout_seconds",
            "topMarginMax": "top_margin_max", "cutoffMarginMax": "cutoff_margin_max",
            "rankAgreementMax": "rank_agreement_max", "nearTieMin": "near_tie_min", "nearTieBand": "near_tie_band",
        }
        raw = {aliases.get(key, key): item for key, item in raw.items()}
        allowed = set(cls.__dataclass_fields__) - {"mode"}
        return cls(mode=mode, final_top_k=int(raw.pop("final_top_k", final_top_k)),
                   **{key: value for key, value in raw.items() if key in allowed})


def ambiguity_signals(candidates: Sequence[Dict[str, Any]], final_k: int, policy: RerankPolicy) -> Dict[str, Any]:
    """Cheap relative signals; no absolute embedding confidence is inferred."""
    scores = [float(row.get("score", 0.0)) for row in candidates]
    top_margin = scores[0] - scores[1] if len(scores) > 1 else float("inf")
    cutoff_margin = scores[final_k - 1] - scores[final_k] if len(scores) > final_k else float("inf")
    spread = scores[0] - scores[-1] if len(scores) > 1 else float("inf")
    near_ties = sum((scores[0] - score) <= policy.near_tie_band for score in scores) if scores else 0
    paired = [(int(row.get("lexical_rank") or 10**6), int(row.get("semantic_rank") or 10**6)) for row in candidates]
    if paired:
        n = min(final_k, len(paired)); lexical_top = {index for index, row in enumerate(paired) if row[0] <= n}
        semantic_top = {index for index, row in enumerate(paired) if row[1] <= n}
        agreement = len(lexical_top & semantic_top) / max(len(lexical_top | semantic_top), 1)
        top_disagreement = min(paired, key=lambda row: row[0]) != min(paired, key=lambda row: row[1])
    else:
        agreement, top_disagreement = 1.0, False
    return {
        "top_margin": round(top_margin, 8), "cutoff_margin": round(cutoff_margin, 8),
        "score_spread": round(spread, 8), "retriever_agreement": round(agreement, 6),
        "top_disagreement": top_disagreement, "near_tie_count": near_ties,
    }


def is_ambiguous(signals: Dict[str, Any], policy: RerankPolicy) -> bool:
    margin = signals["top_margin"] <= policy.top_margin_max
    disagreement = signals["retriever_agreement"] <= policy.rank_agreement_max or signals["top_disagreement"]
    ties = signals["near_tie_count"] >= policy.near_tie_min or signals["cutoff_margin"] <= policy.cutoff_margin_max
    rule = policy.rule.upper()
    if rule == "MARGIN": return margin
    if rule == "DISAGREEMENT": return disagreement
    return margin or disagreement or ties


class TransformersCrossEncoderReranker:
    """Lazy, keep-warm CPU cross-encoder using one batched forward pass."""

    def __init__(self, model_path: str | os.PathLike[str] | None = None, *, model_id: str = "BAAI/bge-reranker-base",
                 device: str = "cpu", batch_size: int = 32, max_length: int = 256) -> None:
        default_path = Path(__file__).resolve().parents[3] / "models" / "bge-reranker-base"
        self.model_path = str(model_path or os.getenv("ACRE_RERANK_MODEL_PATH") or default_path)
        self.model_id = model_id; self.device = device; self.batch_size = batch_size; self.max_length = max_length
        self._tokenizer = None; self._model = None; self._lock = RLock(); self._inference_lock = RLock(); self.load_ms = 0.0

    def _load(self) -> None:
        if self._model is not None: return
        with self._lock:
            if self._model is not None: return
            started = perf_counter()
            import torch
            from transformers import AutoModelForSequenceClassification, AutoTokenizer
            self._tokenizer = AutoTokenizer.from_pretrained(self.model_path, local_files_only=True)
            self._model = AutoModelForSequenceClassification.from_pretrained(self.model_path, local_files_only=True).to(self.device)
            self._model.eval(); torch.set_grad_enabled(False)
            self.load_ms = (perf_counter() - started) * 1000

    def rerank(self, query: str, candidates: Sequence[Dict[str, str]], limit: int) -> List[Dict[str, Any]]:
        self._load()
        import torch
        scored: List[Dict[str, Any]] = []
        with self._inference_lock:
            for offset in range(0, len(candidates), self.batch_size):
                rows = candidates[offset:offset + self.batch_size]
                pairs = [[query, row["text"]] for row in rows]
                encoded = self._tokenizer(pairs, padding=True, truncation=True, max_length=self.max_length, return_tensors="pt")
                encoded = {key: value.to(self.device) for key, value in encoded.items()}
                with torch.inference_mode(): values = self._model(**encoded).logits.view(-1).detach().cpu().tolist()
                scored.extend({"capability_id": row["capability_id"], "raw_score": float(score)} for row, score in zip(rows, values))
        scored.sort(key=lambda row: (-row["raw_score"], row["capability_id"]))
        return [{**row, "rank": rank} for rank, row in enumerate(scored[:limit], 1)]


@dataclass
class RerankExecution:
    evaluated: bool = False
    invoked: bool = False
    ambiguous: bool = False
    failed: bool = False
    fallback: str | None = None
    error: str | None = None
    model: str | None = None
    latency_ms: float = 0.0
    signals: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {"evaluated":self.evaluated,"invoked":self.invoked,"ambiguous":self.ambiguous,"failed":self.failed,
                "fallback":self.fallback,"error":self.error,"model":self.model,"latency_ms":round(self.latency_ms,3),
                "signals":self.signals}


@dataclass
class DecisionShadowExecution:
    enabled: bool = False
    invoked: bool = False
    failed: bool = False
    error: str | None = None
    model: str | None = None
    latency_ms: float = 0.0
    candidate_order: List[str] = field(default_factory=list)
    scores: Dict[str, float] = field(default_factory=dict)
    agrees_with_retrieval: bool | None = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "enabled": self.enabled,
            "invoked": self.invoked,
            "failed": self.failed,
            "error": self.error,
            "model": self.model,
            "latency_ms": round(self.latency_ms, 3),
            "candidate_order": self.candidate_order,
            "scores": self.scores,
            "agrees_with_retrieval": self.agrees_with_retrieval,
            "affects_selection": False,
        }

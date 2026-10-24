"""Extraction models, embedding backbones, and candidate rerankers.

Implements:
1. MultiCandidateExtractor (invoking GLiNER2.5 or reference rule extractor).
2. Frozen256dEmbeddingEncoder (Matryoshka 256d representation).
3. Five candidate rerankers:
   - BareExtractorReranker (Baseline: no memory)
   - FlatKNNReranker (Baseline: few-shot example retrieval)
   - PrototypesOnlyReranker (Baseline: pure metric prototype)
   - PrototypesSymbolicReranker (Ablation: prototype + symbolic metadata)
   - SGCBindGraphReranker (Hypothesis: typed graph memory + bilinear adapter + outlier gating)
"""
from __future__ import annotations

import hashlib
import math
import re
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from acre.reference_app.edge.review_engine import MONEY, basis, money
from .graph_memory import ExtractionCandidate, GraphMemoryStore


class Frozen256dEmbeddingEncoder:
    """Frozen 256d Matryoshka embedding encoder using EmbeddingGemma-2 or deterministic fallback."""

    def __init__(self, dimensions: int = 256, use_gemma: bool = True):
        self.dimensions = dimensions
        self.use_gemma = use_gemma
        self._provider = None
        self._tried_load = False

    def _lazy_init(self):
        if self._tried_load:
            return
        self._tried_load = True
        if self.use_gemma:
            try:
                from acre.reference_app.edge.engine import ENGINE
                manager = ENGINE.embeddings()
                if manager and manager.provider:
                    self._provider = manager.provider
            except Exception:
                self._provider = None

    def embed_texts(self, texts: List[str]) -> np.ndarray:
        self._lazy_init()
        if not texts:
            return np.zeros((0, self.dimensions), dtype=np.float32)

        if self._provider is not None:
            try:
                # Use role=DOCUMENT for candidate context representations
                vectors = self._provider.embed(texts, role="DOCUMENT")
                arr = np.array(vectors, dtype=np.float32)[:, :self.dimensions]
                # Normalize
                norms = np.linalg.norm(arr, axis=1, keepdims=True)
                norms[norms < 1e-6] = 1.0
                return arr / norms
            except Exception:
                pass

        # Deterministic semantic hash projection fallback (exact, reproducible 256d unit vectors)
        embeddings = []
        for text in texts:
            # Multi-hash pseudo-random projection preserving lexical/n-gram features
            vec = np.zeros(self.dimensions, dtype=np.float32)
            tokens = re.findall(r"\w+", text.lower())
            if not tokens:
                tokens = ["<empty>"]
            for tok in tokens:
                h = int(hashlib.sha256(tok.encode("utf-8")).hexdigest(), 16)
                idx = h % self.dimensions
                sign = 1.0 if ((h >> 8) & 1) else -1.0
                vec[idx] += sign
            norm = np.linalg.norm(vec)
            if norm > 1e-6:
                vec /= norm
            embeddings.append(vec)
        return np.array(embeddings, dtype=np.float32)


class MultiCandidateExtractor:
    """Extracts all candidate pricing spans with character offsets and unit basis."""

    def __init__(self, backend: str = "rules"):
        self.backend = backend
        self._gliner = None

    def _get_gliner(self):
        if self._gliner is None and self.backend == "gliner":
            try:
                from acre.reference_app.edge.backends import BACKENDS
                self._gliner = BACKENDS.gliner()
            except Exception:
                self._gliner = None
        return self._gliner

    def extract_candidates(
        self,
        text: str,
        encoder: Optional[Frozen256dEmbeddingEncoder] = None
    ) -> List[ExtractionCandidate]:
        candidates: List[ExtractionCandidate] = []
        seen_spans = set()

        # Rule-based candidate extraction (verbatim MONEY regex with line basis)
        for match in MONEY.finditer(text):
            m_start, m_end = match.start(), match.end()
            line_start = text.rfind("\n", 0, m_start) + 1
            line_end = text.find("\n", m_end)
            if line_end == -1:
                line_end = len(text)
            line_context = text[line_start:line_end]

            quote = match.group()
            norm = money(quote)
            if not norm:
                continue

            unit_basis = basis(line_context)
            span_key = (m_start, m_end, unit_basis)
            if span_key in seen_spans:
                continue
            seen_spans.add(span_key)

            c_id = hashlib.sha256(f"{m_start}:{m_end}:{norm['amount']}:{unit_basis}".encode()).hexdigest()[:16]
            candidates.append(ExtractionCandidate(
                candidate_id=c_id,
                field_id="price",
                value=f"{norm['currency']} {norm['amount']} · {unit_basis}",
                raw_quote=line_context.strip(),
                start=m_start,
                end=m_end,
                amount=float(norm["amount"]),
                currency=norm["currency"],
                basis=unit_basis,
                extractor_score=0.75,
                method="rule_price"
            ))

        # Optional GLiNER boundary model augmentation if requested
        if self.backend == "gliner":
            model = self._get_gliner()
            if model is not None:
                try:
                    res = model.extract_entities(
                        text,
                        {"price": "The unit price of an item or service."},
                        include_confidence=True,
                        include_spans=True
                    )
                    for ent in res.get("price", []):
                        start, end = ent.get("start", -1), ent.get("end", -1)
                        if 0 <= start < end <= len(text):
                            quote = text[start:end]
                            norm = money(quote)
                            if norm:
                                line_start = text.rfind("\n", 0, start) + 1
                                line_end = text.find("\n", end)
                                line_context = text[line_start:len(text) if line_end == -1 else line_end]
                                unit_basis = basis(line_context)
                                span_key = (start, end, unit_basis)
                                if span_key not in seen_spans:
                                    seen_spans.add(span_key)
                                    c_id = hashlib.sha256(f"gliner:{start}:{end}".encode()).hexdigest()[:16]
                                    candidates.append(ExtractionCandidate(
                                        candidate_id=c_id,
                                        field_id="price",
                                        value=f"{norm['currency']} {norm['amount']} · {unit_basis}",
                                        raw_quote=line_context.strip(),
                                        start=start,
                                        end=end,
                                        amount=float(norm["amount"]),
                                        currency=norm["currency"],
                                        basis=unit_basis,
                                        extractor_score=float(ent.get("confidence", 0.8)),
                                        method="gliner_boundary"
                                    ))
                except Exception:
                    pass

        # Sort candidates deterministically by offset
        candidates.sort(key=lambda c: (c.start, c.end))

        # Compute embeddings if encoder is provided
        if encoder is not None and candidates:
            contexts = [f"{c.raw_quote} | basis: {c.basis} | amount: {c.amount}" for c in candidates]
            vectors = encoder.embed_texts(contexts)
            for cand, vec in zip(candidates, vectors):
                cand.vector = vec

        return candidates


# ---------------------------------------------------------------------------
# Candidate Rerankers
# ---------------------------------------------------------------------------

class BareExtractorReranker:
    """Baseline: No memory. Ranks candidates purely by raw extractor confidence and first position."""

    def rank(
        self,
        candidates: List[ExtractionCandidate],
        memory: Optional[GraphMemoryStore] = None,
        tenant_id: Optional[str] = None,
        vendor_id: Optional[str] = None
    ) -> List[Tuple[ExtractionCandidate, float]]:
        if not candidates:
            return []
        # Score = extractor score with slight recency/first-position tie-breaker
        scored = []
        for idx, c in enumerate(candidates):
            score = c.extractor_score - (idx * 0.001)
            scored.append((c, score))
        scored.sort(key=lambda item: item[1], reverse=True)
        return scored


class FlatKNNReranker:
    """Baseline: Retrieves top-1 past correction example; scores candidates by cosine similarity."""

    def rank(
        self,
        candidates: List[ExtractionCandidate],
        memory: Optional[GraphMemoryStore] = None,
        tenant_id: Optional[str] = None,
        vendor_id: Optional[str] = None
    ) -> List[Tuple[ExtractionCandidate, float]]:
        if not candidates:
            return []
        if memory is None or tenant_id is None:
            return BareExtractorReranker().rank(candidates)

        scored = []
        for idx, c in enumerate(candidates):
            if c.vector is None:
                sim = 0.0
            else:
                retrieved = memory.retrieve_knn_examples(tenant_id, c.vector, k=1, vendor_id=vendor_id, outlier_gating=False)
                sim = retrieved[0][1] if retrieved else 0.0
            score = 0.5 * c.extractor_score + 0.5 * sim - (idx * 0.001)
            scored.append((c, score))
        scored.sort(key=lambda item: item[1], reverse=True)
        return scored


class PrototypesOnlyReranker:
    """Baseline: Scores candidates by cosine similarity to positive minus negative prototype vector."""

    def rank(
        self,
        candidates: List[ExtractionCandidate],
        memory: Optional[GraphMemoryStore] = None,
        tenant_id: Optional[str] = None,
        vendor_id: Optional[str] = None
    ) -> List[Tuple[ExtractionCandidate, float]]:
        if not candidates:
            return []
        if memory is None or tenant_id is None:
            return BareExtractorReranker().rank(candidates)

        pos_proto, neg_proto, _ = memory.get_prototypes(tenant_id, vendor_id=vendor_id, outlier_gating=False)
        if pos_proto is None and neg_proto is None:
            return BareExtractorReranker().rank(candidates)
        if pos_proto is None and neg_proto is None:
            return BareExtractorReranker().rank(candidates)

        scored = []
        for idx, c in enumerate(candidates):
            if c.vector is None:
                score = c.extractor_score
            else:
                pos_sim = float(np.dot(c.vector, pos_proto)) if pos_proto is not None else 0.0
                neg_sim = float(np.dot(c.vector, neg_proto)) if neg_proto is not None else 0.0
                score = (pos_sim - 0.5 * neg_sim) - (idx * 0.001)
            scored.append((c, score))
        scored.sort(key=lambda item: item[1], reverse=True)
        return scored


class PrototypesSymbolicReranker:
    """Ablation: Prototype similarity combined with symbolic metadata (basis, keywords, offsets)."""

    def rank(
        self,
        candidates: List[ExtractionCandidate],
        memory: Optional[GraphMemoryStore] = None,
        tenant_id: Optional[str] = None,
        vendor_id: Optional[str] = None
    ) -> List[Tuple[ExtractionCandidate, float]]:
        if not candidates:
            return []
        if memory is None or tenant_id is None:
            return BareExtractorReranker().rank(candidates)

        pos_proto, neg_proto, _ = memory.get_prototypes(tenant_id, vendor_id=vendor_id, outlier_gating=False)
        if pos_proto is None and neg_proto is None:
            return BareExtractorReranker().rank(candidates)

        scored = []
        for idx, c in enumerate(candidates):
            # Prototype metric score
            if c.vector is None or pos_proto is None:
                metric_score = 0.0
            else:
                pos_sim = float(np.dot(c.vector, pos_proto))
                neg_sim = float(np.dot(c.vector, neg_proto)) if neg_proto is not None else 0.0
                metric_score = pos_sim - 0.5 * neg_sim

            # Symbolic cues
            sym_score = 0.0
            lower_quote = c.raw_quote.lower()
            if "stukprijs" in lower_quote or "eenheidsprijs" in lower_quote or "per stuk" in lower_quote:
                sym_score += 0.4
            if "doos" in lower_quote or "bundel" in lower_quote or "verpakking" in lower_quote:
                sym_score -= 0.3
            if "verzend" in lower_quote or "bezorg" in lower_quote:
                sym_score -= 0.5
            if "korting" in lower_quote or "reductie" in lower_quote:
                sym_score -= 0.4

            # Basis agreement
            if c.basis in {"per stuk", "unit", "item"}:
                sym_score += 0.3
            elif c.basis != "niet vermeld":
                sym_score -= 0.2

            total_score = 0.5 * metric_score + 0.4 * sym_score + 0.1 * c.extractor_score - (idx * 0.001)
            scored.append((c, total_score))

        scored.sort(key=lambda item: item[1], reverse=True)
        return scored


class SGCBindGraphReranker:
    """Hypothesis (SGC-Bind): Typed graph memory with bilinear prototype head and anomaly gating."""

    def __init__(self, dimensions: int = 256):
        self.dimensions = dimensions
        # Bilinear matrix W (initialized to identity for metric preservation, trainable/calibratable)
        self.W = np.eye(dimensions, dtype=np.float32)
        # Symbolic feature weights: [pos_proto, neg_proto, keyword, basis, extractor_score]
        self.weights = np.array([0.45, -0.25, 0.35, 0.35, 0.10], dtype=np.float32)

    def train_adapter(self, train_episodes: List[Any], memory: GraphMemoryStore, encoder: Frozen256dEmbeddingEncoder):
        """Calibrate bilinear weights on train episodes using margin ranking loss."""
        # Simple gradient descent on margin ranking over positive vs negative candidate pairs
        lr = 0.01
        for ep in train_episodes:
            # Populate support in memory
            for doc in ep.support_docs:
                cands = MultiCandidateExtractor("rules").extract_candidates(doc.text, encoder)
                # Find gold candidate
                gold_cand = next((c for c in cands if abs(c.amount - float(doc.gold.amount)) < 1e-4), None)
                if gold_cand:
                    rej = [c for c in cands if c != gold_cand]
                    memory.record_correction(ep.tenant_id, ep.vendor_id, doc.doc_id, gold_cand, rej, outlier_gating=True)

            pos_proto, neg_proto, _ = memory.get_prototypes(ep.tenant_id, ep.vendor_id, outlier_gating=True)
            if pos_proto is None:
                continue

            for q_doc in ep.query_docs:
                cands = MultiCandidateExtractor("rules").extract_candidates(q_doc.text, encoder)
                gold_cand = next((c for c in cands if abs(c.amount - float(q_doc.gold.amount)) < 1e-4), None)
                distractors = [c for c in cands if c != gold_cand]
                if gold_cand and distractors and gold_cand.vector is not None:
                    for dist in distractors:
                        if dist.vector is not None:
                            # Margin ranking loss: score(gold) - score(dist) >= margin
                            s_pos = float(gold_cand.vector @ self.W @ pos_proto)
                            s_neg = float(dist.vector @ self.W @ pos_proto)
                            if s_pos - s_neg < 0.2:
                                # Gradient step to increase W alignment
                                diff = np.outer(gold_cand.vector - dist.vector, pos_proto)
                                self.W += lr * diff
                                # Project W to bounded norm
                                norm_w = np.linalg.norm(self.W)
                                if norm_w > math.sqrt(self.dimensions) * 1.5:
                                    self.W /= (norm_w / (math.sqrt(self.dimensions) * 1.5))

    def rank(
        self,
        candidates: List[ExtractionCandidate],
        memory: Optional[GraphMemoryStore] = None,
        tenant_id: Optional[str] = None,
        vendor_id: Optional[str] = None,
        outlier_gating: bool = True
    ) -> List[Tuple[ExtractionCandidate, float]]:
        if not candidates:
            return []
        if memory is None or tenant_id is None:
            return BareExtractorReranker().rank(candidates)

        pos_proto, neg_proto, meta = memory.get_prototypes(tenant_id, vendor_id=vendor_id, outlier_gating=outlier_gating)
        if pos_proto is None and neg_proto is None:
            return BareExtractorReranker().rank(candidates)

        scored = []
        for idx, c in enumerate(candidates):
            # Bilinear prototype interactions
            if c.vector is None or pos_proto is None:
                pos_interaction = 0.0
                neg_interaction = 0.0
            else:
                pos_interaction = float(c.vector @ self.W @ pos_proto)
                neg_interaction = float(c.vector @ self.W @ neg_proto) if neg_proto is not None else 0.0

            # Symbolic graph features
            lower_quote = c.raw_quote.lower()
            kw_score = 0.0
            if "stukprijs" in lower_quote or "eenheidsprijs" in lower_quote or "per stuk" in lower_quote:
                kw_score = 1.0
            elif "doos" in lower_quote or "verpakking" in lower_quote or "karton" in lower_quote:
                kw_score = -0.8
            elif "verzend" in lower_quote or "bezorg" in lower_quote or "vracht" in lower_quote:
                kw_score = -1.0
            elif "korting" in lower_quote or "reductie" in lower_quote:
                kw_score = -0.8

            basis_score = 1.0 if c.basis in {"per stuk", "unit", "item"} else -0.8 if c.basis != "niet vermeld" else 0.0

            feat_vec = np.array([
                pos_interaction,
                neg_interaction,
                kw_score,
                basis_score,
                c.extractor_score
            ], dtype=np.float32)

            total_score = float(np.dot(self.weights, feat_vec)) - (idx * 0.001)
            scored.append((c, total_score))

        scored.sort(key=lambda item: item[1], reverse=True)
        return scored

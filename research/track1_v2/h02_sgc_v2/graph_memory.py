"""Canonical ACRE typed graph memory and decoupled retrieval/prototype datastores.

Supports:
1. CanonicalSemanticGraph construction with typed provenance and relations.
2. Independent OutlierGatingModule (can be enabled/disabled per method).
3. Field-aware, tenant-isolated memory stores for:
   - Field-aware kNN retrieval
   - Metric prototype accumulation
   - SGC graph memory
"""
from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from acre.structured_semantics.canonical_graph import (
    CanonicalSemanticGraph,
    ExecutionPolicy,
    ProvenanceType,
    SemanticNode,
    SemanticNodeType as NT,
    SemanticRelationType as RT,
)


@dataclass
class ExtractionCandidateV2:
    candidate_id: str
    field_id: str
    value: str
    raw_quote: str
    start: int
    end: int
    amount: float
    currency: str
    basis: str
    extractor_score: float
    method: str
    vector: Optional[np.ndarray] = None


@dataclass
class CorrectionRecordV2:
    doc_id: str
    tenant_id: str
    vendor_id: str
    field_id: str
    selected_candidate: ExtractionCandidateV2
    rejected_candidates: List[ExtractionCandidateV2]
    is_anomaly: bool = False
    anomaly_score: float = 0.0


class OutlierGatingModule:
    """Decoupled anomaly detection filter. Evaluates plausibility against field schema constraints."""

    def __init__(self, threshold: float = 0.65):
        self.threshold = threshold

    def score_anomaly(
        self,
        candidate: ExtractionCandidateV2,
        history: List[CorrectionRecordV2]
    ) -> float:
        """Compute anomaly score based on basis clash, shipping keywords, and vector divergence."""
        scores = []
        lower_quote = candidate.raw_quote.lower()

        # Rule 1: Shipping and transport charges are never the target price
        if any(w in lower_quote for w in ["verzend", "bezorg", "transport", "vracht", "freight", "handling"]):
            scores.append(0.95)

        # Rule 2: Volume discounts are negative offsets, not the target price
        if any(w in lower_quote for w in ["korting", "reductie", "discount", "voordeel"]):
            scores.append(0.85)

        # Rule 3: Embedding divergence from established positive history
        valid_history = [r for r in history if not r.is_anomaly and r.selected_candidate.vector is not None]
        if valid_history and candidate.vector is not None:
            vecs = [r.selected_candidate.vector for r in valid_history]
            mean_vec = np.mean(vecs, axis=0)
            norm = np.linalg.norm(mean_vec)
            if norm > 1e-6:
                mean_vec /= norm
            c_norm = candidate.vector / (np.linalg.norm(candidate.vector) + 1e-6)
            cos_sim = float(np.dot(c_norm, mean_vec))
            # Discrepancy score: 1.0 - max(0, cos_sim)
            div_score = max(0.0, 1.0 - max(0.0, cos_sim))
            scores.append(div_score)

        return float(np.mean(scores)) if scores else 0.10

    def is_outlier(self, candidate: ExtractionCandidateV2, history: List[CorrectionRecordV2]) -> Tuple[bool, float]:
        score = self.score_anomaly(candidate, history)
        return (score >= self.threshold), score


class MemoryDatastoreV2:
    """Unified memory datastore supporting kNN, Prototypes, and Full SGC Graph representation."""

    def __init__(self, anomaly_threshold: float = 0.65):
        self.gating = OutlierGatingModule(threshold=anomaly_threshold)
        # Partitioned storage: tenant_id -> list of CorrectionRecordV2
        self._records: Dict[str, List[CorrectionRecordV2]] = {}
        # Partitioned graph store: tenant_id -> doc_id -> CanonicalSemanticGraph
        self._graphs: Dict[str, Dict[str, CanonicalSemanticGraph]] = {}

    def record_correction(
        self,
        tenant_id: str,
        vendor_id: str,
        doc_id: str,
        selected: ExtractionCandidateV2,
        rejected: List[ExtractionCandidateV2]
    ) -> CorrectionRecordV2:
        """Register a human review correction and evaluate its anomaly status."""
        history = self._records.get(tenant_id, [])
        is_bad, a_score = self.gating.is_outlier(selected, history)

        record = CorrectionRecordV2(
            doc_id=doc_id,
            tenant_id=tenant_id,
            vendor_id=vendor_id,
            field_id=selected.field_id,
            selected_candidate=selected,
            rejected_candidates=rejected,
            is_anomaly=is_bad,
            anomaly_score=a_score
        )
        self._records.setdefault(tenant_id, []).append(record)
        return record

    def get_knn_examples(
        self,
        tenant_id: str,
        query_vector: np.ndarray,
        field_id: str,
        k: int = 1,
        vendor_id: Optional[str] = None,
        use_gating: bool = False
    ) -> List[Tuple[CorrectionRecordV2, float]]:
        """Field-aware kNN retrieval under tenant namespace."""
        history = self._records.get(tenant_id, [])
        if vendor_id:
            history = [r for r in history if r.vendor_id == vendor_id]
        if field_id:
            history = [r for r in history if r.field_id == field_id]

        if use_gating:
            history = [r for r in history if not r.is_anomaly]

        if not history or query_vector is None:
            return []

        q_norm = query_vector / (np.linalg.norm(query_vector) + 1e-6)
        scored = []
        for rec in history:
            v = rec.selected_candidate.vector
            if v is None:
                continue
            v_norm = v / (np.linalg.norm(v) + 1e-6)
            sim = float(np.dot(q_norm, v_norm))
            scored.append((rec, sim))

        scored.sort(key=lambda item: item[1], reverse=True)
        return scored[:k]

    def get_prototypes(
        self,
        tenant_id: str,
        field_id: str,
        vendor_id: Optional[str] = None,
        use_gating: bool = False
    ) -> Tuple[Optional[np.ndarray], Optional[np.ndarray], Dict[str, Any]]:
        """Field-aware prototype aggregation under tenant namespace."""
        history = self._records.get(tenant_id, [])
        if vendor_id:
            history = [r for r in history if r.vendor_id == vendor_id]
        if field_id:
            history = [r for r in history if r.field_id == field_id]

        if use_gating:
            active = [r for r in history if not r.is_anomaly]
        else:
            active = history

        pos_vecs = [r.selected_candidate.vector for r in active if r.selected_candidate.vector is not None]
        neg_vecs = [
            rej.vector for r in active for rej in r.rejected_candidates if rej.vector is not None
        ]

        pos_proto = None
        if pos_vecs:
            mean_pos = np.mean(pos_vecs, axis=0)
            norm = np.linalg.norm(mean_pos)
            pos_proto = mean_pos / norm if norm > 1e-6 else mean_pos

        neg_proto = None
        if neg_vecs:
            mean_neg = np.mean(neg_vecs, axis=0)
            norm = np.linalg.norm(mean_neg)
            neg_proto = mean_neg / norm if norm > 1e-6 else mean_neg

        meta = {
            "total_records": len(history),
            "active_records": len(active),
            "pos_count": len(pos_vecs),
            "neg_count": len(neg_vecs),
            "gating_active": use_gating
        }
        return pos_proto, neg_proto, meta

    def build_canonical_graph(
        self,
        tenant_id: str,
        doc_id: str,
        text: str,
        candidates: List[ExtractionCandidateV2],
        selected_id: Optional[str] = None,
        rejected_ids: Optional[List[str]] = None
    ) -> CanonicalSemanticGraph:
        """Build CanonicalSemanticGraph conforming to ACRE standards."""
        graph = CanonicalSemanticGraph(
            graph_id=f"doc_{doc_id}",
            query="extract_procurement_price",
            execution_policy=ExecutionPolicy.CLARIFICATION_REQUIRED if selected_id is None else ExecutionPolicy.VIEW,
            metadata={"doc_id": doc_id, "tenant_id": tenant_id}
        )

        doc_node = SemanticNode(
            id=f"doc_{doc_id}",
            node_type=NT.FILE,
            value=f"doc://{doc_id}",
            provenance=ProvenanceType.SOURCE_DOCUMENT,
            attributes={"tenant_id": tenant_id}
        )
        graph.add_node(doc_node)

        field_node = SemanticNode(
            id="field_target_price",
            node_type=NT.ATTRIBUTE,
            value="target_price",
            provenance=ProvenanceType.MACHINE_PROPOSAL,
            attributes={"label": "Doelprijs"}
        )
        graph.add_node(field_node)

        for c in candidates:
            c_node_id = f"cand_{c.candidate_id}"
            c_node = SemanticNode(
                id=c_node_id,
                node_type=NT.MONEY,
                value=c.value,
                confidence=c.extractor_score,
                provenance=ProvenanceType.MACHINE_PROPOSAL,
                attributes={"amount": c.amount, "currency": c.currency, "basis": c.basis}
            )
            graph.add_node(c_node)
            graph.add_edge("field_target_price", RT.HAS_VALUE, c_node_id)

            # Evidence node
            ev_id = f"ev_{c.start}_{c.end}"
            ev_node = SemanticNode(
                id=ev_id,
                node_type=NT.ATTRIBUTE,
                value=c.raw_quote,
                provenance=ProvenanceType.SOURCE_DOCUMENT,
                attributes={"start": c.start, "end": c.end}
            )
            graph.add_node(ev_node)
            graph.add_edge(c_node_id, RT.SUPPORTED_BY, ev_id)
            graph.add_edge(ev_id, RT.REFERS_TO, f"doc_{doc_id}")

            if selected_id and c.candidate_id == selected_id:
                graph.add_edge("field_target_price", RT.SELECTS, c_node_id, provenance="USER_INPUT")
            elif rejected_ids and c.candidate_id in rejected_ids:
                graph.add_edge(c_node_id, RT.CORRECTS, "field_target_price", provenance="USER_INPUT")

        self._graphs.setdefault(tenant_id, {})[doc_id] = graph
        return graph

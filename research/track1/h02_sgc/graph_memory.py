"""Canonical ACRE typed graph memory store for extraction candidate reranking.

Implements:
1. CanonicalSemanticGraph representation of documents, fields, candidates, and spans.
2. Typed edge relations: USES_SCHEMA, HAS_ATTRIBUTE, HAS_VALUE, SUPPORTED_BY, SELECTS, CORRECTS.
3. Strict tenant/source namespace isolation to prevent cross-tenant memory leakage.
4. Anomaly detection & truth weighting on human corrections (guarding against faulty human actions).
5. Graph-augmented prototype vectors in frozen 256d embedding space.
"""
from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple

import numpy as np

from acre.structured_semantics.canonical_graph import (
    CanonicalSemanticGraph,
    ExecutionPolicy,
    ProvenanceType,
    SemanticNode,
    SemanticNodeType as NT,
    SemanticRelationType as RT,
    ValidationState,
)


@dataclass
class ExtractionCandidate:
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
class CorrectionRecord:
    doc_id: str
    tenant_id: str
    vendor_id: str
    field_id: str
    selected_candidate: ExtractionCandidate
    rejected_candidates: List[ExtractionCandidate]
    is_faulty: bool = False
    anomaly_score: float = 0.0


class GraphMemoryStore:
    """Multi-tenant, typed graph memory store with anomaly gating."""

    def __init__(self, anomaly_threshold: float = 0.65):
        self.anomaly_threshold = anomaly_threshold
        # Partitioned storage by tenant_id
        self._tenants: Dict[str, List[CorrectionRecord]] = {}
        self._tenant_graphs: Dict[str, Dict[str, CanonicalSemanticGraph]] = {}

    def build_document_graph(
        self,
        doc_id: str,
        tenant_id: str,
        text: str,
        candidates: List[ExtractionCandidate],
        selected_id: Optional[str] = None,
        rejected_ids: Optional[List[str]] = None,
    ) -> CanonicalSemanticGraph:
        """Construct a CanonicalSemanticGraph conforming to ACRE contracts."""
        graph = CanonicalSemanticGraph(
            graph_id=f"doc_{doc_id}",
            query="extract_pricing",
            execution_policy=ExecutionPolicy.CLARIFICATION_REQUIRED if selected_id is None else ExecutionPolicy.VIEW,
            metadata={
                "doc_id": doc_id,
                "tenant_id": tenant_id,
                "text_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
                "independent_truth_verified": False,
            }
        )

        # File root node
        doc_node = SemanticNode(
            id=f"doc_{doc_id}",
            node_type=NT.FILE,
            value=f"doc://{doc_id}",
            provenance=ProvenanceType.SOURCE_DOCUMENT,
            attributes={"tenant_id": tenant_id}
        )
        graph.add_node(doc_node)

        # Schema & Task nodes
        schema_node = SemanticNode(
            id="schema_pricing",
            node_type=NT.CONCEPT,
            value="PricingSchema",
            provenance=ProvenanceType.MACHINE_PROPOSAL,
            attributes={"schema_id": "pricing_v1"}
        )
        graph.add_node(schema_node)

        field_node = SemanticNode(
            id="field_price",
            node_type=NT.ATTRIBUTE,
            value="price",
            provenance=ProvenanceType.MACHINE_PROPOSAL,
            attributes={"field_id": "price", "label": "Stukprijs"}
        )
        graph.add_node(field_node)
        graph.add_edge("schema_pricing", RT.HAS_ATTRIBUTE, "field_price")

        # Candidates and Evidence nodes
        for cand in candidates:
            c_node_id = f"cand_{cand.candidate_id}"
            c_node = SemanticNode(
                id=c_node_id,
                node_type=NT.MONEY,
                value=cand.value,
                confidence=cand.extractor_score,
                provenance=ProvenanceType.MACHINE_PROPOSAL,
                attributes={
                    "amount": cand.amount,
                    "currency": cand.currency,
                    "basis": cand.basis,
                    "method": cand.method,
                }
            )
            graph.add_node(c_node)
            graph.add_edge("field_price", RT.HAS_VALUE, c_node_id)

            # Evidence fragment
            ev_id = f"ev_{cand.start}_{cand.end}"
            ev_node = SemanticNode(
                id=ev_id,
                node_type=NT.ATTRIBUTE,
                value=cand.raw_quote,
                provenance=ProvenanceType.SOURCE_DOCUMENT,
                attributes={
                    "start": cand.start,
                    "end": cand.end,
                    "quote": cand.raw_quote
                }
            )
            graph.add_node(ev_node)
            graph.add_edge(c_node_id, RT.SUPPORTED_BY, ev_id)
            graph.add_edge(ev_id, RT.REFERS_TO, f"doc_{doc_id}")

            # Human review edges
            if selected_id and cand.candidate_id == selected_id:
                graph.add_edge("field_price", RT.SELECTS, c_node_id, provenance="USER_INPUT")
            elif rejected_ids and cand.candidate_id in rejected_ids:
                graph.add_edge(c_node_id, RT.CORRECTS, "field_price", provenance="USER_INPUT")

        self._tenant_graphs.setdefault(tenant_id, {})[doc_id] = graph
        return graph

    def record_correction(
        self,
        tenant_id: str,
        vendor_id: str,
        doc_id: str,
        selected: ExtractionCandidate,
        rejected: List[ExtractionCandidate],
        outlier_gating: bool = True
    ) -> CorrectionRecord:
        """Register a human correction episode under the given tenant namespace."""
        # Compute anomaly score against existing verified support in tenant
        anomaly_score = self._compute_anomaly_score(tenant_id, selected)
        is_anomalous = outlier_gating and (anomaly_score >= self.anomaly_threshold)

        record = CorrectionRecord(
            doc_id=doc_id,
            tenant_id=tenant_id,
            vendor_id=vendor_id,
            field_id="price",
            selected_candidate=selected,
            rejected_candidates=rejected,
            is_faulty=is_anomalous,
            anomaly_score=anomaly_score
        )

        self._tenants.setdefault(tenant_id, []).append(record)
        return record

    def _compute_anomaly_score(
        self,
        tenant_id: str,
        cand: ExtractionCandidate
    ) -> float:
        """Detect anomalies such as human misclicks selecting shipping charges or huge box prices."""
        history = self._tenants.get(tenant_id, [])
        if not history:
            # Cold start: rely on heuristic unit basis verification
            if "verzend" in cand.raw_quote.lower() or "bezorg" in cand.raw_quote.lower() or "vracht" in cand.raw_quote.lower():
                return 0.85  # Strong shipping charge indicator
            if cand.basis not in {"per stuk", "unit", "item", "niet vermeld"}:
                return 0.70  # Bulk/box basis indicator
            return 0.05

        valid_history = [r for r in history if not r.is_faulty]
        if not valid_history:
            return 0.1

        # Compare unit basis and embedding distance if vector is present
        scores = []
        if "verzend" in cand.raw_quote.lower() or "bezorg" in cand.raw_quote.lower():
            scores.append(0.9)
        if cand.basis not in {"per stuk", "unit", "item", "niet vermeld"}:
            scores.append(0.75)

        if cand.vector is not None:
            past_vectors = [r.selected_candidate.vector for r in valid_history if r.selected_candidate.vector is not None]
            if past_vectors:
                mean_vec = np.mean(past_vectors, axis=0)
                norm = np.linalg.norm(mean_vec)
                if norm > 1e-6:
                    mean_vec /= norm
                cand_v = cand.vector / (np.linalg.norm(cand.vector) + 1e-6)
                cos_sim = float(np.dot(cand_v, mean_vec))
                # Low similarity to past valid corrections suggests anomaly
                vec_anomaly = max(0.0, 1.0 - max(0.0, cos_sim))
                scores.append(vec_anomaly)

        return float(np.mean(scores)) if scores else 0.1

    def get_prototypes(
        self,
        tenant_id: str,
        vendor_id: Optional[str] = None,
        outlier_gating: bool = True
    ) -> Tuple[Optional[np.ndarray], Optional[np.ndarray], Dict[str, Any]]:
        """Compute positive and negative prototype vectors in tenant namespace."""
        history = self._tenants.get(tenant_id, [])
        if vendor_id:
            # Domain-targeted partition
            history = [r for r in history if r.vendor_id == vendor_id]

        if outlier_gating:
            active_records = [r for r in history if not r.is_faulty]
        else:
            active_records = history

        pos_vectors = []
        neg_vectors = []

        for rec in active_records:
            if rec.selected_candidate.vector is not None:
                pos_vectors.append(rec.selected_candidate.vector)
            for rej in rec.rejected_candidates:
                if rej.vector is not None:
                    neg_vectors.append(rej.vector)

        pos_proto = None
        if pos_vectors:
            mean_pos = np.mean(pos_vectors, axis=0)
            norm = np.linalg.norm(mean_pos)
            pos_proto = mean_pos / norm if norm > 1e-6 else mean_pos

        neg_proto = None
        if neg_vectors:
            mean_neg = np.mean(neg_vectors, axis=0)
            norm = np.linalg.norm(mean_neg)
            neg_proto = mean_neg / norm if norm > 1e-6 else mean_neg

        meta = {
            "tenant_id": tenant_id,
            "total_records": len(history),
            "active_records": len(active_records),
            "pos_count": len(pos_vectors),
            "neg_count": len(neg_vectors),
            "outlier_gating_applied": outlier_gating,
        }
        return pos_proto, neg_proto, meta

    def retrieve_knn_examples(
        self,
        tenant_id: str,
        query_vector: np.ndarray,
        k: int = 1,
        vendor_id: Optional[str] = None,
        outlier_gating: bool = True
    ) -> List[Tuple[CorrectionRecord, float]]:
        """Retrieve top-k nearest correction records in tenant namespace."""
        history = self._tenants.get(tenant_id, [])
        if vendor_id:
            history = [r for r in history if r.vendor_id == vendor_id]

        if outlier_gating:
            history = [r for r in history if not r.is_faulty]

        if not history:
            return []

        scored = []
        q_norm = query_vector / (np.linalg.norm(query_vector) + 1e-6)
        for rec in history:
            cand_v = rec.selected_candidate.vector
            if cand_v is None:
                continue
            c_norm = cand_v / (np.linalg.norm(cand_v) + 1e-6)
            sim = float(np.dot(q_norm, c_norm))
            scored.append((rec, sim))

        scored.sort(key=lambda item: item[1], reverse=True)
        return scored[:k]

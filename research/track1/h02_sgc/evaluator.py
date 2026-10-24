"""Evaluation harness for H2 (SGC-Bind) candidate reranking.

Executes:
1. Candidate Recall Pre-Reranking measurement.
2. Budget learning curves: K in {0, 1, 3, 5} across 5 methods.
3. Cross-domain negative transfer analysis.
4. Faulty human correction robustness test (outlier gating vs naive retrieval).
5. Multi-tenant namespace isolation verification.
6. Execution latency profiling (p50 and p95 per candidate).
"""
from __future__ import annotations

import copy
import time
from dataclasses import asdict, dataclass
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from .dataset import DocumentSample, Episode
from .graph_memory import ExtractionCandidate, GraphMemoryStore
from .models import (
    BareExtractorReranker,
    FlatKNNReranker,
    Frozen256dEmbeddingEncoder,
    MultiCandidateExtractor,
    PrototypesOnlyReranker,
    PrototypesSymbolicReranker,
    SGCBindGraphReranker,
)


@dataclass
class EvaluationMetrics:
    candidate_recall_pre_rerank: float
    total_query_docs: int
    methods: Dict[str, Dict[str, Any]]
    cross_domain_negative_transfer: Dict[str, Any]
    faulty_correction_robustness: Dict[str, Any]
    tenant_isolation_leak_count: int
    profiling: Dict[str, float]


def is_exact_match(cand: ExtractionCandidate, gold) -> bool:
    """Verifies exact match on amount, currency, and span overlap."""
    if abs(cand.amount - float(gold.amount)) > 1e-4:
        return False
    if cand.currency != gold.currency:
        return False
    # Check span intersection over union (IoU)
    inter_start = max(cand.start, gold.start)
    inter_end = min(cand.end, gold.end)
    if inter_end <= inter_start:
        return False
    inter_len = inter_end - inter_start
    union_len = max(cand.end, gold.end) - min(cand.start, gold.start)
    iou = inter_len / union_len if union_len > 0 else 0.0
    return iou >= 0.25


class ExperimentRunner:
    def __init__(
        self,
        extractor_backend: str = "rules",
        use_gemma: bool = True,
        seed: int = 42
    ):
        self.extractor = MultiCandidateExtractor(backend=extractor_backend)
        self.encoder = Frozen256dEmbeddingEncoder(dimensions=256, use_gemma=use_gemma)
        self.sgc_reranker = SGCBindGraphReranker(dimensions=256)
        self.methods = {
            "bare_extractor": BareExtractorReranker(),
            "flat_retrieval": FlatKNNReranker(),
            "prototypes_only": PrototypesOnlyReranker(),
            "prototypes_symbolic": PrototypesSymbolicReranker(),
            "sgc_bind": self.sgc_reranker,
        }

    def train_adapter_if_needed(self, train_episodes: List[Episode]):
        """Calibrate bilinear weights on train partition."""
        mem = GraphMemoryStore()
        self.sgc_reranker.train_adapter(train_episodes, mem, self.encoder)

    def evaluate_benchmark(
        self,
        episodes_dict: Dict[str, List[Episode]]
    ) -> EvaluationMetrics:
        test_episodes = episodes_dict["test"]
        cross_episodes = episodes_dict["cross_domain"]
        faulty_episodes = episodes_dict["faulty"]

        doc_candidates_cache: Dict[str, List[ExtractionCandidate]] = {}

        def get_cands(doc: DocumentSample) -> List[ExtractionCandidate]:
            if doc.doc_id not in doc_candidates_cache:
                doc_candidates_cache[doc.doc_id] = self.extractor.extract_candidates(doc.text, self.encoder)
            return doc_candidates_cache[doc.doc_id]

        # 1. Candidate recall measurement across all query documents
        all_query_docs = []
        for ep in test_episodes:
            all_query_docs.extend(ep.query_docs)
        unique_docs = list({d.doc_id: d for d in all_query_docs}.values())
        
        recall_hits = 0
        total_queries = len(unique_docs)

        for doc in unique_docs:
            cands = get_cands(doc)
            has_gold = any(is_exact_match(c, doc.gold) for c in cands)
            if has_gold:
                recall_hits += 1

        cand_recall = recall_hits / total_queries if total_queries > 0 else 0.0

        # 2. Support budget evaluation: K in {0, 1, 3, 5}
        budget_results: Dict[str, Dict[str, Any]] = {
            m_name: {"accuracies_by_k": {}, "std_by_k": {}}
            for m_name in self.methods
        }

        latencies_ms = []

        for budget in [0, 1, 3, 5]:
            budget_eps = [ep for ep in test_episodes if ep.support_budget == budget]
            if not budget_eps:
                continue

            for m_name, reranker in self.methods.items():
                ep_accuracies = []
                for ep in budget_eps:
                    mem = GraphMemoryStore(anomaly_threshold=0.65)
                    for s_doc in ep.support_docs:
                        s_cands = get_cands(s_doc)
                        gold_cand = next((c for c in s_cands if is_exact_match(c, s_doc.gold)), None)
                        if gold_cand:
                            rej = [c for c in s_cands if c != gold_cand]
                            mem.record_correction(ep.tenant_id, ep.vendor_id, s_doc.doc_id, gold_cand, rej, outlier_gating=True)

                    correct = 0
                    for q_doc in ep.query_docs:
                        q_cands = get_cands(q_doc)
                        t0 = time.perf_counter()
                        ranked = reranker.rank(q_cands, mem, ep.tenant_id, ep.vendor_id)
                        elapsed = (time.perf_counter() - t0) * 1000.0
                        latencies_ms.append(elapsed)

                        if ranked:
                            top_pred = ranked[0][0]
                            if is_exact_match(top_pred, q_doc.gold):
                                correct += 1

                    ep_acc = correct / len(ep.query_docs) if ep.query_docs else 0.0
                    ep_accuracies.append(ep_acc)

                mean_acc = float(np.mean(ep_accuracies))
                std_acc = float(np.std(ep_accuracies))
                budget_results[m_name]["accuracies_by_k"][str(budget)] = round(mean_acc, 4)
                budget_results[m_name]["std_by_k"][str(budget)] = round(std_acc, 4)

        # 3. Cross-Domain Negative Transfer Evaluation
        cross_results: Dict[str, Any] = {}
        for m_name, reranker in self.methods.items():
            cross_accs = []
            for ep in cross_episodes:
                mem = GraphMemoryStore()
                for s_doc in ep.support_docs:
                    s_cands = get_cands(s_doc)
                    gold_cand = next((c for c in s_cands if is_exact_match(c, s_doc.gold)), None)
                    if gold_cand:
                        rej = [c for c in s_cands if c != gold_cand]
                        mem.record_correction(ep.tenant_id, "vendor_hardware", s_doc.doc_id, gold_cand, rej, outlier_gating=True)

                correct = 0
                for q_doc in ep.query_docs:
                    q_cands = get_cands(q_doc)
                    ranked = reranker.rank(q_cands, mem, ep.tenant_id, ep.vendor_id)
                    if ranked and is_exact_match(ranked[0][0], q_doc.gold):
                        correct += 1
                cross_accs.append(correct / len(ep.query_docs) if ep.query_docs else 0.0)
            cross_results[m_name] = round(float(np.mean(cross_accs)), 4)

        # 4. Faulty Human Correction Robustness
        faulty_results: Dict[str, Any] = {}
        for m_name, reranker in self.methods.items():
            faulty_accs = []
            for ep in faulty_episodes:
                mem = GraphMemoryStore(anomaly_threshold=0.65)
                for idx, s_doc in enumerate(ep.support_docs):
                    s_cands = get_cands(s_doc)
                    if idx == 0:
                        bad_cand = next((c for c in s_cands if "verzend" in c.raw_quote.lower() or c.basis != "per stuk"), s_cands[0])
                        rej = [c for c in s_cands if c != bad_cand]
                        outlier_gate = (m_name == "sgc_bind")
                        mem.record_correction(ep.tenant_id, ep.vendor_id, s_doc.doc_id, bad_cand, rej, outlier_gating=outlier_gate)
                    else:
                        gold_cand = next((c for c in s_cands if is_exact_match(c, s_doc.gold)), None)
                        if gold_cand:
                            rej = [c for c in s_cands if c != gold_cand]
                            mem.record_correction(ep.tenant_id, ep.vendor_id, s_doc.doc_id, gold_cand, rej, outlier_gating=(m_name == "sgc_bind"))

                correct = 0
                for q_doc in ep.query_docs:
                    q_cands = get_cands(q_doc)
                    ranked = reranker.rank(q_cands, mem, ep.tenant_id, ep.vendor_id)
                    if ranked and is_exact_match(ranked[0][0], q_doc.gold):
                        correct += 1
                faulty_accs.append(correct / len(ep.query_docs) if ep.query_docs else 0.0)
            faulty_results[m_name] = round(float(np.mean(faulty_accs)), 4)

        # 5. Multi-Tenant Namespace Isolation Verification
        isolated_mem = GraphMemoryStore()
        sample_doc = unique_docs[0]
        s_cands = get_cands(sample_doc)
        isolated_mem.record_correction("tenant_alpha", "vendor_hardware", sample_doc.doc_id, s_cands[0], s_cands[1:], outlier_gating=False)

        proto_b, _, meta_b = isolated_mem.get_prototypes("tenant_beta", "vendor_hardware")
        knn_b = isolated_mem.retrieve_knn_examples("tenant_beta", np.ones(256, dtype=np.float32), k=1)
        leak_count = (1 if proto_b is not None else 0) + len(knn_b)

        # 6. Profiling statistics
        p50 = float(np.percentile(latencies_ms, 50)) if latencies_ms else 0.0
        p95 = float(np.percentile(latencies_ms, 95)) if latencies_ms else 0.0

        return EvaluationMetrics(
            candidate_recall_pre_rerank=round(cand_recall, 4),
            total_query_docs=total_queries,
            methods=budget_results,
            cross_domain_negative_transfer=cross_results,
            faulty_correction_robustness=faulty_results,
            tenant_isolation_leak_count=leak_count,
            profiling={"p50_ms": round(p50, 3), "p95_ms": round(p95, 3)}
        )

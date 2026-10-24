"""Tests for H2: In-Situ Graph-Memory Candidate Reranker (SGC-Bind)."""
from __future__ import annotations

import json
from pathlib import Path
import numpy as np
import pytest

from research.track1.h02_sgc.dataset import (
    create_episodes,
    generate_benchmark_dataset,
)
from research.track1.h02_sgc.graph_memory import (
    ExtractionCandidate,
    GraphMemoryStore,
)
from research.track1.h02_sgc.models import (
    BareExtractorReranker,
    FlatKNNReranker,
    Frozen256dEmbeddingEncoder,
    MultiCandidateExtractor,
    PrototypesOnlyReranker,
    PrototypesSymbolicReranker,
    SGCBindGraphReranker,
)
from research.track1.h02_sgc.evaluator import is_exact_match


def test_dataset_generation_and_leak_free_episodes():
    samples = generate_benchmark_dataset(seed=42)
    assert len(samples) == 120
    # Check all samples have gold target with exact offsets
    for s in samples:
        assert s.text[s.gold.start:s.gold.end] == s.gold.quote
        assert float(s.gold.amount) > 0

    episodes = create_episodes(samples, seed=42)
    assert len(episodes["train"]) > 0
    assert len(episodes["test"]) > 0
    assert len(episodes["cross_domain"]) > 0
    assert len(episodes["faulty"]) > 0

    # Verify no query document appears in support set of the same episode
    for ep in episodes["test"]:
        s_ids = {d.doc_id for d in ep.support_docs}
        q_ids = {d.doc_id for d in ep.query_docs}
        assert s_ids.isdisjoint(q_ids), f"Leak detected in episode {ep.episode_id}"


def test_candidate_extraction_and_recall():
    samples = generate_benchmark_dataset(seed=42)
    sample = samples[0]
    extractor = MultiCandidateExtractor(backend="rules")
    cands = extractor.extract_candidates(sample.text)
    assert len(cands) >= 3, "Expected multiple competing price candidates"
    # Verify gold span is present in candidate set (candidate recall check)
    has_gold = any(is_exact_match(c, sample.gold) for c in cands)
    assert has_gold, "Candidate recall failed: gold unit price missing from candidates"


def test_graph_memory_canonical_structure():
    mem = GraphMemoryStore()
    cands = [
        ExtractionCandidate("c1", "price", "EUR 0.28 · per stuk", "Stukprijs: EUR 0.28 per stuk", 50, 70, 0.28, "EUR", "per stuk", 0.8, "rules"),
        ExtractionCandidate("c2", "price", "EUR 24.95 · per doos", "Doosprijs: EUR 24.95 per doos", 80, 105, 24.95, "EUR", "per doos", 0.9, "rules"),
    ]
    graph = mem.build_document_graph("test_doc_1", "tenant_alpha", "Dummy text", cands, selected_id="c1", rejected_ids=["c2"])
    assert "doc_test_doc_1" in graph.nodes
    assert "field_price" in graph.nodes
    assert "cand_c1" in graph.nodes
    assert "cand_c2" in graph.nodes
    # Check edges
    edge_types = [e.relation for e in graph.edges]
    from acre.structured_semantics.canonical_graph import SemanticRelationType as RT
    assert RT.HAS_VALUE in edge_types
    assert RT.SUPPORTED_BY in edge_types
    assert RT.SELECTS in edge_types
    assert RT.CORRECTS in edge_types


def test_multi_tenant_namespace_isolation():
    mem = GraphMemoryStore()
    cand1 = ExtractionCandidate("c1", "price", "EUR 10.00", "EUR 10.00 per stuk", 0, 10, 10.0, "EUR", "per stuk", 0.8, "rules", vector=np.ones(256, dtype=np.float32))
    cand2 = ExtractionCandidate("c2", "price", "EUR 50.00", "EUR 50.00 per doos", 20, 30, 50.0, "EUR", "per doos", 0.7, "rules", vector=np.zeros(256, dtype=np.float32))
    
    # Record correction in Tenant Alpha
    mem.record_correction("tenant_alpha", "vendor_hardware", "doc_1", cand1, [cand2], outlier_gating=False)
    
    # Query from Tenant Alpha -> should find 1 record
    proto_a, _, meta_a = mem.get_prototypes("tenant_alpha")
    assert proto_a is not None
    assert meta_a["active_records"] == 1
    
    # Query from Tenant Beta -> should be EMPTY
    proto_b, _, meta_b = mem.get_prototypes("tenant_beta")
    assert proto_b is None
    assert meta_b["active_records"] == 0
    knn_b = mem.retrieve_knn_examples("tenant_beta", np.ones(256, dtype=np.float32), k=1)
    assert len(knn_b) == 0


def test_outlier_gating_corrupted_correction():
    mem = GraphMemoryStore(anomaly_threshold=0.65)
    # Valid correction
    valid_cand = ExtractionCandidate("c_val", "price", "EUR 0.50 · per stuk", "Stukprijs: EUR 0.50 per stuk", 0, 20, 0.5, "EUR", "per stuk", 0.8, "rules", vector=np.ones(256, dtype=np.float32))
    mem.record_correction("tenant_x", "vendor_h", "doc_val", valid_cand, [], outlier_gating=True)

    # Corrupted correction: human misclick on shipping fee
    bad_cand = ExtractionCandidate("c_bad", "price", "EUR 7.95 · niet vermeld", "Standaard verzendkosten: EUR 7.95 per zending", 0, 30, 7.95, "EUR", "niet vermeld", 0.5, "rules", vector=-np.ones(256, dtype=np.float32))
    rec = mem.record_correction("tenant_x", "vendor_h", "doc_bad", bad_cand, [], outlier_gating=True)

    assert rec.is_faulty is True
    assert rec.anomaly_score >= 0.65

    # Check prototypes: with outlier gating, bad candidate should be excluded
    proto_pos, _, meta = mem.get_prototypes("tenant_x", outlier_gating=True)
    assert meta["active_records"] == 1  # Only valid record is included
    assert meta["total_records"] == 2


def test_reranker_budget_progression():
    samples = generate_benchmark_dataset(seed=42)
    sample = samples[0]
    encoder = Frozen256dEmbeddingEncoder(dimensions=256, use_gemma=False)
    extractor = MultiCandidateExtractor(backend="rules")
    cands = extractor.extract_candidates(sample.text, encoder)

    reranker = SGCBindGraphReranker(dimensions=256)
    mem = GraphMemoryStore()

    # K=0 (No support)
    ranked_0 = reranker.rank(cands, mem, "tenant_test", "vendor_hardware")
    assert len(ranked_0) == len(cands)

    # Add 1 support correction
    gold_c = next(c for c in cands if is_exact_match(c, sample.gold))
    rej = [c for c in cands if c != gold_c]
    mem.record_correction("tenant_test", "vendor_hardware", sample.doc_id, gold_c, rej, outlier_gating=True)

    # K=1
    ranked_1 = reranker.rank(cands, mem, "tenant_test", "vendor_hardware")
    assert ranked_1[0][0].candidate_id == gold_c.candidate_id

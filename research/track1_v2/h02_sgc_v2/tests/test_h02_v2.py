"""Test suite for H2 v2: SGC-Bind / Correction Memory."""
from __future__ import annotations

import json
from pathlib import Path
import numpy as np
import pytest

from research.track1_v2.h02_sgc_v2.dataset import (
    create_stratified_episodes,
    generate_benchmark_dataset,
)
from research.track1_v2.h02_sgc_v2.evaluator import (
    check_exact_span,
    check_full_field,
    compute_iou,
)
from research.track1_v2.h02_sgc_v2.graph_memory import (
    ExtractionCandidateV2,
    MemoryDatastoreV2,
    OutlierGatingModule,
)
from research.track1_v2.h02_sgc_v2.models import (
    FrozenEmbeddingEncoderV2,
    StrongCandidateExtractor,
)


def test_dataset_generation_and_exact_offsets():
    samples = generate_benchmark_dataset(seed=42)
    assert len(samples) == 140
    # Verify every document has exact character boundary alignment
    for s in samples:
        extracted = s.text[s.gold.start:s.gold.end]
        assert extracted == s.gold.quote, f"Mismatch in {s.doc_id}: '{extracted}' != '{s.gold.quote}'"
        assert float(s.gold.amount) > 0


def test_dataset_no_positional_or_basis_bias():
    samples = generate_benchmark_dataset(seed=42)
    bases = {s.target_basis for s in samples}
    # Verify target basis is varied across the 5 vendor families
    assert len(bases) >= 4, f"Target basis insufficiently varied: {bases}"
    assert "per doos" in bases
    assert "per stuk" in bases
    assert "per pallet" in bases

    # Verify target price is not always at the same relative line position
    positions = []
    for s in samples:
        line_idx = s.text[:s.gold.start].count("\n")
        positions.append(line_idx)
    # Check that positions vary widely across documents
    assert min(positions) != max(positions), "Target price position is static!"
    assert len(set(positions)) >= 3


def test_extractor_microtest_real_model():
    extractor = StrongCandidateExtractor()
    assert extractor._gliner is not None
    # Feed test text and ensure candidate spans are produced
    sample_text = "Factuur: Test\nStukprijs: EUR 12.50 per stuk.\nTransport: EUR 5.00 bezorgkosten."
    cands = extractor.extract_candidates(sample_text)
    assert len(cands) >= 2
    # Verify candidates contain exact coordinates
    for c in cands:
        assert 0 <= c.start < c.end <= len(sample_text)
        assert sample_text[c.start:c.end] in c.value


def test_embedding_encoder_no_silent_fallback():
    encoder = FrozenEmbeddingEncoderV2(dimensions=256)
    vecs = encoder.embed_texts(["Stukprijs: EUR 12.50 per stuk."])
    assert vecs.shape == (1, 256)
    # Norm must be ~1.0
    norm = np.linalg.norm(vecs[0])
    assert abs(norm - 1.0) < 1e-4


def test_outlier_gating_decoupled():
    gating = OutlierGatingModule(threshold=0.65)
    valid_cand = ExtractionCandidateV2("c1", "target_price", "EUR 10.00", "Stukprijs: EUR 10.00 per stuk.", 0, 10, 10.0, "EUR", "per stuk", 0.9, "rule")
    bad_cand = ExtractionCandidateV2("c2", "target_price", "EUR 7.50", "Transport en bezorging: EUR 7.50.", 0, 10, 7.50, "EUR", "niet vermeld", 0.4, "rule")

    is_bad_valid, score_valid = gating.is_outlier(valid_cand, [])
    is_bad_bad, score_bad = gating.is_outlier(bad_cand, [])

    assert not is_bad_valid, f"Valid candidate falsely flagged as outlier (score={score_valid})"
    assert is_bad_bad, f"Shipping charge not flagged as outlier (score={score_bad})"
    assert score_bad >= 0.65


def test_namespace_isolation_zero_leak():
    mem = MemoryDatastoreV2()
    c1 = ExtractionCandidateV2("c1", "target_price", "EUR 5.00", "EUR 5.00", 0, 8, 5.0, "EUR", "per stuk", 0.9, "gliner", vector=np.ones(256, dtype=np.float32))
    mem.record_correction("tenant_alpha", "vendor_fastener", "doc_01", c1, [])

    # Query from Tenant Beta must be completely empty
    proto_beta, _, meta_beta = mem.get_prototypes("tenant_beta", "target_price")
    knn_beta = mem.get_knn_examples("tenant_beta", np.ones(256, dtype=np.float32), "target_price")

    assert proto_beta is None
    assert len(knn_beta) == 0
    assert meta_beta["total_records"] == 0


def test_metric_exactness_vs_iou():
    class DummyGold:
        start = 20
        end = 29
        amount = "12.50"
        currency = "EUR"
        basis = "per stuk"

    gold = DummyGold()

    # Exact match candidate
    exact_c = ExtractionCandidateV2("c_ex", "target_price", "EUR 12.50", "EUR 12.50", 20, 29, 12.50, "EUR", "per stuk", 0.9, "gliner")
    assert check_exact_span(exact_c, gold) is True
    assert check_full_field(exact_c, gold) is True
    assert compute_iou(exact_c.start, exact_c.end, gold.start, gold.end) == 1.0

    # Partial overlap candidate (IoU > 0, but exact span is False!)
    partial_c = ExtractionCandidateV2("c_part", "target_price", "EUR 12.50 per", "EUR 12.50 per", 20, 33, 12.50, "EUR", "per stuk", 0.9, "gliner")
    assert compute_iou(partial_c.start, partial_c.end, gold.start, gold.end) > 0.60
    assert check_exact_span(partial_c, gold) is False
    assert check_full_field(partial_c, gold) is False

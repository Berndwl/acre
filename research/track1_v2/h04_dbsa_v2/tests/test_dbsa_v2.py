"""Unit tests and microtests for H4 v2: Schema-Matching without Fingerprint Cloning.
"""

from __future__ import annotations

import numpy as np
import pytest
import torch

from research.track1_v2.h04_dbsa_v2.contracts import (
    ColumnDataType,
    PerturbationType,
    SchemaMatchingProblem,
)
from research.track1_v2.h04_dbsa_v2.embeddings import (
    DeterministicFallbackEmbeddingModel,
    cosine_similarity,
)
from research.track1_v2.h04_dbsa_v2.features import (
    compute_distribution_similarity,
    compute_lexical_similarity,
    extract_pair_features,
    profile_column_from_raw_values,
)
from research.track1_v2.h04_dbsa_v2.generator import (
    build_v2_benchmark_suite,
    create_schema_family_definitions,
    generate_independent_schema_problem,
)
from research.track1_v2.h04_dbsa_v2.matchers import (
    EmbeddingOnlyMatcher,
    GatedMLP_LearnedMatcher,
    LexicalTypeBaseline,
    StatsOnlyMatcher,
    StatsPlusEmbedding_Fixed,
    StatsPlusEmbeddingPlusStruct_Fixed,
    Struct_Ablated_CorruptedFK,
)
from research.track1_v2.h04_dbsa_v2.metrics import (
    aggregate_results,
    compute_bootstrap_ci,
    evaluate_predictions,
)
from research.track1_v2.h04_dbsa_v2.models import GatedMLP, train_gated_mlp


def test_microtest_input_sensitivity_and_gold_isolation():
    """Verify input changes affect embeddings and gold labels are strictly isolated."""
    embedder = DeterministicFallbackEmbeddingModel()
    v1, _ = embedder.embed(["Column: customer_id | Type: IDENTIFIER | Values: [CUST-1001]"])
    v2, _ = embedder.embed(["Column: birth_date | Type: DATETIME | Values: [1985-04-12]"])
    sim_self = cosine_similarity(v1[0], v1[0])
    sim_diff = cosine_similarity(v1[0], v2[0])
    assert sim_self > 0.999
    assert sim_diff < sim_self - 0.15, "Embeddings must be sensitive to input content"

    # Verify matchers do not access ground_truth
    families = create_schema_family_definitions()
    prob = generate_independent_schema_problem(
        "Ecommerce_Retail", "orders", families["Ecommerce_Retail"]["tables"]["orders"],
        PerturbationType.CLEAN_SYNONYMS, "train", seed=42
    )
    # Hide ground truth to prove isolation
    gt_backup = prob.ground_truth
    prob.ground_truth = []
    matcher = LexicalTypeBaseline()
    preds, latencies = matcher.match(prob, col_embeddings={})
    assert len(preds) == len(prob.source_table.columns)
    prob.ground_truth = gt_backup


def test_microtest_independent_population_no_fingerprint_cloning():
    """Verify source and target profiles are NOT clones: different sample values and quantiles."""
    families = create_schema_family_definitions()
    prob = generate_independent_schema_problem(
        "Ecommerce_Retail", "orders", families["Ecommerce_Retail"]["tables"]["orders"],
        PerturbationType.CLEAN_SYNONYMS, "train", seed=42
    )

    src_price = prob.source_table.columns["unit_price"]
    tgt_price = prob.target_table.columns["item_cost"]

    assert src_price.sample_values != tgt_price.sample_values, "Target sample values must not be copied from source"
    assert src_price.quantiles != tgt_price.quantiles, "Target quantiles must be computed from independent data"
    assert src_price.total_count != tgt_price.total_count, "Source and target row sample counts must differ"


def test_confusing_twins_isolation():
    """Verify that confusing twin columns are properly defined and flagged."""
    families = create_schema_family_definitions()
    prob = generate_independent_schema_problem(
        "HR_Enterprise", "employees", families["HR_Enterprise"]["tables"]["employees"],
        PerturbationType.CONFUSING_TWINS, "train", seed=42
    )

    ambiguous_gts = [gt for gt in prob.ground_truth if gt.is_relationally_ambiguous]
    assert len(ambiguous_gts) >= 2, "Must identify confusing twin columns in HR table"
    assert any("date" in gt.source_column for gt in ambiguous_gts)


def test_gated_mlp_training_and_forward():
    """Verify Gated MLP forward pass and training loop."""
    model = GatedMLP(input_dim=8, hidden_dim=16)
    x = torch.randn(5, 8)
    out = model(x)
    assert out.shape == (5, 1)
    assert torch.all(out >= 0.0) and torch.all(out <= 1.0)

    families = create_schema_family_definitions()
    prob = generate_independent_schema_problem(
        "Ecommerce_Retail", "orders", families["Ecommerce_Retail"]["tables"]["orders"],
        PerturbationType.CLEAN_SYNONYMS, "train", seed=42
    )
    trained = train_gated_mlp([prob], col_embeddings={}, epochs=5, seed=42)
    assert isinstance(trained, GatedMLP)


def test_all_matchers_execution():
    """Verify all 7 matchers run and return valid metrics."""
    families = create_schema_family_definitions()
    prob = generate_independent_schema_problem(
        "Financial_Banking", "bank_accounts", families["Financial_Banking"]["tables"]["bank_accounts"],
        PerturbationType.CLEAN_SYNONYMS, "dev", seed=42
    )

    embedder = DeterministicFallbackEmbeddingModel()
    src_texts = [c.to_serialized_descriptor() for c in prob.source_table.columns.values()]
    tgt_texts = [c.to_serialized_descriptor() for c in prob.target_table.columns.values()]
    src_embs, _ = embedder.embed(src_texts)
    tgt_embs, _ = embedder.embed(tgt_texts)

    col_embs = {}
    for sc, emb in zip(prob.source_table.column_names, src_embs):
        col_embs[(prob.source_table.name, sc)] = emb
    for tc, emb in zip(prob.target_table.column_names, tgt_embs):
        col_embs[(prob.target_table.name, tc)] = emb

    trained_mlp = train_gated_mlp([prob], col_embs, epochs=5, seed=42)

    matchers = [
        LexicalTypeBaseline(),
        StatsOnlyMatcher(),
        EmbeddingOnlyMatcher(),
        StatsPlusEmbedding_Fixed(),
        StatsPlusEmbeddingPlusStruct_Fixed(),
        GatedMLP_LearnedMatcher(model=trained_mlp),
        Struct_Ablated_CorruptedFK(),
    ]

    for m in matchers:
        preds, lat = m.match(prob, col_embs)
        eval_res = evaluate_predictions(prob, preds, m.name, lat)
        assert eval_res.precision >= 0.0
        assert eval_res.recall >= 0.0
        assert eval_res.f1 >= 0.0


def test_hungarian_vs_sinkhorn_solver():
    """Verify Hungarian vs Sinkhorn solver paths."""
    families = create_schema_family_definitions()
    prob = generate_independent_schema_problem(
        "Ecommerce_Retail", "orders", families["Ecommerce_Retail"]["tables"]["orders"],
        PerturbationType.CLEAN_SYNONYMS, "train", seed=42
    )
    matcher = StatsOnlyMatcher()
    preds_h, _ = matcher.match(prob, {}, solver="hungarian")
    preds_s, _ = matcher.match(prob, {}, solver="sinkhorn")
    assert len(preds_h) == len(preds_s)


def test_bootstrap_confidence_interval():
    """Verify bootstrap confidence interval calculation."""
    vals = [0.85, 0.88, 0.90, 0.92, 0.87, 0.89]
    low, high = compute_bootstrap_ci(vals, n_bootstraps=200, ci=0.95, seed=42)
    assert low <= np.mean(vals) <= high

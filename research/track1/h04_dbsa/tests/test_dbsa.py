"""Unit tests for H4: Distribution- and Structure-Aware Schema Matching (DBSA).
"""

from __future__ import annotations

import pytest

from research.track1.h04_dbsa.contracts import (
    ColumnDataType,
    ColumnMatchGroundTruth,
    ColumnProfile,
    PerturbationType,
    SchemaMatchingProblem,
    TableSchema,
)
from research.track1.h04_dbsa.dataset import (
    build_benchmark_suite,
    create_seed_tables,
    perturb_table,
)
from research.track1.h04_dbsa.embeddings import (
    DeterministicFallbackEmbeddingModel,
    cosine_similarity,
    normalize_vector,
)
from research.track1.h04_dbsa.features import (
    char_ngram_jaccard,
    compute_distribution_similarity,
    compute_lexical_similarity,
    compute_relational_context_similarity,
    compute_type_compatibility,
    normalized_levenshtein_similarity,
    tokenize_name,
)
from research.track1.h04_dbsa.matchers import (
    DBSA_HybridMatcher,
    DBSA_StructMatcher,
    FrozenEmbeddingsMatcher,
    NamesOnlyMatcher,
    StatsOnlyMatcher,
)
from research.track1.h04_dbsa.metrics import aggregate_results, evaluate_predictions


def test_tokenize_and_lexical_similarity():
    tokens = tokenize_name("customer_order_id")
    assert tokens == ["customer", "order", "id"]

    tokens_camel = tokenize_name("CustomerOrderId")
    assert tokens_camel == ["customer", "order", "id"]

    sim_identical = compute_lexical_similarity("user_id", "user_id")
    assert sim_identical == 1.0

    sim_close = compute_lexical_similarity("customer_id", "cust_id")
    assert sim_close > 0.50

    sim_far = compute_lexical_similarity("customer_id", "gross_salary")
    assert sim_far < 0.25


def test_distribution_similarity():
    col1 = ColumnProfile(
        name="price_eur",
        table_name="t1",
        data_type=ColumnDataType.FLOAT,
        total_count=100,
        null_count=0,
        null_ratio=0.0,
        unique_count=80,
        unique_ratio=0.8,
        min_val=10.0,
        max_val=100.0,
        mean_val=50.0,
        quantiles=[15.0, 30.0, 50.0, 70.0, 90.0],
    )
    col2 = ColumnProfile(
        name="cost_usd",
        table_name="t2",
        data_type=ColumnDataType.FLOAT,
        total_count=100,
        null_count=0,
        null_ratio=0.0,
        unique_count=82,
        unique_ratio=0.82,
        min_val=12.0,
        max_val=105.0,
        mean_val=52.0,
        quantiles=[16.0, 31.0, 51.0, 72.0, 92.0],
    )
    col_str = ColumnProfile(
        name="country_code",
        table_name="t3",
        data_type=ColumnDataType.CATEGORICAL,
        total_count=100,
        null_count=10,
        null_ratio=0.1,
        unique_count=5,
        unique_ratio=0.05,
        avg_str_length=2.0,
        frequent_tokens=["de", "nl", "fr"],
    )

    sim_num = compute_distribution_similarity(col1, col2)
    assert sim_num > 0.70

    sim_diff = compute_distribution_similarity(col1, col_str)
    assert sim_diff < 0.40


def test_deterministic_embedding_provider():
    embedder = DeterministicFallbackEmbeddingModel(dimension=64)
    v1 = embedder.embed(["customer identifier"])[0]
    v2 = embedder.embed(["client identification"])[0]
    v3 = embedder.embed(["annual salary payment in euros"])[0]

    assert len(v1) == 64
    sim_sem = cosine_similarity(v1, v2)
    sim_diff = cosine_similarity(v1, v3)
    assert sim_sem > sim_diff


def test_matcher_hungarian_and_unmatched():
    seeds = create_seed_tables()
    _, _, src_table = seeds["ecommerce_customers"]
    tgt_table, gt = perturb_table(src_table, PerturbationType.CLEAN_SYNONYMS)

    problem = SchemaMatchingProblem(
        problem_id="test_prob",
        domain="Ecommerce_Retail",
        perturbation=PerturbationType.CLEAN_SYNONYMS,
        source_table=src_table,
        target_table=tgt_table,
        ground_truth=gt,
        split="test",
    )

    matcher = NamesOnlyMatcher(unmatched_threshold=0.30)
    predictions, latency_ms = matcher.match(problem)

    assert len(predictions) == len(src_table.columns)
    assert latency_ms > 0.0

    eval_res = evaluate_predictions(problem, predictions, matcher.name, latency_ms)
    assert eval_res.precision > 0.0
    assert eval_res.recall > 0.0
    assert eval_res.f1 > 0.0


def test_benchmark_suite_integrity():
    problems = build_benchmark_suite()
    assert len(problems) > 0

    splits = {p.split for p in problems}
    assert "train" in splits
    assert "dev" in splits
    assert "test_in_domain" in splits
    assert "test_out_of_domain" in splits

    # Verify seed isolation: all problems sharing the same source table base name
    # must have the exact same split
    table_splits = {}
    for p in problems:
        tname = p.source_table.name
        if tname in table_splits:
            assert table_splits[tname] == p.split, f"Leak detected for table {tname}"
        else:
            table_splits[tname] = p.split


def test_opaque_stripped_scenario_ablation():
    seeds = create_seed_tables()
    _, _, src_table = seeds["ecommerce_customers"]
    tgt_table, gt = perturb_table(src_table, PerturbationType.OPAQUE_STRIPPED)

    problem = SchemaMatchingProblem(
        problem_id="opaque_prob",
        domain="Ecommerce_Retail",
        perturbation=PerturbationType.OPAQUE_STRIPPED,
        source_table=src_table,
        target_table=tgt_table,
        ground_truth=gt,
        split="test",
    )

    embedder = DeterministicFallbackEmbeddingModel()
    m_names = NamesOnlyMatcher()
    m_stats = StatsOnlyMatcher()
    m_struct = DBSA_StructMatcher(embedding_model=embedder)

    preds_names, lat_n = m_names.match(problem)
    preds_stats, lat_s = m_stats.match(problem)
    preds_struct, lat_st = m_struct.match(problem)

    eval_names = evaluate_predictions(problem, preds_names, m_names.name, lat_n)
    eval_stats = evaluate_predictions(problem, preds_stats, m_stats.name, lat_s)
    eval_struct = evaluate_predictions(problem, preds_struct, m_struct.name, lat_st)

    # In opaque stripped headers (col_0, col_1, ...), NamesOnly must collapse near 0
    assert eval_names.f1 <= 0.20
    # StatsOnly and Struct must retain significantly higher signal
    assert eval_stats.f1 > eval_names.f1
    assert eval_struct.f1 > eval_names.f1


def test_many_to_one_and_unmatched_edges():
    seeds = create_seed_tables()
    _, _, src_table = seeds["ecommerce_customers"]
    tgt_table, gt = perturb_table(src_table, PerturbationType.STRUCTURAL_VARIATION)

    problem = SchemaMatchingProblem(
        problem_id="struct_prob",
        domain="Ecommerce_Retail",
        perturbation=PerturbationType.STRUCTURAL_VARIATION,
        source_table=src_table,
        target_table=tgt_table,
        ground_truth=gt,
        split="test",
    )

    embedder = DeterministicFallbackEmbeddingModel()
    m_struct = DBSA_StructMatcher(embedding_model=embedder)

    preds_1to1, lat_1 = m_struct.match(problem, mode="one-to-one")
    preds_mto1, lat_m = m_struct.match(problem, mode="many-to-one")

    eval_1to1 = evaluate_predictions(problem, preds_1to1, m_struct.name, lat_1)
    eval_mto1 = evaluate_predictions(problem, preds_mto1, m_struct.name, lat_m)

    assert eval_1to1.f1 > 0.0
    assert eval_mto1.f1 > 0.0
    assert eval_1to1.true_negatives_unmatched >= 0

    agg = aggregate_results([eval_1to1, eval_mto1])
    assert agg["n_problems"] == 2
    assert "f1" in agg
    assert "precision" in agg


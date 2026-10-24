"""Unit and integration tests for H9 Graph-NLI research track."""
from __future__ import annotations

import json
from pathlib import Path
import pytest

from research.track1.h09_nli.contracts import (
    ComparisonLabel,
    ConflictTestCase,
    SourceFragment,
)
from research.track1.h09_nli.dataset import (
    generate_extended_dataset,
    load_dataset_manifest,
    save_dataset_manifest,
)
from research.track1.h09_nli.comparators import (
    ExactStringComparator,
    NormalizedRuleComparator,
    EmbeddingCosineComparator,
    CrossEncoderWithoutContext,
    GraphNLIAttributeConditioned,
)
from research.track1.h09_nli.evaluator import calculate_metrics, evaluate_comparator
from research.track1.h09_nli.graph_bridge import build_conflict_graph


@pytest.fixture
def sample_cases():
    return generate_extended_dataset()


def test_dataset_splits_and_integrity(sample_cases):
    assert len(sample_cases) >= 100
    train = [c for c in sample_cases if c.split == "train"]
    dev = [c for c in sample_cases if c.split == "dev"]
    test = [c for c in sample_cases if c.split == "test"]

    assert len(train) >= 30
    assert len(dev) >= 15
    assert len(test) >= 50

    # Ensure all labels exist in test set
    test_labels = {c.ground_truth for c in test}
    assert ComparisonLabel.CONTRADICTS in test_labels
    assert ComparisonLabel.ENTAILS in test_labels
    assert ComparisonLabel.TEMPORAL_UPDATE in test_labels
    assert ComparisonLabel.COMPLEMENTARY_UNIT in test_labels


def test_exact_string_baseline_has_high_false_alarms(sample_cases):
    comp = ExactStringComparator()
    test_cases = [c for c in sample_cases if c.split == "test"]
    metrics, _ = evaluate_comparator(comp, test_cases)
    # Naive strings must have a massive false alarm rate (> 80%) on non-conflicts
    assert metrics.false_alarm_rate > 0.80


def test_embedding_cosine_fails_on_negation_contradictions():
    comp = EmbeddingCosineComparator(threshold=0.80)
    # Direct contradiction with high token overlap
    tc = ConflictTestCase(
        id="test_sim_clash",
        category="negation",
        split="test",
        attribute="availability",
        attribute_description="Voorraad",
        entity="Widget X",
        claim_a=SourceFragment(doc_id="d1", quote="Het product is direct leverbaar uit voorraad."),
        claim_b=SourceFragment(doc_id="d2", quote="Het product is niet direct leverbaar uit voorraad."),
        ground_truth=ComparisonLabel.CONTRADICTS,
        explanation="Contradiction due to 'niet'",
    )
    pred = comp.compare(tc)
    # Due to high token overlap (~90%), cosine similarity is high, failing to catch the contradiction!
    raw_sim = pred.raw_details.get("cosine_similarity", 1.0)
    assert raw_sim > 0.80, f"Expected high cosine similarity on negation pair, got {raw_sim}"


def test_vat_mathematical_consistency():
    comp = GraphNLIAttributeConditioned()
    # 100 excl 21% VAT vs 121 incl VAT -> ENTAILS
    tc_vat_entails = ConflictTestCase(
        id="vat_ok",
        category="vat",
        split="test",
        attribute="price",
        attribute_description="Prijs",
        entity="Service Y",
        claim_a=SourceFragment(doc_id="d1", quote="Prijs: € 100,- excl. 21% btw."),
        claim_b=SourceFragment(doc_id="d2", quote="Factuur: € 121,00 incl. btw."),
        ground_truth=ComparisonLabel.ENTAILS,
        explanation="100 * 1.21 = 121",
    )
    pred_entails = comp.compare(tc_vat_entails)
    assert pred_entails.predicted_label == ComparisonLabel.ENTAILS
    assert not pred_entails.is_conflict

    # 100 excl vs 100 incl -> CONTRADICTS
    tc_vat_clash = ConflictTestCase(
        id="vat_bad",
        category="vat",
        split="test",
        attribute="price",
        attribute_description="Prijs",
        entity="Service Y",
        claim_a=SourceFragment(doc_id="d1", quote="Prijs: € 100,- excl. btw."),
        claim_b=SourceFragment(doc_id="d2", quote="Prijs: € 100,- incl. btw."),
        ground_truth=ComparisonLabel.CONTRADICTS,
        explanation="Identical nominal price with conflicting VAT",
    )
    pred_clash = comp.compare(tc_vat_clash)
    assert pred_clash.predicted_label == ComparisonLabel.CONTRADICTS
    assert pred_clash.is_conflict


def test_temporal_validity_distinction():
    comp = GraphNLIAttributeConditioned()
    tc_temporal = ConflictTestCase(
        id="tmp_ok",
        category="temporal_validity",
        split="test",
        attribute="retail_price",
        attribute_description="Prijs historie",
        entity="Gadget Z",
        claim_a=SourceFragment(doc_id="d1", quote="Adviesprijs in 2022: € 499,-", timestamp="2022-01-01"),
        claim_b=SourceFragment(doc_id="d2", quote="Adviesprijs in 2026: € 549,-", timestamp="2026-01-01"),
        ground_truth=ComparisonLabel.TEMPORAL_UPDATE,
        explanation="Price changed over distinct years",
    )
    pred = comp.compare(tc_temporal)
    assert pred.predicted_label == ComparisonLabel.TEMPORAL_UPDATE
    assert not pred.is_conflict


def test_packaging_unit_distinction():
    comp = GraphNLIAttributeConditioned()
    tc_unit = ConflictTestCase(
        id="unit_ok",
        category="packaging_units",
        split="test",
        attribute="bulk_tier",
        attribute_description="Verpakking",
        entity="Item W",
        claim_a=SourceFragment(doc_id="d1", quote="Prijs: € 2,00 per stuk los verkocht."),
        claim_b=SourceFragment(doc_id="d2", quote="Prijs: € 18,00 per doos van 10 stuks."),
        ground_truth=ComparisonLabel.COMPLEMENTARY_UNIT,
        explanation="Piece vs bulk box",
    )
    pred = comp.compare(tc_unit)
    assert pred.predicted_label == ComparisonLabel.COMPLEMENTARY_UNIT
    assert not pred.is_conflict


def test_graph_bridge_integrity():
    case = ConflictTestCase(
        id="graph_test_01",
        category="negation",
        split="test",
        attribute="stock_status",
        attribute_description="Voorraadstatus",
        entity="Test Product",
        claim_a=SourceFragment(doc_id="doc1", quote="Op voorraad leverbaar.", timestamp="2026-10-01"),
        claim_b=SourceFragment(doc_id="doc2", quote="Niet op voorraad.", timestamp="2026-10-01"),
        ground_truth=ComparisonLabel.CONTRADICTS,
        explanation="Direct stock contradiction",
    )
    comp = GraphNLIAttributeConditioned()
    pred = comp.compare(case)
    graph = build_conflict_graph(case, pred, comp.name)

    # Verify nodes
    node_ids = set(graph.nodes.keys())
    assert f"entity_{case.id}" in node_ids
    assert f"attr_{case.id}_{case.attribute}" in node_ids
    assert f"cand_{case.id}_a" in node_ids
    assert f"cand_{case.id}_b" in node_ids
    assert f"frag_{case.id}_a" in node_ids
    assert f"frag_{case.id}_b" in node_ids

    # Verify source fragments are unchanged and marked SOURCE_DOCUMENT
    frag_a = graph.nodes[f"frag_{case.id}_a"]
    assert frag_a.value == case.claim_a.quote
    assert frag_a.attributes["quote"] == case.claim_a.quote

    # Verify CONFLICTS_WITH edge has research provenance
    conflict_edges = [
        e for e in graph.edges
        if str(e.relation) == "CONFLICTS_WITH"
    ]
    assert len(conflict_edges) == 1
    edge = conflict_edges[0]
    assert edge.provenance == "MACHINE_PROPOSAL"
    assert edge.attributes["scope"] == "research_proposal_not_ground_truth"
    assert edge.attributes["independent_truth_verified"] is False


def test_evaluator_metrics_calculation():
    cases = [
        ConflictTestCase(
            id="1", category="cat", split="test", attribute="a", attribute_description="d", entity="e",
            claim_a=SourceFragment("d1", "q1"), claim_b=SourceFragment("d2", "q2"),
            ground_truth=ComparisonLabel.CONTRADICTS, explanation="exp"
        ),
        ConflictTestCase(
            id="2", category="cat", split="test", attribute="a", attribute_description="d", entity="e",
            claim_a=SourceFragment("d1", "q1"), claim_b=SourceFragment("d2", "q2"),
            ground_truth=ComparisonLabel.ENTAILS, explanation="exp"
        ),
    ]
    from research.track1.h09_nli.contracts import ComparatorPrediction
    preds = [
        ComparatorPrediction(ComparisonLabel.CONTRADICTS, 1.0, True, "rat", 1.0),
        ComparatorPrediction(ComparisonLabel.ENTAILS, 1.0, False, "rat", 1.0),
    ]
    metrics = calculate_metrics(cases, preds)
    assert metrics.accuracy_4class == 1.0
    assert metrics.missed_conflict_rate == 0.0
    assert metrics.false_alarm_rate == 0.0

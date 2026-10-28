"""Comprehensive test suite for Track 1 H9 v2."""
from __future__ import annotations

import json
from pathlib import Path
import sys
import pytest

# Ensure repository root and src are on sys.path
SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parents[3]
if str(REPO_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "src"))
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from research.track1_v2.h09_nli_v2.contracts import (
    ComparisonLabel,
    ComparatorPredictionV2,
    ConflictTestCaseV2,
    SourceFragment,
)
from research.track1_v2.h09_nli_v2.dataset import (
    build_raw_v2_test_cases,
    save_v2_dataset,
    load_v2_dataset,
)
from research.track1_v2.h09_nli_v2.comparators import (
    ExactStringBaseline,
    NormalizedRulesBaseline,
    EmbeddingRetrievalCosineBaseline,
    NeuralNLIUnconditioned,
    NeuralNLIAttributeConditioned,
    GuardsNLIHybrid,
)
from research.track1_v2.h09_nli_v2.evaluator import (
    calculate_metrics_v2,
    compute_paired_difference_ci,
)
from research.track1_v2.h09_nli_v2.graph_bridge import build_conflict_graph_v2


def test_phase_a_microtest_real_neural_deberta():
    """Verify genuine neural inference altering prediction with differing inputs."""
    model = NeuralNLIUnconditioned(device="cpu")
    model.warmup()

    # Case 1: Identical sentences -> entailment
    case_entail = ConflictTestCaseV2(
        id="micro_1",
        category="negation",
        attribute="warranty_coverage",
        attribute_description="Warranty coverage",
        entity="Widget Co",
        claim_a=SourceFragment(doc_id="d1", quote="The product is covered under full 2-year warranty."),
        claim_b=SourceFragment(doc_id="d2", quote="The product is covered under full 2-year warranty."),
        ground_truth=ComparisonLabel.ENTAILS,
        explanation="Identical claims",
        adjudication_rule="test",
    )
    pred_entail = model.compare(case_entail)
    assert pred_entail.predicted_label == ComparisonLabel.ENTAILS
    assert pred_entail.confidence > 0.5
    assert "probs" in pred_entail.raw_details

    # Case 2: Direct negation -> contradiction
    case_contra = ConflictTestCaseV2(
        id="micro_2",
        category="negation",
        attribute="warranty_coverage",
        attribute_description="Warranty coverage",
        entity="Widget Co",
        claim_a=SourceFragment(doc_id="d1", quote="The product is covered under warranty."),
        claim_b=SourceFragment(doc_id="d2", quote="The product is NOT covered under warranty."),
        ground_truth=ComparisonLabel.CONTRADICTS,
        explanation="Direct negation",
        adjudication_rule="test",
    )
    pred_contra = model.compare(case_contra)
    assert pred_contra.predicted_label == ComparisonLabel.CONTRADICTS
    assert pred_contra.confidence > 0.5

    # Check that model probabilities actually differ between the two inputs
    probs_entail = pred_entail.raw_details["probs"]
    probs_contra = pred_contra.raw_details["probs"]
    assert probs_entail != probs_contra, "Neural outputs must differ for differing premise/hypothesis inputs"


def test_dataset_integrity_and_splits():
    """Verify dataset construction, splits, and adjudication completeness."""
    cases = build_raw_v2_test_cases()
    assert len(cases) == 130, f"Expected 130 cases, got {len(cases)}"

    splits = {c.split for c in cases}
    assert splits == {"train", "dev", "test"}

    train_ids = {c.id for c in cases if c.split == "train"}
    dev_ids = {c.id for c in cases if c.split == "dev"}
    test_ids = {c.id for c in cases if c.split == "test"}

    assert len(train_ids.intersection(dev_ids)) == 0, "Train and dev splits must be disjoint"
    assert len(train_ids.intersection(test_ids)) == 0, "Train and test splits must be disjoint"
    assert len(dev_ids.intersection(test_ids)) == 0, "Dev and test splits must be disjoint"

    # Verify all 5 target labels are present in the test split
    test_labels = {c.ground_truth for c in cases if c.split == "test"}
    for label in ComparisonLabel:
        assert label in test_labels, f"Label {label} missing from test split"


def test_dataset_serialization(tmp_path):
    """Test saving and loading dataset json and split manifest."""
    cases = build_raw_v2_test_cases()[:10]
    manifest = save_v2_dataset(cases, tmp_path)

    assert (tmp_path / "dataset.json").exists()
    assert (tmp_path / "split-manifest.json").exists()
    assert manifest["total_cases"] == 10

    loaded = load_v2_dataset(tmp_path / "dataset.json")
    assert len(loaded) == 10
    assert loaded[0].id == cases[0].id
    assert loaded[0].ground_truth == cases[0].ground_truth


def test_normalized_rules_comparator():
    """Verify deterministic rule comparator behavior on currency, dates, and units."""
    rules = NormalizedRulesBaseline()
    rules.warmup()

    # Temporal update test
    case_temporal = ConflictTestCaseV2(
        id="test_temp",
        category="temporal_validity",
        attribute="ceo",
        attribute_description="Chief Executive Officer",
        entity="Acme Corp",
        claim_a=SourceFragment(doc_id="d1", quote="In 2021, Alice was CEO.", timestamp="2021-01-01"),
        claim_b=SourceFragment(doc_id="d2", quote="As of 2024, Bob became CEO.", timestamp="2024-01-01"),
        ground_truth=ComparisonLabel.TEMPORAL_UPDATE,
        explanation="Temporal progression",
        adjudication_rule="temporal",
    )
    pred_temp = rules.compare(case_temporal)
    assert pred_temp.predicted_label == ComparisonLabel.TEMPORAL_UPDATE
    assert pred_temp.is_conflict is False

    # Complementary unit test
    case_unit = ConflictTestCaseV2(
        id="test_unit",
        category="packaging_units",
        attribute="packaging",
        attribute_description="Packaging details",
        entity="Widget Pack",
        claim_a=SourceFragment(doc_id="d1", quote="Sold in a 6-pack box."),
        claim_b=SourceFragment(doc_id="d2", quote="Pallet of 120 units available for wholesale."),
        ground_truth=ComparisonLabel.COMPLEMENTARY_UNIT,
        explanation="Packaging units",
        adjudication_rule="unit",
    )
    pred_unit = rules.compare(case_unit)
    assert pred_unit.predicted_label == ComparisonLabel.COMPLEMENTARY_UNIT
    assert pred_unit.is_conflict is False


def test_evaluator_zero_denominator_and_metrics():
    """Verify evaluator handles edge cases without division-by-zero."""
    cases = [
        ConflictTestCaseV2(
            id="c1",
            category="negation",
            attribute="a",
            attribute_description="a",
            entity="e",
            claim_a=SourceFragment(doc_id="d1", quote="A"),
            claim_b=SourceFragment(doc_id="d2", quote="B"),
            ground_truth=ComparisonLabel.CONTRADICTS,
            explanation="",
            adjudication_rule="",
        )
    ]
    preds = [
        ComparatorPredictionV2(
            predicted_label=ComparisonLabel.CONTRADICTS,
            confidence=0.9,
            is_conflict=True,
            rationale="test",
            latency_ms=1.5,
        )
    ]

    metrics = calculate_metrics_v2(cases, preds, n_bootstrap=10)
    assert metrics.total_samples == 1
    assert metrics.true_conflicts == 1
    assert metrics.true_non_conflicts == 0
    assert metrics.false_alarms == 0
    # false_alarm_rate should be 0.0 because true_non_conflicts is 0
    assert metrics.false_alarm_rate == 0.0
    assert metrics.missed_conflict_rate == 0.0
    assert metrics.accuracy_5class == 1.0


def test_canonical_graph_bridge():
    """Verify CanonicalSemanticGraph generation and provenance compliance."""
    case = ConflictTestCaseV2(
        id="graph_test_1",
        category="negation",
        attribute="accreditation",
        attribute_description="Accreditation status",
        entity="Hospital XYZ",
        claim_a=SourceFragment(doc_id="doc_a", quote="The hospital is fully accredited.", timestamp="2024-01-01"),
        claim_b=SourceFragment(doc_id="doc_b", quote="The hospital lost its accreditation.", timestamp="2024-01-01"),
        ground_truth=ComparisonLabel.CONTRADICTS,
        explanation="Direct contradiction",
        adjudication_rule="test",
    )
    pred = ComparatorPredictionV2(
        predicted_label=ComparisonLabel.CONTRADICTS,
        confidence=0.95,
        is_conflict=True,
        rationale="Strong contradiction detected",
        latency_ms=15.2,
        model_id="cross-encoder/nli-deberta-v3-small",
    )

    graph = build_conflict_graph_v2(case, pred, "neural_nli_attribute_conditioned")
    graph_dict = graph.to_dict()

    assert "nodes" in graph_dict
    assert "edges" in graph_dict
    assert graph_dict["metadata"]["comparator"] == "neural_nli_attribute_conditioned"
    assert graph_dict["metadata"]["model_id"] == "cross-encoder/nli-deberta-v3-small"

    # Find the CONFLICTS_WITH edge
    conflict_edges = [e for e in graph_dict["edges"] if e.get("relation") == "CONFLICTS_WITH"]
    assert len(conflict_edges) == 1
    c_edge = conflict_edges[0]
    assert c_edge["provenance"] == "MACHINE_PROPOSAL"
    assert c_edge["attributes"]["scope"] == "research_proposal_not_ground_truth"
    assert c_edge["attributes"]["independent_truth_verified"] is False

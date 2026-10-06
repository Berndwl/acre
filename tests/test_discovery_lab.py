"""Dependency-free contract tests for ACRE-DP."""

from src.acre.discovery_lab.contracts import CandidateRegime, DiscoveryProvenance, EpistemicState, FailureType
from src.acre.discovery_lab.lab import DISCOVERY_LAB


def test_catalog_contains_six_separate_playgrounds():
    assert [x["slug"] for x in DISCOVERY_LAB.catalog()] == ["unsupervised", "perception", "cs2", "active-perception", "rl-teacher", "world-model"]


def test_candidate_regime_is_unverified_by_default():
    regime = CandidateRegime("R7", "HDBSCAN", 12, {}, [])
    assert regime.provenance == DiscoveryProvenance.CLUSTER_DISCOVERED.value
    assert regime.epistemic_state == EpistemicState.UNKNOWN.value
    assert regime.semantic_label is None


def test_unsupervised_compares_required_methods_without_semantic_promotion():
    result = DISCOVERY_LAB.evaluate("unsupervised", [1, 7])
    assert {x["condition"] for x in result["conditions"]} == {"K_MEANS", "AGGLOMERATIVE", "HDBSCAN"}
    assert all(x["semantic_label"] is None for x in result["candidate_regimes"])
    assert result["core_modified"] is False


def test_active_perception_has_all_four_conditions():
    result = DISCOVERY_LAB.evaluate("active-perception", list(range(1, 11)))
    assert len(result["conditions"]) == 4
    assert result["primary_metric"] == "OBSERVATIONS_TO_CORRECT_IDENTIFICATION"


def test_missing_cs2_demo_never_produces_scores():
    result = DISCOVERY_LAB.evaluate("cs2")
    assert result["status"] == "BLOCKED_MISSING_DEMO_DATA"
    assert result["conditions"] == []


def test_failure_taxonomy_includes_first_phase_failures():
    names = {x.value for x in FailureType}
    assert {"CLUSTER_NOT_STABLE", "VISION_OVERTRUST", "ACTIVE_PERCEPTION_BAD_VIEW", "WORLD_MODEL_OVERTRUST"} <= names

"""Focused scientific-contract tests for ACRE-LDIG v0.2."""

from src.acre.discovery_lab.contracts import FailureType, LatentRegime
from src.acre.discovery_lab.ldig_experiments import _hard_latent_dataset, run_information_gain_v2


def test_hard_dataset_contains_required_adversarial_structures():
    data=_hard_latent_dataset(101)
    assert data["features"].shape==(480,17)
    assert "decision_irrelevant_style" in data["labels"]
    assert data["labels"].count("control_high_speed")>50  # recurrence
    assert len(set(data["parents"]))>=3


def test_latent_regime_is_unverified_and_layer_local():
    regime=LatentRegime("R4","HDBSCAN","ae-v1",10,{"f0":.2},["e1"])
    assert regime.causal_status=="UNVERIFIED"
    assert regime.decision_utility==0.0


def test_anti_greedy_voi_beats_confidence_and_entropy():
    result=run_information_gain_v2(range(201,221))
    rows={x["condition"]:x for x in result["conditions"]}
    assert rows["P4_ACRE_VOI"]["mean_total_cost"]<rows["P1_GREEDY_CONFIDENCE"]["mean_total_cost"]
    assert rows["P4_ACRE_VOI"]["mean_total_cost"]<rows["P2_GREEDY_ENTROPY"]["mean_total_cost"]
    assert result["multi_step"] is True


def test_extended_failure_taxonomy_is_present():
    names={x.value for x in FailureType}
    assert {"DECISION_IRRELEVANT_CLUSTER","GREEDY_EQUIVALENCE","TEACHER_TARGET_INVALID","REAL_INTERACTION_NOT_REDUCED","DISCOVERY_DOES_NOT_HELP_TEACHER"}<=names

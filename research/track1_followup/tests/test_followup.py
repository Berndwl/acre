"""Tests for ACRE Research Track 1 Follow-up."""
from __future__ import annotations

import json
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[3]
FOLLOWUP_DIR = ROOT / "research/track1_followup"


def test_fase1_metrics_integrity():
    p = FOLLOWUP_DIR / "fase1_corrected_metrics.json"
    assert p.is_file(), "fase1_corrected_metrics.json missing"
    data = json.loads(p.read_text(encoding="utf-8"))
    audits = data["audits"]

    # H1
    h1 = audits["h01"]
    assert h1["generative_baseline_autopsy"]["candidate_truncation_to_12"] is True
    assert h1["latency_audit"]["warm_batch1_mean_ms"] > 0
    assert h1["latency_audit"]["cache_hit_mean_ms"] < h1["latency_audit"]["warm_batch1_mean_ms"]

    # H4
    h4 = audits["h04"]
    assert h4["representation_used"]["is_pretrained_embedding"] is False
    assert "deterministic_feature_hasher_256" in h4["representation_used"]["declared_model_id"]
    assert h4["component_assessment"]["structural_gnn"]["structural_added_value_pp"] == 0.0

    # H5
    h5 = audits["h05"]
    assert h5["export_fixes"]["corrected_n_comp1"] == 48
    assert h5["export_fixes"]["corrected_n_comp2"] == 16
    assert h5["evaluation_integrity"]["gold_candidate_injection_present"] is True

    # H11
    h11 = audits["h11"]
    assert h11["corrected_risk_claims"]["dual_gate"]["actual_selective_risk_pct"] > 50.0
    assert h11["corrected_risk_claims"]["zero_denominator_fix"]["corrected_selective_risk"] is None
    assert h11["replay_interval"]["crosses_zero"] is True

    # H12
    h12 = audits["h12"]
    assert h12["runtime_measurement_correction"]["actual_socket_emitted_tokens"] == 1
    assert h12["sample_size_precision"]["n_test_scenarios"] == 20


def test_fase2_h5_adapter_and_contract():
    contract_p = FOLLOWUP_DIR / "external_web_contract.json"
    assert contract_p.is_file()
    contract = json.loads(contract_p.read_text(encoding="utf-8"))
    assert contract["title"] == "AcreExternalWebExtractionContract"

    metrics_p = FOLLOWUP_DIR / "fase2_h5_metrics.json"
    assert metrics_p.is_file()
    metrics = json.loads(metrics_p.read_text(encoding="utf-8"))
    honest = metrics["results"]["honest_no_injection"]
    assert honest["Text_Plus_Geometry"]["mutated_grounded_acc"] > honest["DOM_Rules"]["mutated_grounded_acc"]
    assert honest["Text_Plus_Geometry"]["visually_ambiguous_acc"] > 0.90


def test_fase3_h2_adapter_and_audit():
    contract_p = FOLLOWUP_DIR / "human_correction_contract.json"
    assert contract_p.is_file()

    metrics_p = FOLLOWUP_DIR / "fase3_h2_metrics.json"
    assert metrics_p.is_file()
    metrics = json.loads(metrics_p.read_text(encoding="utf-8"))
    assert metrics["real_corrections_data_audit"]["has_verifiable_manual_text_corrections"] is False
    comp = metrics["benchmark_evaluation"]["comparison_table"]
    assert comp["prototypes_gated (RECOMMENDED)"]["gain_0_to_5_pp"] == 33.3
    assert comp["sgc_graph_gated"]["graph_added_value_pp"] == 0.0


def test_fase4_h10_dynamic_topology_parity():
    metrics_p = FOLLOWUP_DIR / "fase4_h10_metrics.json"
    assert metrics_p.is_file()
    metrics = json.loads(metrics_p.read_text(encoding="utf-8"))
    coop = metrics["cooperative_benchmark_53_tasks"]

    dyn = coop["DynamicTopological_DependencyAware"]
    stat = coop["Static_DependencyAware"]
    form = coop["FixedOrder_FormLayout"]
    voi = coop["CostAware_VoI"]

    # Dynamic topological DAG achieves exact parity with static
    assert dyn["accuracy_rate"] == stat["accuracy_rate"] == 1.0
    assert dyn["mean_cost"] == stat["mean_cost"] == 1.69

    # Topological strictly outperforms form layout and VoI
    assert dyn["accuracy_rate"] > form["accuracy_rate"]
    assert dyn["mean_cost"] < form["mean_cost"]
    assert dyn["accuracy_rate"] > voi["accuracy_rate"]


def test_h10_selector_is_an_explicit_acyclic_dag():
    from research.track1_followup.fase4_h10_validation import DynamicTopologicalSelector
    from research.track1_followup.fase4_h10_validation import get_domain_catalog

    fields, schemas = get_domain_catalog()
    selector = DynamicTopologicalSelector(schemas, fields)
    assert selector.has_cycle is False
    assert selector.dependency_edges
    assert all(isinstance(parents, list) for parents in selector.dependency_edges.values())

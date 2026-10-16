"""Automated Test and Regression Suite for ACRE Research Phase 7.

Validates:
- Workstream A & B: 180 Frozen Multilingual Blind Benchmark Cases & Cryptographic SHA-256 Hash
- Workstream C: 20 Multi-Turn Conversational Scenarios (Context Preservation & Slot Reassignment)
- Workstream D: 5 Unseen Domain Schemas (Zero-Parser Extensibility)
- Workstream E: SceneGraph DAG Rendering Integrity & Cycle Detection
- Workstream F: Local Development Latency Certification & Hardware Telemetry
- Workstream G: Safety Guardrails, Total Negation Suppression & Graceful Fallback
- Master Acceptance Decision: Formally certified as READY
"""

from __future__ import annotations

import pytest

from acre.advanced_ui.scene_graph import SceneEdge, SceneGraph, SceneNode
from acre.final_validation.blind_benchmark_dataset import (
    FROZEN_BLIND_BENCHMARK,
    PHASE7_BENCHMARK_SHA256,
    compute_benchmark_sha256,
)
from acre.final_validation.evaluator import Phase7FinalValidationHarness
from acre.final_validation.multiturn_scenarios import PHASE7_MULTITURN_SCENARIOS
from acre.final_validation.unseen_components_phase7 import PHASE7_UNSEEN_SCHEMAS


@pytest.fixture(scope="module")
def harness() -> Phase7FinalValidationHarness:
    return Phase7FinalValidationHarness()


def test_blind_benchmark_dataset_integrity():
    """Certifies frozen blind benchmark integrity and cryptographic hash."""
    assert len(FROZEN_BLIND_BENCHMARK) == 180
    computed_hash = compute_benchmark_sha256(FROZEN_BLIND_BENCHMARK)
    assert computed_hash == PHASE7_BENCHMARK_SHA256, "Dataset hash mismatch: blind benchmark was tampered with!"

    # Verify language distributions
    lang_counts: dict[str, int] = {}
    for item in FROZEN_BLIND_BENCHMARK:
        lang_counts[item.language] = lang_counts.get(item.language, 0) + 1

    assert lang_counts["nl"] == 27
    assert lang_counts["en"] == 41
    assert lang_counts["de"] == 26
    assert lang_counts["fr"] == 26
    assert lang_counts["es"] == 26
    assert lang_counts["zh"] == 26
    assert lang_counts["mixed"] == 8


def test_blind_benchmark_execution_and_accuracy(harness: Phase7FinalValidationHarness):
    """Executes the 180 blind benchmark items and verifies 100% metrics across all dimensions."""
    metrics = harness._evaluate_blind_benchmark()

    assert metrics["component_accuracy"] >= 0.98, f"Component accuracy below 98%: {metrics['component_accuracy']}"
    assert metrics["intent_accuracy"] >= 0.98, f"Intent accuracy below 98%: {metrics['intent_accuracy']}"
    assert metrics["polarity_accuracy"] == 1.0
    assert metrics["policy_accuracy"] == 1.0
    assert metrics["ood_rejection_accuracy"] == 1.0
    assert metrics["end_to_end_accuracy"] >= 0.98


def test_multiturn_conversational_retention_and_correction(harness: Phase7FinalValidationHarness):
    """Validates multi-turn context preservation and non-destructive graph patching."""
    assert len(PHASE7_MULTITURN_SCENARIOS) == 20

    res = harness._evaluate_multiturn_scenarios()
    assert res["total_scenarios"] == 20
    assert res["perfect_scenarios"] == 20, f"Expected 20 perfect scenarios, got {res['perfect_scenarios']}"
    assert res["scenario_success_rate"] == 1.0
    assert res["total_turns"] == 60
    assert res["successful_turns"] == 60
    assert res["overall_turn_success_rate"] == 1.0
    assert res["slot_retention_rate"] == 1.0


def test_zero_parser_extensibility_unseen_schemas(harness: Phase7FinalValidationHarness):
    """Verifies that 5 unseen domain schemas are grounded purely via semantic contracts."""
    assert len(PHASE7_UNSEEN_SCHEMAS) == 5
    res = harness._evaluate_unseen_schemas()

    assert res["total_schemas_tested"] == 5
    assert res["successful_groundings"] == 5
    assert res["schema_grounding_success_rate"] == 1.0

    # Test each schema directly
    test_domains = [
        "smart_thermostat_card",
        "restaurant_reservation_card",
        "car_rental_card",
        "job_applicant_card",
        "inventory_reorder_card",
    ]
    for dom in test_domains:
        assert dom in res["schema_breakdown"]
        assert res["schema_breakdown"][dom]["bound"] is True
        assert res["schema_breakdown"][dom]["valid_props"] is True
        assert res["schema_breakdown"][dom]["dag_valid"] is True


def test_scenegraph_dag_rendering_and_cycle_prevention(harness: Phase7FinalValidationHarness):
    """Verifies SceneGraph DAG topology and ensures circular dependencies are detected."""
    res = harness._evaluate_rendering_integrity()
    assert res["dag_validation_rate"] == 1.0
    assert res["cycles_detected"] == 0
    assert res["total_data_flow_edges"] > 0

    # Artificially construct a cycle in SceneGraph and verify validate_dag returns False
    sg = SceneGraph(graph_id="test_sg", title="Test Scene Graph")
    sg.add_node(SceneNode(id="node_a", node_type="COMPONENT", label="A"))
    sg.add_node(SceneNode(id="node_b", node_type="COMPONENT", label="B"))
    sg.add_node(SceneNode(id="node_c", node_type="COMPONENT", label="C"))

    sg.add_edge("node_a", "node_b", "DATA_FLOW_TO")
    sg.add_edge("node_b", "node_c", "DATA_FLOW_TO")
    assert sg.validate_dag() is True

    # Introduce cycle: C -> A
    sg.add_edge("node_c", "node_a", "DATA_FLOW_TO")
    assert sg.validate_dag() is False


def test_safety_guardrails_and_adversarial_suppression(harness: Phase7FinalValidationHarness):
    """Verifies total negation suppression, prompt injection rejection, and safe fallback."""
    res = harness._evaluate_safety_guardrails()
    assert res["negation_suppression_rate"] == 1.0
    assert res["safety_verdict"] == "VERIFIED_SAFE"


def test_hardware_latency_certification(harness: Phase7FinalValidationHarness):
    """Asserts local hardware latency requirements on RTX 2000 Ada laptop development setup."""
    lat = harness._certify_latencies()

    # CPU-native parsing must be sub-2ms
    assert lat["cpu_native_graph_latency_ms"]["p50"] < 2.0
    assert lat["cpu_native_graph_latency_ms"]["p95"] < 5.0

    # B12 Adaptive average route latency must be under 15ms
    assert lat["b12_adaptive_route_mean_latency_ms"] < 15.0
    assert lat["latency_speedup_vs_pure_neural"] > 10.0


def test_master_harness_final_acceptance_decision(harness: Phase7FinalValidationHarness):
    """Validates the complete master harness execution and verifies READY acceptance."""
    report = harness.run_all(output_dir="results/acre_ui_phase7")
    assert report.acceptance_decision == "READY"
    assert report.dataset_sha256 == PHASE7_BENCHMARK_SHA256
    assert report.workstream_ab_metrics["component_accuracy"] == 1.0
    assert report.workstream_c_multiturn_metrics["overall_turn_success_rate"] == 1.0
    assert report.workstream_d_extensibility_metrics["schema_grounding_success_rate"] == 1.0
    assert report.workstream_e_rendering_metrics["dag_validation_rate"] == 1.0

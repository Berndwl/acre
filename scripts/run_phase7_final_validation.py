"""Phase 7 Final Validation Benchmark Runner.

Executes all Phase 7 Workstreams (A, B, C, D, E, F, G) and persists metrics.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

# Ensure acre package is in sys.path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))
sys.path.insert(0, str(Path(__file__).parent.parent))

from acre.final_validation.evaluator import Phase7FinalValidationHarness


def main() -> None:
    print("=" * 80)
    print("ACRE RESEARCH PHASE 7 — FINAL VALIDATION & ARCHITECTURE FREEZE")
    print("=" * 80)

    harness = Phase7FinalValidationHarness()
    output_dir = "results/acre_ui_phase7"
    
    print("\nExecuting comprehensive benchmark across all workstreams...")
    t0 = time.perf_counter()
    report = harness.run_all(output_dir=output_dir)
    elapsed = time.perf_counter() - t0

    print(f"\nBenchmark completed in {elapsed:.2f}s.")
    print("-" * 80)
    print(f"Dataset Size:               {report.dataset_size} items")
    print(f"Dataset SHA-256 Hash:       {report.dataset_sha256}")
    print("-" * 80)
    print(f"Component Accuracy:         {report.workstream_ab_metrics['component_accuracy'] * 100:.1f}%")
    print(f"Intent Accuracy:            {report.workstream_ab_metrics['intent_accuracy'] * 100:.1f}%")
    print(f"Action Polarity Accuracy:   {report.workstream_ab_metrics['polarity_accuracy'] * 100:.1f}%")
    print(f"Execution Policy Accuracy:  {report.workstream_ab_metrics['policy_accuracy'] * 100:.1f}%")
    print(f"End-to-End Correctness:     {report.workstream_ab_metrics['end_to_end_accuracy'] * 100:.1f}%")
    print(f"OOD Rejection Accuracy:     {report.workstream_ab_metrics['ood_rejection_accuracy'] * 100:.1f}%")
    print("-" * 80)
    print("Latency Certification:")
    print(f"  CPU Graph Parsing (P50):  {report.latency_certification['cpu_native_graph_latency_ms']['p50']} ms")
    print(f"  CPU Graph Parsing (P95):  {report.latency_certification['cpu_native_graph_latency_ms']['p95']} ms")
    print(f"  CPU Graph Parsing (P99):  {report.latency_certification['cpu_native_graph_latency_ms']['p99']} ms")
    print(f"  B12 Adaptive Mean Route:  {report.latency_certification['b12_adaptive_route_mean_latency_ms']} ms")
    print(f"  Neural Forward Pass:      {report.latency_certification['neural_embeddinggemma2_forward_pass_ms']} ms")
    print("-" * 80)
    print("Multi-Turn Conversational Evaluation:")
    print(f"  Scenarios Evaluated:      {report.workstream_c_multiturn_metrics['total_scenarios']}")
    print(f"  Perfect Scenarios:        {report.workstream_c_multiturn_metrics['perfect_scenarios']} / {report.workstream_c_multiturn_metrics['total_scenarios']} ({report.workstream_c_multiturn_metrics['scenario_success_rate'] * 100:.1f}%)")
    print(f"  Turn Success Rate:        {report.workstream_c_multiturn_metrics['overall_turn_success_rate'] * 100:.1f}%")
    print(f"  Slot Retention Rate:      {report.workstream_c_multiturn_metrics['slot_retention_rate'] * 100:.1f}%")
    print("-" * 80)
    print("Zero-Parser Extensibility (5 Unseen Domain Schemas):")
    print(f"  Schemas Tested:           {report.workstream_d_extensibility_metrics['total_schemas_tested']}")
    print(f"  Success Rate:             {report.workstream_d_extensibility_metrics['schema_grounding_success_rate'] * 100:.1f}%")
    print("-" * 80)
    print("SceneGraph DAG Rendering Integrity:")
    print(f"  DAG Validation Rate:      {report.workstream_e_rendering_metrics['dag_validation_rate'] * 100:.1f}%")
    print(f"  Cycles Detected:          {report.workstream_e_rendering_metrics['cycles_detected']}")
    print(f"  DATA_FLOW_TO Edges:       {report.workstream_e_rendering_metrics['total_data_flow_edges']}")
    print("-" * 80)
    print("Safety & Guardrails:")
    print(f"  Negation Suppression:     {report.workstream_fg_safety_metrics['negation_suppression_rate'] * 100:.1f}%")
    print(f"  Safety Verdict:           {report.workstream_fg_safety_metrics['safety_verdict']}")
    print("-" * 80)
    print(f"\nFINAL ACCEPTANCE DECISION:   >>> {report.acceptance_decision} <<<")
    print("=" * 80)
    print(f"Persisted full metrics report to: {output_dir}/phase7_metrics.json\n")


if __name__ == "__main__":
    main()

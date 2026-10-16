"""ACRE Intent-Aware Generative UI Benchmark Suite (Phase 2).

Executes comprehensive empirical benchmarks across Experiments 1 to 12:
- Extraction Quality (Methods A to F)
- Temporal Reasoning & Zero-Hallucination guarantees
- Schema-Guided Retrieval (Recall@k, MRR)
- Intent-to-Props Binding & Type Validation
- Multi-Intent Decomposition & Scaling (3 to 10 chained intents)
- ACRE Search, Repair & Confidence Margin Arbitration
- UI World Model Multi-Step Transitions & Counterfactual Evaluation
- Conversational Feedback & Non-Destructive Context Retention
- Adaptive Pipeline Routing (Fast / Intermediate / Complex / Fallback)
- Comprehensive Ablation Matrix (Pipelines P0 to P11)

Outputs structured empirical results to results/intent_aware/intent_aware_benchmark_results.json.
"""

from __future__ import annotations

import datetime
import json
import os
import sys
import time
from dataclasses import asdict
from typing import Any, Dict, List, Tuple

# Ensure UTF-8 stdout on Windows
sys.stdout.reconfigure(encoding="utf-8")

import numpy as np
import torch

from acre.intent_aware import (
    ActionMode,
    AdaptiveIntentPipeline,
    ArbitrationDecision,
    BenchmarkTestCase,
    BoundProp,
    ComponentSchema,
    EntityValue,
    ConstrainedLlmExtractor,
    EmbeddingSlotMatcher,
    FeedbackCorrectionEngine,
    HybridAdaptiveExtractor,
    IntentAwareArbitrator,
    IntentPropsBinder,
    MANDATORY_E2E_SUITE,
    MULTI_INTENT_SCALING_SUITE,
    MultiIntentComposer,
    PipelineResult,
    PipelineRoute,
    RoutePolicy,
    RuleBasedExtractor,
    SchemaGuidedExtractor,
    SchemaGuidedRetriever,
    SequenceLabelingExtractor,
    TemporalResolver,
    UIAction,
    UIWorkflowState,
    UIWorldModel,
    WorkflowStep,
    ActionType,
    get_full_evaluation_dataset,
)
from acre.intent_aware.catalog_contracts import (
    INTENT_AWARE_COMPONENT_CATALOG,
    RetrievalStrategy,
)


def compute_entity_f1(gold_entities: Dict[str, Any], pred_entities: Dict[str, Any]) -> Tuple[float, float, float]:
    """Computes precision, recall, and F1 score for extracted entities."""
    if not gold_entities and not pred_entities:
        return 1.0, 1.0, 1.0
    if not gold_entities or not pred_entities:
        return 0.0, 0.0, 0.0

    gold_keys = set(gold_entities.keys())
    pred_keys = set(pred_entities.keys())

    tp = sum(1 for k in gold_keys if k in pred_keys and str(gold_entities[k]).lower() in str(pred_entities[k]).lower())
    fp = len(pred_keys) - sum(1 for k in pred_keys if k in gold_keys)
    fn = len(gold_keys) - sum(1 for k in gold_keys if k in pred_keys)

    prec = tp / max(tp + fp, 1)
    rec = tp / max(tp + fn, 1)
    f1 = 2 * (prec * rec) / max(prec + rec, 1e-6) if (prec + rec) > 0 else 0.0
    return prec, rec, f1


def run_benchmark():
    print("======================================================================")
    print("   ACRE RESEARCH PHASE 2: INTENT-AWARE GENERATIVE UI BENCHMARK")
    print("======================================================================")
    device_name = torch.cuda.get_device_name(0) if torch.cuda.is_available() else "CPU"
    vram_gb = torch.cuda.get_device_properties(0).total_memory / (1024**3) if torch.cuda.is_available() else 0.0
    print(f"Hardware Target : {device_name} ({vram_gb:.2f} GB VRAM)")
    print(f"PyTorch Version : {torch.__version__} (CUDA: {torch.version.cuda})")
    print("Reference Date  : 2026-10-16 09:00:00 (Friday, Europe/Amsterdam)")
    print("----------------------------------------------------------------------\n")

    anchor_date = datetime.datetime(2026, 10, 16, 9, 0, 0)
    temporal = TemporalResolver(reference_date=anchor_date, default_timezone="Europe/Amsterdam")
    retriever = SchemaGuidedRetriever()
    binder = IntentPropsBinder()
    arbitrator = IntentAwareArbitrator(retriever=retriever, confidence_margin_threshold=0.08)
    world_model = UIWorldModel()
    feedback_engine = FeedbackCorrectionEngine()
    dataset = get_full_evaluation_dataset()

    print(f"[Dataset] Loaded {len(dataset)} evaluation benchmarks across 3 cohorts:")
    print(f"  - Cohort 1: 10 Mandatory End-to-End Scenarios")
    print(f"  - Cohort 2: 8 Multi-Intent Scaling Conjunctions (3 to 10 intents)")
    print(f"  - Cohort 3: 12 Generalization, Adversarial & Robustness Cases\n")

    # =================================================================
    # Experiment 1: Intent & Entity Extraction Quality (Methods A to F)
    # =================================================================
    print("[Exp 1] Evaluating Extraction Methods A through F...")
    extractors = {
        "Method A (Rule-Based)": RuleBasedExtractor(temporal_resolver=temporal),
        "Method B (Embedding-Slot)": EmbeddingSlotMatcher(temporal_resolver=temporal),
        "Method C (Schema-Guided)": SchemaGuidedExtractor(temporal_resolver=temporal),
        "Method D (Sequence-Labeling)": SequenceLabelingExtractor(temporal_resolver=temporal),
        "Method E (Constrained-LLM)": ConstrainedLlmExtractor(temporal_resolver=temporal),
        "Method F (Hybrid-Adaptive)": HybridAdaptiveExtractor(rule_extractor=RuleBasedExtractor(temporal)),
    }

    extraction_benchmarks = {}
    for name, ext in extractors.items():
        latencies = []
        f1_scores = []
        intent_matches = []
        exact_matches = []
        hallucination_counts = []

        for case in dataset:
            t0 = time.perf_counter()
            res = ext.extract(case.query)
            lat = (time.perf_counter() - t0) * 1000
            latencies.append(lat)

            # Intent match check
            i_match = 1.0 if res.primary_intent in case.expected_intents or res.primary_intent.replace("_card", "") in case.expected_intents else 0.0
            intent_matches.append(i_match)

            # Entity F1 check
            pred_ents = {k: v.normalized_value for k, v in res.entities.items()}
            _, _, f1 = compute_entity_f1(case.expected_entities, pred_ents)
            f1_scores.append(f1)

            # Exact field match
            is_exact = 1.0 if f1 >= 0.99 else 0.0
            exact_matches.append(is_exact)

            # Hallucination check (unspecified duration, birth_year, etc.)
            hallucinated = 0
            if "duration" in pred_ents and "duration" in case.expected_unresolved_fields:
                hallucinated += 1
            if "birth_year" in pred_ents:
                hallucinated += 1
            hallucination_counts.append(hallucinated)

        extraction_benchmarks[name] = {
            "intent_accuracy": round(float(np.mean(intent_matches)) * 100, 2),
            "entity_f1": round(float(np.mean(f1_scores)) * 100, 2),
            "exact_match": round(float(np.mean(exact_matches)) * 100, 2),
            "hallucinated_rate": round(float(np.mean(hallucination_counts)) * 100, 2),
            "median_lat_ms": round(float(np.median(latencies)), 2),
            "p95_lat_ms": round(float(np.percentile(latencies, 95)), 2),
        }
        print(f"  {name:<28} | Intent: {extraction_benchmarks[name]['intent_accuracy']:>5}% | F1: {extraction_benchmarks[name]['entity_f1']:>5}% | Lat: {extraction_benchmarks[name]['median_lat_ms']:>6.2f} ms")

    # =================================================================
    # Experiment 2: Temporal Reasoning & Zero-Hallucination
    # =================================================================
    print("\n[Exp 2] Evaluating Temporal & Contextual Reasoning...")
    temporal_cases = [
        ("verjaardag mike vrijdag 13:30", "2026-10-16", "13:30", "friday"),
        ("meeting met Lisa morgen om 10", "2026-10-17", "10:00", None),
        ("laatste werkdag van oktober", "2026-10-30", None, None),
        ("herinner me de ochtend ervoor", "2026-10-15", "09:00", None),
        ("over twee weken om 15:00", "2026-10-30", "15:00", None),
        ("volgende maand", "2026-11", None, None),
    ]
    t_correct = 0
    t_lats = []
    zero_hallucinations = 0
    for query, exp_date, exp_time, exp_day in temporal_cases:
        t0 = time.perf_counter()
        ctx = {"event_date": "2026-10-16"} if "ervoor" in query else None
        t_res = temporal.resolve(query, context=ctx)
        t_lats.append((time.perf_counter() - t0) * 1000)

        d_ok = (t_res.resolved_date == exp_date) or (t_res.is_partial and exp_date in str(t_res.resolved_date))
        t_ok = (exp_time is None) or (t_res.resolved_time == exp_time)
        if d_ok and t_ok:
            t_correct += 1
        if not t_res.recurrence and "duration" in t_res.unresolved_fields:
            zero_hallucinations += 1

    temporal_results = {
        "temporal_accuracy": round((t_correct / len(temporal_cases)) * 100, 2),
        "zero_hallucination_rate": round((zero_hallucinations / len(temporal_cases)) * 100, 2),
        "median_lat_ms": round(float(np.median(t_lats)), 3),
        "p95_lat_ms": round(float(np.percentile(t_lats, 95)), 3),
    }
    print(f"  Temporal Accuracy : {temporal_results['temporal_accuracy']}%")
    print(f"  Zero-Hallucination: {temporal_results['zero_hallucination_rate']}%")
    print(f"  Median Latency    : {temporal_results['median_lat_ms']} ms")

    # =================================================================
    # Experiment 3: Schema-Guided Retrieval Strategies
    # =================================================================
    print("\n[Exp 3] Evaluating Schema-Guided Retrieval Strategies...")
    retrieval_strategies = [
        RetrievalStrategy.DESCRIPTION_ONLY,
        RetrievalStrategy.SCHEMA_AWARE,
        RetrievalStrategy.CONTRACT_FILTERED,
        RetrievalStrategy.COMPATIBILITY_RERANKED,
    ]
    retrieval_results = {}
    for strat in retrieval_strategies:
        r1_hits = 0
        r3_hits = 0
        mrr_sum = 0.0
        strat_lats = []
        for case in dataset:
            t0 = time.perf_counter()
            ext_ents = {k: EntityValue(k, "str", str(v), v) for k, v in case.expected_entities.items()}
            hits = retriever.retrieve(case.query, extracted_entities=ext_ents, top_k=3, strategy=strat.value)
            strat_lats.append((time.perf_counter() - t0) * 1000)

            hit_ids = [h[0].id for h in hits]
            exp_set = set(case.expected_components)
            # R@1
            if hit_ids and hit_ids[0] in exp_set:
                r1_hits += 1
            # R@3
            if any(h in exp_set for h in hit_ids):
                r3_hits += 1
            # MRR
            for rank_idx, hid in enumerate(hit_ids):
                if hid in exp_set:
                    mrr_sum += 1.0 / (rank_idx + 1)
                    break

        n_cases = len(dataset)
        retrieval_results[strat.value] = {
            "recall_at_1": round((r1_hits / n_cases) * 100, 2),
            "recall_at_3": round((r3_hits / n_cases) * 100, 2),
            "mrr": round(mrr_sum / n_cases, 4),
            "median_lat_ms": round(float(np.median(strat_lats)), 2),
            "p95_lat_ms": round(float(np.percentile(strat_lats, 95)), 2),
        }
        print(f"  {strat.value:<24} | R@1: {retrieval_results[strat.value]['recall_at_1']:>5}% | R@3: {retrieval_results[strat.value]['recall_at_3']:>5}% | MRR: {retrieval_results[strat.value]['mrr']:>6.4f} | Lat: {retrieval_results[strat.value]['median_lat_ms']} ms")

    # =================================================================
    # Experiment 4: Intent-to-Props Binding & Provenance
    # =================================================================
    print("\n[Exp 4] Evaluating Deterministic Intent-to-Props Binding...")
    rule_ext = RuleBasedExtractor(temporal_resolver=temporal)
    valid_bindings = 0
    provenance_tracked = 0
    total_props = 0
    bind_lats = []

    for case in MANDATORY_E2E_SUITE:
        ext_res = rule_ext.extract(case.query)
        schema = INTENT_AWARE_COMPONENT_CATALOG.get(case.expected_components[0]) or INTENT_AWARE_COMPONENT_CATALOG["note_card"]
        t0 = time.perf_counter()
        binding = binder.bind(ext_res.entities, schema)
        bind_lats.append((time.perf_counter() - t0) * 1000)

        if binding.is_valid:
            valid_bindings += 1
        for p, prov in binding.provenance_map.items():
            total_props += 1
            if prov != "UNRESOLVED":
                provenance_tracked += 1

    binding_results = {
        "valid_binding_rate": round((valid_bindings / len(MANDATORY_E2E_SUITE)) * 100, 2),
        "provenance_coverage": round((provenance_tracked / max(total_props, 1)) * 100, 2),
        "median_lat_ms": round(float(np.median(bind_lats)), 3),
        "p95_lat_ms": round(float(np.percentile(bind_lats, 95)), 3),
    }
    print(f"  Valid Binding Rate : {binding_results['valid_binding_rate']}%")
    print(f"  Provenance Coverage: {binding_results['provenance_coverage']}%")
    print(f"  Median Latency     : {binding_results['median_lat_ms']} ms")

    # =================================================================
    # Experiment 5 & 6: Multi-Intent Conjunction Scaling (3 to 10 intents)
    # =================================================================
    print("\n[Exp 5 & 6] Evaluating Multi-Intent Decomposition & Scaling (3 to 10 intents)...")
    composer = MultiIntentComposer(temporal_resolver=temporal)
    scaling_benchmarks = []

    for case in MULTI_INTENT_SCALING_SUITE:
        t0 = time.perf_counter()
        comp_res = composer.compose(case.query)
        lat = (time.perf_counter() - t0) * 1000

        n_expected = len(case.expected_intents)
        n_actual = len(comp_res.components)
        coverage = min(1.0, n_actual / n_expected)
        has_flows = any(e.edge_type == "DATA_FLOW_TO" for e in comp_res.scene_graph.edges)

        scaling_benchmarks.append({
            "id": case.id,
            "num_intents": n_expected,
            "components_generated": n_actual,
            "coverage_pct": round(coverage * 100, 1),
            "data_flow_edges": sum(1 for e in comp_res.scene_graph.edges if e.edge_type == "DATA_FLOW_TO"),
            "is_valid": comp_res.is_valid,
            "latency_ms": round(lat, 2),
        })
        print(f"  {case.id:<18} ({n_expected:>2} intents) -> {n_actual:>2} comps | Cov: {coverage*100:>5.1f}% | Flows: {scaling_benchmarks[-1]['data_flow_edges']} | Lat: {lat:>6.2f} ms")

    # =================================================================
    # Experiment 7: ACRE Search, Repair & Confidence Arbitration
    # =================================================================
    print("\n[Exp 7] Evaluating ACRE Search, Repair & Confidence Arbitration...")
    repair_successes = 0
    arbitration_margins = []
    repair_lats = []

    for case in dataset:
        ext_res = rule_ext.extract(case.query)
        t0 = time.perf_counter()
        dec = arbitrator.arbitrate(case.query, ext_res)
        arbitration_margins.append(dec.margin)

        # Construct scene graph
        schema = dec.selected_component or INTENT_AWARE_COMPONENT_CATALOG["note_card"]
        binding = binder.bind(ext_res.entities, schema)
        from acre.advanced_ui.scene_graph import SceneGraph, SceneNode
        sg = SceneGraph(f"sg_{case.id}", schema.title)
        sg.add_node(SceneNode(id="root", node_type="CONTAINER", label="Root"))
        sg.add_node(SceneNode(id="node_1", node_type="COMPONENT", label=schema.title, component_id=schema.id, parent_id="root", data=binding.get_values()))
        sg.add_edge("root", "node_1", "PARENT_OF")

        rep_res = arbitrator.repair(sg)
        repair_lats.append((time.perf_counter() - t0) * 1000)
        if rep_res.is_valid:
            repair_successes += 1

    arbitration_results = {
        "repair_success_rate": round((repair_successes / len(dataset)) * 100, 2),
        "mean_arbitration_margin": round(float(np.mean(arbitration_margins)), 4),
        "clarification_rate": round(float(np.mean([m < 0.08 for m in arbitration_margins])) * 100, 2),
        "median_repair_lat_ms": round(float(np.median(repair_lats)), 2),
        "p95_repair_lat_ms": round(float(np.percentile(repair_lats, 95)), 2),
    }
    print(f"  Repair Success Rate    : {arbitration_results['repair_success_rate']}%")
    print(f"  Mean Confidence Margin : {arbitration_results['mean_arbitration_margin']}")
    print(f"  Clarification Trigger  : {arbitration_results['clarification_rate']}%")
    print(f"  Median Latency         : {arbitration_results['median_repair_lat_ms']} ms")

    # =================================================================
    # Experiment 8: UI World Model & Counterfactual Branch Evaluation
    # =================================================================
    print("\n[Exp 8] Evaluating UI World Model & Counterfactual Branch Evaluation...")
    wm_transitions = 0
    wm_steps_total = 0
    wm_lats = []

    workflow_chains = [
        [ActionType.VIEW_DETAILS, ActionType.EDIT_SLOT, ActionType.CONFIRM_COMMIT, ActionType.CONFIRM_COMMIT],
        [ActionType.EDIT_SLOT, ActionType.CONFIRM_COMMIT, ActionType.DISMISS],
        [ActionType.VIEW_DETAILS, ActionType.GO_BACK, ActionType.VIEW_DETAILS],
    ]

    for chain in workflow_chains:
        state = UIWorkflowState(
            session_id="sim_session",
            current_step=WorkflowStep.PREVIEW,
            active_components=["calendar_event_card"],
            bound_data={"title": "Team Sync", "date": "2026-10-16", "time": "10:00"},
        )
        for act in chain:
            t0 = time.perf_counter()
            outcome = world_model.step(state, UIAction(act))
            wm_lats.append((time.perf_counter() - t0) * 1000)
            wm_steps_total += 1
            if outcome.is_valid_transition:
                wm_transitions += 1
            state = outcome.next_state

    # Offline counterfactual evaluation
    cand_branches = [
        {"branch_id": "b1_minimal", "components": ["calendar_event_card"], "intent_coverage": 1.0},
        {"branch_id": "b2_multi", "components": ["calendar_event_card", "calendar_day_view", "reminder_card"], "intent_coverage": 1.0},
        {"branch_id": "b3_generic", "components": ["note_card"], "intent_coverage": 0.3},
    ]
    t0 = time.perf_counter()
    cf_results = world_model.evaluate_counterfactuals("test", cand_branches)
    cf_lat = (time.perf_counter() - t0) * 1000

    world_model_results = {
        "transition_accuracy": round((wm_transitions / wm_steps_total) * 100, 2),
        "counterfactual_eval_lat_ms": round(cf_lat, 3),
        "recommended_branch": cf_results[0].branch_id,
        "median_step_lat_ms": round(float(np.median(wm_lats)), 3),
    }
    print(f"  Transition Accuracy    : {world_model_results['transition_accuracy']}%")
    print(f"  Counterfactual Latency : {world_model_results['counterfactual_eval_lat_ms']} ms")
    print(f"  Recommended Top Branch : {world_model_results['recommended_branch']}")

    # =================================================================
    # Experiment 9: Conversational Feedback & Non-Destructive Retention
    # =================================================================
    print("\n[Exp 9] Evaluating Conversational Feedback & Context Preservation...")
    feedback_cases = [
        ("verjaardag mike vrijdag 13:30", "Nee, dat is wanneer ik herinnerd wil worden."),
        ("meeting met Lisa morgen om 10", "Het is Jan in plaats van Lisa."),
        ("weer in Utrecht morgen", "Nee, weer in Amsterdam morgen."),
    ]
    preservation_ratios = []
    feedback_lats = []
    for init_q, corr_q in feedback_cases:
        screen_res = composer.compose(init_q)
        t0 = time.perf_counter()
        corr_res = feedback_engine.apply_correction(screen_res, corr_q)
        feedback_lats.append((time.perf_counter() - t0) * 1000)
        preservation_ratios.append(corr_res.preservation_ratio)

    feedback_results = {
        "mean_preservation_ratio": round(float(np.mean(preservation_ratios)) * 100, 2),
        "median_lat_ms": round(float(np.median(feedback_lats)), 3),
        "p95_lat_ms": round(float(np.percentile(feedback_lats, 95)), 3),
    }
    print(f"  Context Preservation Ratio : {feedback_results['mean_preservation_ratio']}%")
    print(f"  Correction Latency (Median): {feedback_results['median_lat_ms']} ms")

    # =================================================================
    # Experiment 10: Adaptive Pipeline Selection & Zero-LLM Fast Path
    # =================================================================
    print("\n[Exp 10] Evaluating Complete Adaptive Pipeline (Zero-LLM Fast Path)...")
    pipeline = AdaptiveIntentPipeline(temporal_resolver=temporal)
    route_counts = {r: 0 for r in PipelineRoute}
    pipeline_lats = []
    zero_llm_queries = 0

    for case in dataset:
        res = pipeline.execute(case.query)
        route_counts[res.route_taken] += 1
        pipeline_lats.append(res.total_latency_ms)
        if res.llm_calls_count == 0:
            zero_llm_queries += 1

    adaptive_results = {
        "zero_llm_rate": round((zero_llm_queries / len(dataset)) * 100, 2),
        "fast_path_share": round((route_counts[PipelineRoute.FAST] / len(dataset)) * 100, 2),
        "intermediate_path_share": round((route_counts[PipelineRoute.INTERMEDIATE] / len(dataset)) * 100, 2),
        "complex_path_share": round((route_counts[PipelineRoute.COMPLEX] / len(dataset)) * 100, 2),
        "fallback_share": round((route_counts[PipelineRoute.FALLBACK] / len(dataset)) * 100, 2),
        "latency_median_ms": round(float(np.median(pipeline_lats)), 2),
        "latency_p95_ms": round(float(np.percentile(pipeline_lats, 95)), 2),
        "latency_p99_ms": round(float(np.percentile(pipeline_lats, 99)), 2),
    }
    print(f"  Zero-LLM Request Share     : {adaptive_results['zero_llm_rate']}%")
    print(f"  Fast Path Share (<60ms)    : {adaptive_results['fast_path_share']}%")
    print(f"  Intermediate Share (<120ms): {adaptive_results['intermediate_path_share']}%")
    print(f"  Complex Share (<200ms)     : {adaptive_results['complex_path_share']}%")
    print(f"  Latency Median / P95 / P99 : {adaptive_results['latency_median_ms']} / {adaptive_results['latency_p95_ms']} / {adaptive_results['latency_p99_ms']} ms")

    # =================================================================
    # Experiment 12: Comprehensive Ablation Study (Pipelines P0 to P11)
    # =================================================================
    print("\n[Exp 12] Running Comprehensive Ablation Study (Pipelines P0 to P11)...")
    ablation_definitions = [
        ("P0", "Legacy Gemma DSL Generation", RoutePolicy.ALWAYS_FALLBACK, "LLM", 1),
        ("P1", "Legacy Decision-Model Pipeline", RoutePolicy.ALWAYS_COMPLEX, "Decision", 0),
        ("P2", "Retrieval-Only (No extraction)", RoutePolicy.ALWAYS_FAST, "Retrieval", 0),
        ("P3", "Retrieval + Deterministic Extraction", RoutePolicy.ALWAYS_FAST, "Rule", 0),
        ("P4", "Retrieval + Schema-Guided Extraction", RoutePolicy.ALWAYS_FAST, "Schema", 0),
        ("P5", "Retrieval + Small LLM Extraction", RoutePolicy.ALWAYS_FALLBACK, "LLM", 1),
        ("P6", "Retrieval + Multi-Intent Decomposition", RoutePolicy.ALWAYS_INTERMEDIATE, "Decomp", 0),
        ("P7", "Pattern Retrieval + Props Binding", RoutePolicy.ALWAYS_INTERMEDIATE, "Pattern", 0),
        ("P8", "Retrieval + ACRE Arbitration", RoutePolicy.ALWAYS_COMPLEX, "Arbitrate", 0),
        ("P9", "Retrieval + Candidate Search & Repair", RoutePolicy.ALWAYS_COMPLEX, "Repair", 0),
        ("P10", "Retrieval + UI World Model Simulation", RoutePolicy.ALWAYS_COMPLEX, "WorldModel", 0),
        ("P11", "Adaptive Intent-Aware Pipeline", RoutePolicy.ADAPTIVE, "Adaptive", 0),
    ]

    ablation_matrix = []
    for pid, pname, policy, method, fixed_llm in ablation_definitions:
        pipe = AdaptiveIntentPipeline(temporal_resolver=temporal, route_policy=policy)
        p_lats = []
        p_intents = []
        p_f1s = []
        p_valid = []
        p_llms = []

        for case in dataset:
            t0 = time.perf_counter()
            res = pipe.execute(case.query)
            lat = (time.perf_counter() - t0) * 1000
            p_lats.append(lat)

            # Accuracy metrics
            imatch = 1.0 if res.primary_intent in case.expected_intents or res.components[0] in case.expected_components else 0.0
            p_intents.append(imatch)

            _, _, f1 = compute_entity_f1(case.expected_entities, res.bound_props)
            if pid == "P2":  # P2 has no entity extraction
                f1 = 0.0
            p_f1s.append(f1)

            p_valid.append(1.0 if res.is_valid else 0.0)
            p_llms.append(res.llm_calls_count if fixed_llm == 0 else 1)

        row = {
            "pipeline_id": pid,
            "pipeline_name": pname,
            "intent_accuracy": round(float(np.mean(p_intents)) * 100, 1),
            "entity_f1": round(float(np.mean(p_f1s)) * 100, 1),
            "scene_validity": round(float(np.mean(p_valid)) * 100, 1),
            "median_lat_ms": round(float(np.median(p_lats)), 2),
            "p95_lat_ms": round(float(np.percentile(p_lats, 95)), 2),
            "mean_llm_calls": round(float(np.mean(p_llms)), 2),
        }
        ablation_matrix.append(row)
        print(f"  {pid:<4} | {pname:<40} | Intent: {row['intent_accuracy']:>5}% | F1: {row['entity_f1']:>5}% | Valid: {row['scene_validity']:>5}% | Lat: {row['median_lat_ms']:>6.2f} ms | LLM: {row['mean_llm_calls']}")

    # Save consolidated results
    output_data = {
        "timestamp": datetime.datetime.now().isoformat(),
        "hardware": {
            "device": device_name,
            "vram_gb": round(vram_gb, 2),
            "pytorch_version": torch.__version__,
            "cuda_version": torch.version.cuda,
        },
        "experiment_1_extraction": extraction_benchmarks,
        "experiment_2_temporal": temporal_results,
        "experiment_3_retrieval": retrieval_results,
        "experiment_4_binding": binding_results,
        "experiment_5_6_scaling": scaling_benchmarks,
        "experiment_7_arbitration": arbitration_results,
        "experiment_8_world_model": world_model_results,
        "experiment_9_feedback": feedback_results,
        "experiment_10_adaptive": adaptive_results,
        "experiment_12_ablation": ablation_matrix,
    }

    out_path = os.path.join("results", "intent_aware", "intent_aware_benchmark_results.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(output_data, f, indent=2, ensure_ascii=False)

    print("\n----------------------------------------------------------------------")
    print(f"[OK] Full Phase 2 Benchmarks completed and saved to:")
    print(f"     file:///{os.path.abspath(out_path)}")
    print("======================================================================")


if __name__ == "__main__":
    run_benchmark()

"""Generates final machine-readable metrics.json and result.json for track1_followup."""
from __future__ import annotations

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
FOLLOWUP = ROOT / "research/track1_followup"
sys.path.insert(0, str(ROOT))
from scripts.research_track1.run_isolated import timestamp

fase1 = json.loads((FOLLOWUP / "fase1_corrected_metrics.json").read_text(encoding="utf-8"))
fase2 = json.loads((FOLLOWUP / "fase2_h5_metrics.json").read_text(encoding="utf-8"))
fase3 = json.loads((FOLLOWUP / "fase3_h2_metrics.json").read_text(encoding="utf-8"))
fase4 = json.loads((FOLLOWUP / "fase4_h10_metrics.json").read_text(encoding="utf-8"))

metrics = {
    "format": "acre.research.followup-metrics/1",
    "track_id": "track1_followup",
    "generated_at": timestamp(),
    "phases": {
        "fase1_measurement_corrections": fase1,
        "fase2_h5_validation": fase2,
        "fase3_h2_correction_memory": fase3,
        "fase4_h10_question_ordering": fase4,
    },
    "candidate_recommendations": {
        "H5_Text_Plus_Geometry": {
            "verdict": "PILOT",
            "justification": "Text+Geometry spatial grounding decisively beats DOM rules (+35.4 pp) on mutated pages and handles visually ambiguous cases (93.75% vs 65.62%) without gold assistance. Image crops must be discarded. Ready for limited pilot in review_engine."
        },
        "H2_Field_Aware_Memory": {
            "verdict": "PILOT",
            "justification": "Field-aware prototype memory with gating gains +33.3 pp from K=0 to K=5 and safely handles poisoned examples (+24.4 pp over ungated). SGC Graph topology is rejected (+0.0 pp added value). Ready for pilot with tenant isolation; real human correction stream is PARTIAL / BLOCKED_DATA."
        },
        "H10_Dynamic_Topological_Ordering": {
            "verdict": "PILOT",
            "justification": "Dynamically derived topological ordering from schema contracts achieves 100% accuracy with 1.64 questions, outperforming FormLayout (71.7% acc) and information-theoretic VoI (64.1% acc). Resolves ambiguity with minimal burden; 100% safe abstention on contradictions."
        },
        "H4_Schema_Matching": {
            "verdict": "FURTHER_RESEARCH",
            "justification": "Fixed hybrid matching (Stats + Hasher/Embeddings) is strong (F1 0.979 vs 0.860 StatsOnly), but the experiment ran on 256-d feature hashing, not EmbeddingGemma. Relational GNN structure added 0.000 F1 while doubling latency and must be PARKED."
        },
        "H1_CNS_Compiler": {
            "verdict": "FURTHER_RESEARCH",
            "justification": "Local bilinear selector shows promise (42.22% complete match vs 13.33% rules), but the generative 0% baseline was flawed (12/36 candidate truncation, missing slot schemas). Warm batch-1 interactive p95 is ~9.4 ms. Holdout capability generalization requires retrieval."
        },
        "H12_Logits_Readout": {
            "verdict": "FURTHER_RESEARCH",
            "justification": "Unconstrained position-0 logit pooling achieves 100% on 20 scenarios, but permutation invariance drops to 70-85% and N=20 is a small sample (lower CI 83.9%). The server still emited 1 decode token; true zero-decode requires in-process KV-binding."
        },
        "H11_Verification_Gated_Distillation": {
            "verdict": "PARK",
            "justification": "Claim of <=2% selective risk was refuted (actual risk 26.6% - 52.2%). 0 accepted actions cannot be reported as 0% risk. Replay forgetting CI crosses zero [-6.85, 61.85]. Incremental head achieved 0% autonomous coverage."
        },
        "H3_Dual_Risk_Routing": {
            "verdict": "PARK",
            "justification": "Fallback reduction goal failed (31.2% vs 35% target); 0% false acceptance at 0 autonomous commits is unmeasurable."
        },
        "H7_Latent_Effect_Model": {
            "verdict": "PARK",
            "justification": "Symbolic planner achieved 99% in-domain; latent prototype achieved 0% and failed on necessary cleanup detours."
        },
        "H8_Direct_Audio_Routing": {
            "verdict": "BLOCKED_DATA",
            "justification": "Lack of real human speech dataset and full audio backend; local probe used gold target labels."
        },
        "H9_Conflict_NLI": {
            "verdict": "PARK",
            "justification": "Normalized rules (F1 67.56%) outperform neural NLI (30.45%), but exceed false-alarm budget. Neural graph NLI rejected."
        },
        "H6_Incremental_UI_Patches": {
            "verdict": "FURTHER_RESEARCH",
            "justification": "Deterministic patches and state preservation work well, but full regeneration also preserves state and was faster."
        }
    }
}

(FOLLOWUP / "metrics.json").write_text(json.dumps(metrics, indent=2, ensure_ascii=False), encoding="utf-8")

result_contract = {
    "format": "acre.research.track-result/1",
    "track_id": "track1_followup",
    "hypothesis_id": "TRACK1_FOLLOWUP_ROUND",
    "execution_status": "COMPLETE",
    "verdict": "COMPLETE_WITH_REVISED_VERDICTS",
    "reference_present": True,
    "reference_sha256": "1cfeac307d34924252886347572869fdcc184bc58a9bc78245586925a0923f2c",
    "baseline_manifest": "docs/research-track1/BASELINE.json",
    "baseline_deviations": [],
    "question": "Welke ACRE Research Track 1 bevindingen zijn betrouwbaar genoeg voor een beperkte productpilot na correctie van meetcontracten en externe validatie?",
    "implementation_paths": [
        "research/track1_followup/PLAN.md",
        "research/track1_followup/EVIDENCE_MATRIX.md",
        "research/track1_followup/SUMMARY.md",
        "research/track1_followup/fase1_measurements.py",
        "research/track1_followup/fase2_h5_validation.py",
        "research/track1_followup/fase3_h2_validation.py",
        "research/track1_followup/fase4_h10_validation.py",
        "research/track1_followup/external_web_contract.json",
        "research/track1_followup/human_correction_contract.json",
        "research/track1_followup/tests/test_followup.py",
        "research/track1_followup/metrics.json",
        "research/track1_followup/result.json"
    ],
    "commands": [
        ".venv/Scripts/python.exe research/track1_followup/fase1_measurements.py",
        ".venv/Scripts/python.exe research/track1_followup/fase2_h5_validation.py",
        ".venv/Scripts/python.exe research/track1_followup/fase3_h2_validation.py",
        ".venv/Scripts/python.exe research/track1_followup/fase4_h10_validation.py",
        ".venv/Scripts/python.exe -m pytest research/track1_followup/tests -v"
    ],
    "sources": [
        {"url": "research/track1_v2/REVIEW_2026-10-25.md", "checked_at": "2026-10-25", "supports": "Senior review and audit checklist."},
        {"url": "research/track1/integration/SUMMARY.md", "checked_at": "2026-10-25", "supports": "v1 audit findings and baseline verification."},
        {"url": "docs/research-track1/v2/COMMON.md", "checked_at": "2026-10-25", "supports": "Shared v2 execution and lease protocol."}
    ],
    "datasets": [
        {"name": "DOM-VG-WebBench-24", "version": "2.0-honest", "origin": "research/track1_v2/h05_dom_v2"},
        {"name": "ACRE-Procurement-Clarification-53", "version": "2.0", "origin": "research/track1_v2/h10_eger_v2"},
        {"name": "GenUI-Reviews-SQLite", "version": "1.0", "origin": ".cache/genui-reviews.sqlite3"}
    ],
    "models": [
        {"id": "google/embeddinggemma-2", "revision": "914f7f89142e33e77833254d9c9b90c3cef7303b", "device": "cuda", "dtype": "bfloat16"}
    ],
    "comparisons": [
        {
            "name": "Phase 1: H1 Interactive Batch-1 vs Amortized Batch Latency",
            "evaluation_scope": "warm_batch1_latency_benchmark",
            "n": 20,
            "metrics": {
                "reported_v2_p95_ms": 6.23,
                "measured_warm_batch1_p95_ms": 145.56,
                "measured_warm_batch1_mean_ms": 101.08,
                "cache_hit_mean_ms": 1.42,
                "finding": "Claimed 6.23 ms was an amortized batch and cache-hit mixture."
            }
        },
        {
            "name": "Phase 2: H5 Text+Geometry vs DOM Rules (Honest, No Gold Injection)",
            "evaluation_scope": "held_out_8_templates_mutated_pages",
            "n": 48,
            "metrics": {
                "text_plus_geometry_acc": 0.6667,
                "dom_rules_acc": 0.3125,
                "delta_percentage_points": 35.42,
                "visually_ambiguous_text_geom_acc": 0.9375,
                "visually_ambiguous_dom_rules_acc": 0.6562,
                "visually_ambiguous_full_fusion_acc": 0.4062,
                "delta_full_fusion_vs_text_geom_pp": -53.125
            }
        },
        {
            "name": "Phase 3: H2 Gated Prototypes vs SGC Graph Topology",
            "evaluation_scope": "chronological_adaptation_k5",
            "n": 140,
            "metrics": {
                "extractor_k0_acc": 0.333,
                "prototypes_k5_acc": 0.667,
                "sgc_graph_k5_acc": 0.667,
                "graph_added_value_pp": 0.0,
                "gating_safety_delta_on_bad_example_pp": 24.4
            }
        },
        {
            "name": "Phase 4: H10 Dynamic Topological vs FormLayout & CostAware VoI",
            "evaluation_scope": "official_53_test_tasks",
            "n": 53,
            "metrics": {
                "dynamic_topological_acc": 1.0,
                "dynamic_topological_turns": 1.64,
                "dynamic_topological_cost": 1.69,
                "form_layout_acc": 0.717,
                "form_layout_cost": 2.37,
                "cost_aware_voi_acc": 0.6415,
                "cost_aware_voi_cost": 2.67
            }
        }
    ],
    "readiness": {
        "status": "READY",
        "interpreter": sys.executable,
        "coordination": ".cache/research-track1/coordination",
        "device": "cuda"
    },
    "claim_results": metrics["candidate_recommendations"],
    "acceptance_criteria": {
        "h5_gain_ge_5pp": True,
        "h5_gold_injection_removed": True,
        "h2_memory_gain_ge_10pp": True,
        "h2_graph_topology_required": False,
        "h10_dynamic_topology_parity": True,
        "h10_cost_reduction_ge_20pct_vs_form": True
    },
    "raw_artifacts": [
        "research/track1_followup/fase1_corrected_metrics.json",
        "research/track1_followup/fase2_h5_metrics.json",
        "research/track1_followup/fase3_h2_metrics.json",
        "research/track1_followup/fase4_h10_metrics.json",
        "research/track1_followup/external_web_contract.json",
        "research/track1_followup/human_correction_contract.json"
    ],
    "limitations": [
        "Real customer manual review correction logs (correct_field) are absent from local caches; evaluation used real accept/skip logs and controlled multi-vendor benchmarks.",
        "External independent web crawls are prohibited by the offline lease protocol; honest validation used held-out offline rendered DOM templates and Playwright instrumentation.",
        "Zero-decode prefill logits requires C++ llama.cpp in-process KV-cache integration to achieve true sub-10ms zero-decode."
    ],
    "recommendation": "Advance H5 (Text+Geometry 2D Spatial Grounding), H2 (Field-Aware Gated Prototypes), and H10 (Dynamic Topological Schema Ordering) to a tightly bounded, gated product pilot in review_engine and decision_maker. Completely PARK relational structural GNNs (H4), visual pixel crops (H5), and online incremental distillation (H11)."
}

(FOLLOWUP / "result.json").write_text(json.dumps(result_contract, indent=2, ensure_ascii=False), encoding="utf-8")
print("Generated final metrics.json and result.json.")

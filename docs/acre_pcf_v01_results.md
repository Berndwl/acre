# ACRE-PCF v0.1 Results

{
  "milestone": "ACRE-PCF-v0.1",
  "baseline": {
    "source": "C:\\Users\\Gebruiker\\Documents\\playground\\results\\benchmarks\\acre_long_lived_v03",
    "timeline_hash": "dd8821832749a3a0",
    "trace_hash": "348f4a9322d7d6d4",
    "post_ter_failures": 2,
    "goals": 119,
    "success": 117,
    "days": 365,
    "interactions": 1460
  },
  "failure_inventory": [
    {
      "failure_id": "F1",
      "goal_instance_id": "order_026",
      "created_day": 76,
      "deadline": 91,
      "terminal_reason": "expired",
      "primary_class": "PLAN_COMPOSITION_FAILURE",
      "valid": true,
      "trace_rows": 60,
      "trace_file": "failure_1_trace.json"
    },
    {
      "failure_id": "F2",
      "goal_instance_id": "order_118",
      "created_day": 364,
      "deadline": 379,
      "terminal_reason": "right_censored_at_horizon_day_365",
      "primary_class": "BENCHMARK_INVALID",
      "valid": false,
      "trace_rows": 4,
      "trace_file": "failure_2_trace.json"
    }
  ],
  "architectural_failure_count": 1,
  "unavoidable_failure_count": 0,
  "benchmark_invalid_failure_count": 1,
  "shared_root_failure_count": 0,
  "F1_reproduction_rate": 1.0,
  "F2_reproduction_rate": 1.0,
  "fresh_vs_persistent": "F1 is not established as memory-specific; the defect is local effect-state/PlanSkeleton control",
  "memory_scale_degradation": false,
  "repair_justified": true,
  "verdict": "ACRE-PCF v0.1: NEW DOMINANT FRONTIER IDENTIFIED: PLAN_EFFECT_STATE_SATISFACTION_FAILURE",
  "claim_scope": "controlled long-lived supply-chain/operations simulator",
  "lc_v04": {
    "matched": {
      "label": "matched_119",
      "goals": 119,
      "success": 119,
      "success_rate": 1.0,
      "days": 240,
      "interactions": 960,
      "prediction_mismatches": 0,
      "stale_knowledge_events": 0,
      "insufficient_stock_loops": 0,
      "dynamic_repairs": 0,
      "memory_final": {
        "evidence": 12,
        "beliefs": 12,
        "skills": 12,
        "persisted_records": 24,
        "persistence_bytes": 227785,
        "memory_hash": "6ff164ed3b469294"
      }
    },
    "full": {
      "label": "full_365d",
      "goals": 180,
      "success": 180,
      "success_rate": 1.0,
      "days": 365,
      "interactions": 1460,
      "prediction_mismatches": 0,
      "stale_knowledge_events": 0,
      "insufficient_stock_loops": 0,
      "dynamic_repairs": 0,
      "memory_final": {
        "evidence": 13,
        "beliefs": 13,
        "skills": 13,
        "persisted_records": 26,
        "persistence_bytes": 343949,
        "memory_hash": "1091803ff0b37159"
      }
    },
    "baseline_lc_v03": {
      "goals": 119,
      "success": 117,
      "days": 365,
      "interactions": 1460,
      "prediction_mismatches": 0,
      "stale_knowledge_events": 0,
      "insufficient_stock_loops": 0
    }
  },
  "next_frontier": "THIRD_DOMAIN_OR_CONTROLLED_READ_ONLY_PILOT"
}

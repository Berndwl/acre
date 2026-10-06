# ACRE-LC v0.2 Results

`ACRE-LC v0.2: GOAL RESIDUE FAILURE SUBSTANTIALLY REDUCED; CONTINUAL FRONTIER REOPENED`

```json
{
  "run_id": "acre_lc_v02_after_glm",
  "controller": "ACRE-HAND",
  "core_reasoning_files_modified_for_glm": 2,
  "runs": 31,
  "total_interactions": 32060,
  "total_days": 8015,
  "integrated_run": {
    "run_id": "INTEGRATED_9001",
    "family": "INTEGRATED",
    "seed": 9001,
    "integrated": true,
    "benchmark_valid": true,
    "days": 365,
    "interactions": 1460,
    "goals": 83,
    "goal_success": 71,
    "success_rate": 0.8554216867469879,
    "prediction_mismatches": 826,
    "dynamic_repairs": 57,
    "stale_knowledge_events": 64,
    "insufficient_stock_loops": 811,
    "expired_goal_actions": 0,
    "stale_plan_node_reuse": 0,
    "reservation_leaks": 0,
    "failure": "HISTORICAL_EVIDENCE_DOMINANCE",
    "first_causal_action": "RESERVE_STOCK",
    "first_causal_operation": "reserve_B",
    "first_causal_reason": "insufficient_stock",
    "memory_records_final": 23,
    "memory_bytes_final": 150089
  },
  "prior_integrated_run": {
    "run_id": "INTEGRATED_9001",
    "family": "INTEGRATED",
    "seed": 9001,
    "integrated": true,
    "benchmark_valid": true,
    "days": 365,
    "interactions": 1460,
    "goals": 26,
    "goal_success": 1,
    "success_rate": 0.038461538461538464,
    "prediction_mismatches": 1085,
    "dynamic_repairs": 1453,
    "stale_knowledge_events": 0,
    "failure": "GOAL_RESIDUE_FAILURE",
    "first_causal_action": "RESERVE_STOCK",
    "first_causal_operation": "reserve_B",
    "first_causal_reason": "insufficient_stock",
    "memory_records_final": 24,
    "memory_bytes_final": 70354
  },
  "family_summary": {
    "A": {
      "n": 3,
      "mean_success": 0.8085106382978723,
      "mean_prediction_mismatches": 493,
      "failure_classes": {
        "HISTORICAL_EVIDENCE_DOMINANCE": 3
      }
    },
    "B": {
      "n": 3,
      "mean_success": 0.8,
      "mean_prediction_mismatches": 502,
      "failure_classes": {
        "POST_GLM_GOAL_FAILURE": 3
      }
    },
    "C": {
      "n": 3,
      "mean_success": 0.9868421052631579,
      "mean_prediction_mismatches": 347,
      "failure_classes": {
        "POST_GLM_GOAL_FAILURE": 3
      }
    },
    "D": {
      "n": 3,
      "mean_success": 0.9868421052631579,
      "mean_prediction_mismatches": 347,
      "failure_classes": {
        "POST_GLM_GOAL_FAILURE": 3
      }
    },
    "E": {
      "n": 3,
      "mean_success": 0.8085106382978723,
      "mean_prediction_mismatches": 493,
      "failure_classes": {
        "HISTORICAL_EVIDENCE_DOMINANCE": 3
      }
    },
    "F": {
      "n": 3,
      "mean_success": 0.9868421052631579,
      "mean_prediction_mismatches": 347,
      "failure_classes": {
        "POST_GLM_GOAL_FAILURE": 3
      }
    },
    "G": {
      "n": 3,
      "mean_success": 0.9868421052631579,
      "mean_prediction_mismatches": 347,
      "failure_classes": {
        "POST_GLM_GOAL_FAILURE": 3
      }
    },
    "H": {
      "n": 3,
      "mean_success": 0.9047619047619048,
      "mean_prediction_mismatches": 707,
      "failure_classes": {
        "POST_GLM_GOAL_FAILURE": 3
      }
    },
    "I": {
      "n": 3,
      "mean_success": 0.9818181818181818,
      "mean_prediction_mismatches": 489,
      "failure_classes": {
        "POST_GLM_GOAL_FAILURE": 3
      }
    },
    "INTEGRATED": {
      "n": 1,
      "mean_success": 0.8554216867469879,
      "mean_prediction_mismatches": 826,
      "failure_classes": {
        "HISTORICAL_EVIDENCE_DOMINANCE": 1
      }
    },
    "J": {
      "n": 3,
      "mean_success": 0.9912280701754386,
      "mean_prediction_mismatches": 618,
      "failure_classes": {
        "HISTORICAL_EVIDENCE_DOMINANCE": 3
      }
    }
  },
  "goal_residue_scope_leak": 0,
  "stale_plan_node_reuse": 0,
  "verdict": "ACRE-LC v0.2: GOAL RESIDUE FAILURE SUBSTANTIALLY REDUCED; CONTINUAL FRONTIER REOPENED",
  "next_frontier": "HISTORICAL_EVIDENCE_DOMINANCE",
  "timeline_provenance": {
    "v01_hash": "7b098176ad473ec0",
    "v02_hash": "cc6d13a00770f526",
    "changed": "goal_instance_id/plan_instance_id scoping and current-state satisfaction; no timeline changes",
    "why": "remove reproduced goal-local PlanSkeleton residue before interpreting continual-memory families"
  },
  "claim_scope": "tested controlled long-lived supply-chain/operations simulator only"
}
```

The same controlled long-lived families were rerun after the GLM scope repair. The benchmark does not establish continual learning or general autonomy.

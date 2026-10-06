# ACRE-LC v0.1 Results

## Verdict

`ACRE-LC v0.1: GOAL LIFECYCLE MANAGEMENT IS THE PRIMARY FRONTIER`

{
  "run_id": "acre_lc_v01_long_lived",
  "controller": "ACRE-HAND",
  "core_reasoning_files_modified": 0,
  "rl_status": "PARKED",
  "isolated_runs": 30,
  "integrated_run": {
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
  "total_interactions": 32060,
  "total_days": 8015,
  "family_summary": {
    "A": {
      "n": 3,
      "mean_success": 0.0625,
      "mean_interactions": 900,
      "failure_classes": {
        "GOAL_RESIDUE_FAILURE": 3
      }
    },
    "B": {
      "n": 3,
      "mean_success": 0.0625,
      "mean_interactions": 900,
      "failure_classes": {
        "GOAL_RESIDUE_FAILURE": 3
      }
    },
    "C": {
      "n": 3,
      "mean_success": 0.0625,
      "mean_interactions": 900,
      "failure_classes": {
        "GOAL_RESIDUE_FAILURE": 3
      }
    },
    "D": {
      "n": 3,
      "mean_success": 0.0625,
      "mean_interactions": 900,
      "failure_classes": {
        "GOAL_RESIDUE_FAILURE": 3
      }
    },
    "E": {
      "n": 3,
      "mean_success": 0.0625,
      "mean_interactions": 900,
      "failure_classes": {
        "GOAL_RESIDUE_FAILURE": 3
      }
    },
    "F": {
      "n": 3,
      "mean_success": 0.0625,
      "mean_interactions": 900,
      "failure_classes": {
        "GOAL_RESIDUE_FAILURE": 3
      }
    },
    "G": {
      "n": 3,
      "mean_success": 0.0625,
      "mean_interactions": 900,
      "failure_classes": {
        "GOAL_RESIDUE_FAILURE": 3
      }
    },
    "H": {
      "n": 3,
      "mean_success": 0.043478260869565216,
      "mean_interactions": 1300,
      "failure_classes": {
        "GOAL_RESIDUE_FAILURE": 3
      }
    },
    "I": {
      "n": 3,
      "mean_success": 0.043478260869565216,
      "mean_interactions": 1300,
      "failure_classes": {
        "GOAL_RESIDUE_FAILURE": 3
      }
    },
    "INTEGRATED": {
      "n": 1,
      "mean_success": 0.038461538461538464,
      "mean_interactions": 1460,
      "failure_classes": {
        "GOAL_RESIDUE_FAILURE": 1
      }
    },
    "J": {
      "n": 3,
      "mean_success": 0.043478260869565216,
      "mean_interactions": 1300,
      "failure_classes": {
        "GOAL_RESIDUE_FAILURE": 3
      }
    }
  },
  "failure_counts": {
    "GOAL_RESIDUE_FAILURE": 31
  },
  "stale_knowledge_events": 0,
  "verdict": "ACRE-LC v0.1: GOAL LIFECYCLE MANAGEMENT IS THE PRIMARY FRONTIER",
  "next_frontier": "GOAL LIFECYCLE MANAGEMENT IS THE PRIMARY FRONTIER",
  "interpretation_limit": "A common goal-residue failure prevented later temporal families from being causally interpretable beyond the first frontier; they were attempted but not treated as independent evidence.",
  "claim_scope": "tested controlled long-lived supply-chain/operations simulator only"
}

The frozen core was not modified. Results are reported longitudinally; aggregate success alone is not treated as sufficient evidence of continual stability.

Secondary Mineflayer persistence regression: 3 scenarios were run with one shared persistent ACRE-HAND agent; 1/3 goals succeeded. This is a small regression signal consistent with persistence/goal-state interference, not a full long-lived Minecraft claim.

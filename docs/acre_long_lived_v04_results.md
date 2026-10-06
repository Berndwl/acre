# ACRE-LC v0.4 Results

{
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
}

The v0.4 change is the narrow PCF effect-state/pending-effect repair. The matched 119-goal run reached 119/119; the full 365-day run reached 180/180. Prediction mismatches, stale-knowledge events, insufficient-stock loops, and dynamic repairs remained zero.

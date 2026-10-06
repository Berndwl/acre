# ACRE-TER v0.1 Results

Focused temporal tests: 15/15 PASS.

Historical regression:

```json
{
  "scenario": "stale_stock_B_zero",
  "pre_ter_action": "ORDER",
  "post_ter_action": "ORDER",
  "pre_ter_applicability": "TEMPORAL_DISABLED",
  "post_ter_applicability": "CURRENTLY_INAPPLICABLE",
  "pre_ter_reserve_selected": false,
  "post_ter_reserve_selected": false,
  "post_ter_temporal_enabled": true,
  "expected": "post_TER marks reserve_B CURRENTLY_INAPPLICABLE when current stock is zero"
}
```

The live Mineflayer temporal regression completed 3/3 scenarios with one shared persistent agent and server-authoritative execution. This is a small cross-domain regression, not a general temporal-reasoning claim.

LC-v0.3:

```json
{
  "run_id": "acre_lc_v03_after_ter",
  "controller": "ACRE-HAND",
  "integrated": {
    "run_id": "INTEGRATED_TER_9001",
    "family": "INTEGRATED_TER",
    "seed": 9001,
    "benchmark_valid": true,
    "days": 365,
    "interactions": 1460,
    "goals": 119,
    "goal_success": 117,
    "success_rate": 0.9831932773109243,
    "prediction_mismatches": 0,
    "dynamic_repairs": 0,
    "stale_knowledge_events": 0,
    "insufficient_stock_loops": 0,
    "temporal_refresh_rate": 0.0013698630136986301,
    "unnecessary_refresh_rate": 0.0,
    "stale_evidence_use_rate": 0.0,
    "goal_state_leaks": 0,
    "failure": "TEMPORAL_POST_TER_FAILURE"
  },
  "isolated_temporal_families": [
    {
      "family": "A",
      "seed": 765,
      "days": 55,
      "interactions": 220,
      "goals": 19,
      "goal_success": 19,
      "success_rate": 1.0,
      "stale_knowledge_events": 0,
      "insufficient_stock_loops": 0,
      "temporal_refresh_count": 2,
      "temporal_stale_evidence_uses": 0
    },
    {
      "family": "B",
      "seed": 766,
      "days": 55,
      "interactions": 220,
      "goals": 19,
      "goal_success": 19,
      "success_rate": 1.0,
      "stale_knowledge_events": 0,
      "insufficient_stock_loops": 0,
      "temporal_refresh_count": 2,
      "temporal_stale_evidence_uses": 0
    },
    {
      "family": "C",
      "seed": 767,
      "days": 55,
      "interactions": 220,
      "goals": 19,
      "goal_success": 19,
      "success_rate": 1.0,
      "stale_knowledge_events": 0,
      "insufficient_stock_loops": 0,
      "temporal_refresh_count": 2,
      "temporal_stale_evidence_uses": 0
    },
    {
      "family": "D",
      "seed": 768,
      "days": 55,
      "interactions": 220,
      "goals": 19,
      "goal_success": 19,
      "success_rate": 1.0,
      "stale_knowledge_events": 0,
      "insufficient_stock_loops": 0,
      "temporal_refresh_count": 2,
      "temporal_stale_evidence_uses": 0
    },
    {
      "family": "E",
      "seed": 769,
      "days": 55,
      "interactions": 220,
      "goals": 19,
      "goal_success": 19,
      "success_rate": 1.0,
      "stale_knowledge_events": 0,
      "insufficient_stock_loops": 0,
      "temporal_refresh_count": 2,
      "temporal_stale_evidence_uses": 0
    },
    {
      "family": "H",
      "seed": 772,
      "days": 55,
      "interactions": 220,
      "goals": 19,
      "goal_success": 19,
      "success_rate": 1.0,
      "stale_knowledge_events": 0,
      "insufficient_stock_loops": 0,
      "temporal_refresh_count": 2,
      "temporal_stale_evidence_uses": 0
    },
    {
      "family": "J",
      "seed": 774,
      "days": 55,
      "interactions": 220,
      "goals": 19,
      "goal_success": 19,
      "success_rate": 1.0,
      "stale_knowledge_events": 0,
      "insufficient_stock_loops": 0,
      "temporal_refresh_count": 2,
      "temporal_stale_evidence_uses": 0
    }
  ],
  "prior_lc_v02_integrated": {
    "goal_success": 71,
    "goals": 83,
    "prediction_mismatches": 826,
    "stale_knowledge_events": 64,
    "insufficient_stock_loops": 811,
    "goal_state_leaks": 0
  },
  "lc_v02_timeline_hash": "cc6d13a00770f526",
  "lc_v03_timeline_hash": "dd8821832749a3a0",
  "temporal_relevance_enabled": true,
  "temporal_aging": false,
  "forgetting": false,
  "verdict": "ACRE-TER v0.1: TEMPORAL EVIDENCE RELEVANCE SUPPORTED",
  "claim_scope": "controlled supply-chain/operations simulator only",
  "next_frontier": "POST_TER_REMAINING_CONTINUAL_FAILURE"
}
```

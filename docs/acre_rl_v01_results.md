# Results

{
  "run_id": "acre_rl_v01_pilot",
  "data_feasibility": "DATA_PARTIALLY_READY",
  "dataset": {
    "dataset_version": "acre-rl-v01-decision-v1",
    "dataset_hash": "ebd3506c104eb557b0b1d9b7fe97d610086cb1c8e50a62f559733c4a2d33181f",
    "rows": 1813,
    "decision_points": 200,
    "domains": [
      "minecraft",
      "supply_chain"
    ],
    "candidate_sets_mandatory": true,
    "future_outcomes_excluded_from_features": true,
    "note": "Only traces with reconstructable candidate diagnostics were included."
  },
  "controllers": [
    {
      "controller": "ACRE-HAND",
      "N": 6,
      "success": 6,
      "mean_steps": 3.1666666666666665,
      "mean_fallbacks": 0.0,
      "automation_rate": 0.0
    },
    {
      "controller": "ACRE-BC",
      "N": 6,
      "success": 6,
      "mean_steps": 3.0,
      "mean_fallbacks": 0.5,
      "automation_rate": 0.8611111111111112
    },
    {
      "controller": "ACRE-RL",
      "N": 6,
      "success": 6,
      "mean_steps": 3.0,
      "mean_fallbacks": 0.5,
      "automation_rate": 0.8611111111111112
    },
    {
      "controller": "RL-RAW",
      "N": 6,
      "success": 0,
      "mean_steps": 36.0,
      "mean_fallbacks": 0.5,
      "automation_rate": 0.9861111111111112
    }
  ],
  "verdict": "ACRE-RL v0.1: NO MATERIAL BENEFIT OVER HAND-DESIGNED SELECTION",
  "live_status": "COMPLETED",
  "live_controllers": {"ACRE-HAND": {"N": 5, "success": 5}, "ACRE-RL": {"N": 5, "success": 5}},
  "live_verdict": "ACRE-RL v0.1: FALLBACK TOO EARLY; NO LIVE POLICY AUTOMATION ESTABLISHED",
  "claim_scope": "controlled supply-chain rollout plus live Mineflayer comparison; small N and no arbitrary-domain claim"
}

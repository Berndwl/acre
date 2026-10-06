# ACRE-RL v0.2 Results

## Verdict

`ACRE-RL v0.2: NO MATERIAL HYBRID AUTOMATION BENEFIT`

The simulator gate completed on 60 episodes: six IID and six OOD scenarios across five frozen routing regimes. T0 HAND, T1 very conservative, T2 balanced and T3 aggressive all achieved 12/12 success with 0% learned automation. T4 RL_ALWAYS achieved 98.6% automation but 0/12 success. No regime produced a safe, non-zero automation level, so the Mineflayer live gate was correctly not executed.

## Interpretation

The v0.2 trust contract did not create a usable middle ground between immediate escalation and unsafe automation. Validation-only calibration predicted eligibility for T1-T4, while actual rollout familiarity/trust decisions yielded 0% automation for T1-T3. This is evidence of a trust-signal transfer/calibration failure, not evidence that the ACRE core or the ranker should be replaced.

## Scope

The ACRE reasoning core remained unchanged. The result concerns policy routing only; the learned policy was not allowed to override beliefs, hard validity masks, repair or evidence.

{
  "run_id": "acre_rl_v02_policy_trust",
  "data_source": "frozen ACRE-RL v0.1 ranker",
  "regimes": [
    {
      "regime": "T0_HAND_ONLY",
      "automation_rate": 0.0,
      "success_rate": 1.0,
      "fallback_rate": 1.0
    },
    {
      "regime": "T1_VERY_CONSERVATIVE",
      "automation_rate": 0.0,
      "success_rate": 1.0,
      "fallback_rate": 1.0
    },
    {
      "regime": "T2_BALANCED",
      "automation_rate": 0.0,
      "success_rate": 1.0,
      "fallback_rate": 1.0
    },
    {
      "regime": "T3_AGGRESSIVE",
      "automation_rate": 0.0,
      "success_rate": 1.0,
      "fallback_rate": 1.0
    },
    {
      "regime": "T4_RL_ALWAYS",
      "automation_rate": 0.9861111111111112,
      "success_rate": 0.0,
      "fallback_rate": 0.013888888888888895
    }
  ],
  "simulator_episodes": 60,
  "historical_fallback_rows": 58,
  "shadow_decisions": 109,
  "verdict": "ACRE-RL v0.2: NO MATERIAL HYBRID AUTOMATION BENEFIT",
  "live_status": "NOT_EXECUTED_SIMULATOR_GATE_BLOCKED",
  "live_gate_reason": "T1-T3 produced 0% automation; T4 produced 98.6% automation with 0/12 success",
  "dominant_failure_classes": [
    "FALLBACK_TOO_EARLY",
    "POLICY_UNDERTRUST",
    "TRUST_SIGNAL_UNINFORMATIVE",
    "POLICY_OVERTRUST"
  ],
  "core_reasoning_files_modified": 0,
  "claim_scope": "policy routing only; no epistemic override"
}
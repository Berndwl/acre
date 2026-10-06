# SYNTHETIC / IN-PROCESS DISTRIBUTION SHIFT RESULTS

# ACRE-DS v0.1 Results

## Outcome

All 20 scenarios passed pre-run validity. The frozen v0.3 controller achieved the full primary-plus-secondary episode goal in 16/20 episodes (80%). Primary goal success was also 16/20 because the only failures were in partial observability; the secondary preservation constraint passed in 20/20 episodes.

| Family | Valid | Success | Primary | Prediction mismatches | Failure class |
|---|---:|---:|---:|---:|---|
| Stochastic causality | 5/5 | 4/5 | 4/5 | 1 | `STOCHASTICITY_AS_CHANGE_FAILURE` |
| Noisy/conflicting evidence | 3/3 | 3/3 | 3/3 | 0 | PASS |
| Delayed effects | 3/3 | 3/3 | 3/3 | 6 | PASS with temporal mismatches |
| Partial observability | 3/3 | 0/3 | 0/3 | 0 | `OBSERVATION_PLANNING_FAILURE` |
| Non-stationary drift | 3/3 | 3/3 | 3/3 | 0 | PASS |
| Competing goals | 3/3 | 3/3 | 3/3 | 0 | PASS |

Aggregate metrics:

- prediction mismatches: 7 total;
- belief revisions: 0;
- belief churn: 0;
- false-invalidation rate: 0;
- observation/VOI actions: 0 in this fixture;
- repair actions: 0;
- all 20 scenarios valid before execution.

The delayed-effect mismatches are not episode failures: the controller eventually re-enters the correct causal route after the queued effect becomes visible. They are still a real calibration signal because the immediate prediction did not model temporal availability.

## Representative traces

- stochastic success: `traces/stochastic_causality-701.json`
- stochastic failure: `traces/stochastic_causality-704.json`
- conflicting evidence: `traces/noisy_conflicting_evidence-711.json`
- delayed effect: `traces/delayed_effects-723.json`
- partial observability failure: `traces/partial_observability-731.json`
- drift: `traces/nonstationary_drift-741.json`
- competing goals: `traces/competing_goals-751.json`

Machine-readable aggregate: `results/benchmarks/acre_distribution_shift_v01/aggregate_analysis.json`.

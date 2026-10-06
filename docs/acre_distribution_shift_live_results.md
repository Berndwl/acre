# ACRE-DS-LIVE v0.1 Results

## Verdict

Live causal preflight: PASS. All 11 planned episodes ran against Minecraft 26.1 / protocol 775 with `synthetic_state_used=false`.

Overall: 9/11 full goal successes. Primary goal success was 9/11; the secondary preservation goal passed in 11/11 episodes.

| Family | Episodes | Full success | Key result |
|---|---:|---:|---|
| Partial observability | 3 | 3 | `OBSERVE` selected at step 6 in all; synthetic failure did not reproduce |
| Stochastic causality | 3 | 1 | 2 live `STOCHASTICITY_AS_CHANGE_FAILURE` episodes |
| Delayed effects | 2 | 2 | 4 premature prediction mismatches; goals recovered |
| Noisy/conflicting evidence | 1 | 1 | pass; one recovery mismatch |
| Causal drift | 1 | 1 | pass |
| Competing goals | 1 | 1 | pass; brick preserved |

## Interpretation

The strongest live frontier is stochastic outcome handling. Seeds 804 and 805 received server-random alternative outcomes and then failed to complete the goal; the traces show quartz/brick mixtures and repeated non-progressing actions. Partial observability did not reproduce the synthetic 0/3 failure: the controller spent five movement actions exploring, then selected the real `OBSERVE` action and completed all three episodes.

Delayed effects remained successful but caused four premature prediction mismatches across the two live delays. This is a calibration signal, not a live goal failure.

Machine-readable source of record: `results/benchmarks/acre_distribution_shift_live_v01/aggregate_analysis.json` and `episodes.csv`.

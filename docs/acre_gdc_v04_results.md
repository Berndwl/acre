# ACRE-GDC v0.4 results

## Gate 0

PASS: 20 live trials, quartz 15 / brick 5, no Python outcome injection, no synthetic state.

## Gate 1

On the frozen two-source control, v0.3 failed 2/3 live episodes and reached 48 steps in both failures. The first unexpected physical outcome in both failures was brick; the controller had no alternative-outcome representation or resampling event. v0.4 passed 2/3; the remaining failure exhausted the two-source setup after one bounded resample. Because server RNG replay is not certified, these are replicate outcomes rather than deterministic seed guarantees.

## Gate 4 paired live replicates

| Controller | Condition | N | Success | Mean steps | Median | Step variance | Resamples |
|---|---:|---:|---:|---:|---:|---:|---:|
| v0.3 | 80/20 | 5 | 4/5 (0.80) | 12.8 | 4 | 309.76 | 0 |
| v0.4 SOE | 80/20 | 5 | 4/5 (0.80) | 13.2 | 4 | 303.36 | 0,1,2 distribution |
| v0.3 | 60/40 | 5 | 3/5 (0.60) | 21.6 | 4 | 464.64 | 0 |
| v0.4 SOE | 60/40 | 5 | 3/5 (0.60) | 21.6 | 4 | 464.64 | 0,2 distribution |

False causal invalidations and skill invalidations were zero in all paired rows. The v0.4 improvement is therefore clearest as a mechanism correction and bounded evidence trace, not yet as a statistically established success-rate gain at this small N.

## Gate 5

The v0.4 deterministic regression passed 4/4 live cases, used zero unnecessary resamples, and detected the explicit server world shift in 1/1 regression case while still reaching the feasible goal.

Focused SOE smoke: 9/9. The existing v0.3 focused baseline remains 25 tests from the prior certification line; a full pytest run was unavailable in the embedded environment because `pytest` is not installed.

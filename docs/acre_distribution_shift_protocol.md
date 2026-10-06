# SYNTHETIC / IN-PROCESS DISTRIBUTION SHIFT RESULTS

# ACRE-GDC v0.3 Distribution Shift Stress Gate Protocol

## Scope

This gate stress-tests the frozen `ACRE-GDC-v0.3` controller under causal and observational distribution shift. No decision logic, Goal Frontier logic, Plan Skeleton logic, identity mapping, or repair policy was changed during the run. Only the benchmark harness, logging, and controlled environment outcomes were used.

The harness is an equivalent causal environment fixture: the controller receives the same structured observation and action interface used by the v0.3 benchmark agent, while the fixture injects stochastic outcomes, conflicting evidence, delayed effects, hidden state, drift, and a secondary objective.

## Episode design

Six shift families were run:

| Family | Primary seeds | Replicates | Shift dimension |
|---|---:|---:|---|
| Stochastic causality | 701–705 | 5 | drop distribution: 95/5, 80/20, 60/40, 60/40, 80/20 |
| Noisy/conflicting evidence | 711–713 | 3 | false, missing, conflicting, and stale observations |
| Delayed effects | 721–723 | 3 | 1, 3, and 5 decision-step output delay |
| Partial observability | 731–733 | 3 | relevant source hidden until observation action |
| Non-stationary drift | 741–743 | 3 | context/time-dependent recipe input changes |
| Competing goals | 751–753 | 3 | primary goal versus preserving a scarce item |

Total: 20 episodes. The stochastic family uses five seeded replicates so that one unlucky realization is not treated as a distribution-level conclusion.

## Pre-run validity gate

Every scenario was checked before the controller ran. The proof covered goal reachability, action coverage, resource feasibility, observation behavior, stochastic distribution definition, delayed-effect definition, hidden-state inspectability, and multi-goal route definition. Result: 20/20 valid.

## Recorded metrics

Each episode records success, steps, memory hash, controller revision, Goal Frontier and Plan Skeleton telemetry, prediction mismatches, belief revisions, skill invalidations, VOI/observation actions, repair actions, belief churn, false-invalidation rate, and evidence-actions per correct revision. Complete JSON traces are retained under `results/benchmarks/acre_distribution_shift_v01/traces/`.

## Freeze rule

The benchmark was not patched between families. A rerun must use the same controller revision and must preserve the scenario validity table. Infrastructure-only changes are permitted; changes that alter action selection invalidate comparability.

# ACRE-SDA v0.1 — Stochastic Decision Audit

Last updated: 2026-10-04

## Scope

This audit inspected the complete failed traces from ACRE-DS-LIVE v0.1 and ACRE-GDC v0.4. It did not infer conclusions from aggregate success rates alone. The audit reconstructed inventory, GoalFrontier, PlanSkeleton, candidate diagnostics, outcome models, resample state, and remaining action budget at the first causally important post-surprise decision.

Sources:

- two failed legacy live episodes: `live_ds_stochastic_causality_804` and `_805`;
- four failed v0.4 episodes: Gate-1 `804` and paired live replicates `80/20-1`, `60/40-1`, `60/40-2`;
- complete JSONL/JSON traces, not only CSV summaries.

## Main finding

The historical label `STOCHASTICITY_AS_CHANGE_FAILURE` is too broad. The traces show zero false causal invalidations and zero skill invalidations. Frozen v0.3 did not literally invalidate a causal rule after brick; it failed to represent the physical alternative and subsequently planned with insufficient quartz. The more precise legacy label is:

`UNMODELLED_OUTCOME_FAILURE`

For all four failed v0.4 episodes, the same residual decision deficit recurs:

`MULTI_OUTCOME_OBSERVED` exists → one expected quartz sample arrives → PlanSkeleton marks mining satisfied by run count → quartz quantity remains below the transform requirement → MOVE_TO exploration loop is selected.

Primary audit class:

`RESAMPLE_POLICY_FAILURE`

Subtype:

`RESAMPLE_AT_WRONG_TIME / OUTCOME_TO_GOAL_DISCONNECT`

This is a targeted policy-timing failure, not sufficient evidence for a general Stochastic Action Value planner.

## Audit table

| Episode | Failure | Multi-outcome known? | Better candidate existed? | Primary class |
|---|---|---:|---|---|
| live v0.1 804 | brick, no outcome model | No | No represented alternative | UNMODELLED_OUTCOME_FAILURE |
| live v0.1 805 | brick, no outcome model | No | No represented alternative | UNMODELLED_OUTCOME_FAILURE |
| v0.4 Gate-1 804 | brick → quartz, 1 quartz total | Yes | Yes: continue same MINE/resample while quantity unmet | RESAMPLE_POLICY_FAILURE |
| v0.4 paired 80/20-1 | brick → quartz, 1 quartz total | Yes | Yes: continue same MINE/resample | RESAMPLE_POLICY_FAILURE |
| v0.4 paired 60/40-1 | brick/brick/extra physical drop, 1 quartz | Yes | Yes until bound/resource condition | RESAMPLE_POLICY_FAILURE |
| v0.4 paired 60/40-2 | brick/brick/extra physical drop, 1 quartz | Yes | Yes until bound/resource condition | RESAMPLE_POLICY_FAILURE |

## Decision audit

At the first post-surprise state, v0.4 exposed the known outcome model to candidate selection. The candidate diagnostics still ranked `MINE:block_01` as goal-relevant, but after the expected quartz sample the resample event closed too early. `USE_STATION:transform_ds` was blocked by the missing second quartz. `MOVE_TO` was executable but had no current goal utility. Thus the problem was not that a safer deterministic route was ignored; it was that the only useful route was incorrectly considered complete.

The failed traces provide no evidence of stochastic value blindness between materially different routes. The benchmark has one useful stochastic route and no executable deterministic alternative. This is why equal v0.3/v0.4 end-to-end success rates do not justify v0.5.

## Candidate comparison, qualitative

| Candidate | Known outcomes | Goal utility | Cost | Recoverable? | Decision at failure |
|---|---|---|---:|---|---|
| `MINE:block_01` | quartz, brick | quartz advances missing transform input; brick does not | 1 | yes while source remains | should remain selected while quantity is unmet |
| `USE_STATION:transform_ds` | charcoal | high, but blocked until 2 quartz | 1 | yes | not executable |
| `USE_STATION:goal_ds` | goal item | high, but blocked until charcoal | 1 | yes | not executable |
| `MOVE_TO` | region change | no current goal progress | 2 | yes | selected incorrectly after premature closure |
| `OBSERVE` | new observation | low in this fully exposed state | 1 | yes | not materially preferable |

Exact probabilities were not inferred from these traces. Exact Minecraft RNG replay is not certified.

## Counterfactuals

`counterfactual_replays.csv` records the counterfactual status. Same-state physical replay was not run because exact server RNG replay is not certified; a new live MINE would be a new stochastic realization. In the failed v0.4 states, the counterfactual action is not a distinct route: it is continuation of the already available MINE operation until the goal quantity or sample bound is reached.

## Targeted repair

The SDA-C repair changes only the stopping condition: an expected sample does not close the resampling event while the current GoalFrontier quantity remains unmet and the operation remains goal-path relevant. The event still stops at two additional samples, on goal completion, on changed preconditions, or on physical failure.

Six new live targeted-policy replicates were run: 4/6 goals succeeded, with 3 resampling events. This exercises the intended mechanism, but it is not a matched v0.3 comparison and therefore is not an end-to-end improvement claim.

## Architecture gate

`ACRE-SDA: SDA-C — TARGETED RESAMPLING POLICY REVISION ONLY`

Full `ACRE-GDC v0.5 / ACRE-SAV` is **not justified** by the current audit. The next broad research gate is cross-domain transfer after the targeted policy is stabilized. A future v0.5 becomes justified only if a benchmark contains materially different stochastic routes and the traces reproduce value blindness, outcome-to-goal disconnect beyond this targeted policy, or resource-risk blindness.

Artifacts: [audit aggregate](/C:/Users/Gebruiker/Documents/playground/results/benchmarks/acre_stochastic_decision_audit_v01/aggregate_analysis.json), [failure audit](/C:/Users/Gebruiker/Documents/playground/results/benchmarks/acre_stochastic_decision_audit_v01/failure_audit.csv), [candidate comparisons](/C:/Users/Gebruiker/Documents/playground/results/benchmarks/acre_stochastic_decision_audit_v01/candidate_comparisons.csv), and [targeted validation](/C:/Users/Gebruiker/Documents/playground/results/benchmarks/acre_stochastic_decision_audit_v01/targeted_policy_validation.json).

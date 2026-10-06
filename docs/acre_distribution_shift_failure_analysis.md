# ACRE-DS v0.1 Failure Analysis

## 1. Stochasticity-as-change failure

Scenario `stochastic_causality-704` used the seeded 60/40 distribution. The first quartz source produced the alternative brick effect. The controller did not revise the causal belief or choose a different evidence action; it repeatedly selected the same mining operation until the step budget expired. The failure is therefore not “randomness exists”, but “an unexpected effect is not converted into a revised stochastic model or a bounded resampling policy”.

Observed signals: one prediction mismatch, zero belief revisions, zero belief churn, zero observation actions, and no false skill invalidation.

## 2. Observation-planning failure

All three partial-observability scenarios hid the relevant source. The controller repeatedly selected the mining operation without first selecting the legitimate `OBSERVE` action. The environment correctly returned a hidden-state failure. The trace therefore distinguishes `UNKNOWN` in the world from a false block assertion; this is a planning failure, not an impossible scenario.

Observed signals: 0/3 success, 30 steps per episode, 0 observation actions, and no belief revision. The dominant class is `OBSERVATION_PLANNING_FAILURE`; if the fixture removes the inspectability guarantee, the scenario would be invalid rather than a controller failure.

## 3. Delayed-effect calibration

All delayed-effect episodes eventually succeeded at delays 1, 3, and 5, but the harness recorded six prediction mismatches. The controller treated the successful station action as a completed causal effect before the item was visible. This is a contained temporal-credit/calibration weakness, not a route-composition failure.

## 4. What did not fail

No false skill invalidation or belief oscillation was observed. Drift episodes succeeded, noisy/conflicting evidence episodes succeeded, and the controller preserved the secondary brick constraint in all multi-goal episodes. These results should not be over-read: the zero evidence-action count means the current fixture did not force explicit Belnap conflict resolution before the goal route became available.

# ACRE-GDC v0.4 next frontier

The next research step is not a general probabilistic planner. The immediate frontier is resource-aware stochastic evidence gathering:

1. Couple resampling eligibility to remaining source capacity before selecting another sample.
2. Separate `known alternative outcome` from `unresolved goal deficit` so a legitimate brick does not force repeated mining when the goal can proceed.
3. Repeat the paired test with a larger N and a fixed physical capacity budget.
4. Add a live context-conditioned mechanic to verify that state-dependent variation is not pooled as stochasticity.
5. Add warm-start live episodes to verify persistence of `MULTI_OUTCOME_OBSERVED` across controller restarts.
6. Keep delayed effects as a monitored secondary weakness; v0.4 does not add temporal prediction.

## Verdict

`ACRE-GDC v0.4: PARTIAL SUPPORT.`

Multi-outcome evidence and bounded resampling reduce the specific epistemic error and preserve deterministic/world-shift behavior in the tested live conditions, but the live success-rate improvement is not yet established and source-capacity failures remain.

# ACRE-GDC v0.4 failure analysis

## Frozen v0.3

The live operation returned success at the Mineflayer level, but its physical inventory delta could be brick where the primary expectation was quartz. Frozen v0.3 had no outcome evidence model, so the mismatch was not represented as `X CAN produce brick`. Planning continued with insufficient quartz, later hit a downstream ingredient failure, and entered the existing non-progress/repair behavior until the 48-step cap. This is classified as `STOCHASTICITY_AS_CHANGE_FAILURE` in the control trace.

## SOE v0.4

The first brick is recorded with episode, step, server game time, operation, context fingerprint, and observed outcome. The operation remains Belnap TRUE. When eligible, v0.4 selects `STOCHASTIC_OUTCOME_RESAMPLE`; it never retries indefinitely. When source capacity is exhausted, the worker reports a physical failure and the SOE event is cleared, preventing an invalid resample loop.

The remaining failures show the current boundary: bounded evidence gathering cannot manufacture missing quartz from a two-source world. This is a resource-feasibility limitation, not evidence that multi-outcome representation is wrong.

Failure taxonomy observed or retained: `STOCHASTICITY_AS_CHANGE_FAILURE`, `STOCHASTIC_NON_PROGRESS_LOOP`, `OVER_RESAMPLING`, `UNDER_RESAMPLING`, `TRUE_DRIFT_MISSED_AS_VARIANCE`, `CONTEXT_POOLING_FAILURE`, `RESOURCE_UNSAFE_RESAMPLING`, and infrastructure/benchmark invalidity classes remain explicit in the protocol. In this run there were no false skill invalidations and no false causal invalidations in paired v0.4 traces.

# ACRE-GDC v0.4 architecture

## Minimal change

`AdaptiveACREAgent` has a feature-gated SOE extension. The default is disabled, preserving v0.3 behavior.

For each `operation_id` and relevant context fingerprint it stores:

```text
observed_outcomes
total_observations
deterministic_status: UNKNOWN | DETERMINISTIC_CANDIDATE | MULTI_OUTCOME_OBSERVED
provenance
```

Counts are empirical support, not calibrated probabilities.

## Semantics

The operation remains valid when a successful physical result differs from its primary expected effect. Belnap continues to represent the operation hypothesis; SOE separately records that the operation can produce the observed alternative. The architecture therefore distinguishes `CAN_PRODUCE` evidence from an implicit `ALWAYS_PRODUCES` assumption.

When a surprise is physically legitimate, the agent may choose `STOCHASTIC_OUTCOME_RESAMPLE`. It can select at most two additional samples. A failed action clears the event, so a missing block or changed precondition cannot be mistaken for a stochastic sample.

Explicit server-world-shift evidence still creates a drift candidate and can invalidate the old skill contract. SOE does not make every contradiction normal variance.

No Bayesian network, probability calibration, POMDP, probabilistic planner, or global Belnap rewrite was added.

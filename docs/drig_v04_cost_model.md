# ACRE-DRIG v0.4 — cost model and break-even

Raw resource metrics are primary: observation cost, calls, input/output tokens, warm wall-clock inference latency and controller latency. Time-to-first-token was unavailable from the non-streaming LM Studio endpoint and is recorded as `null`, not estimated. Cold load and estimated VRAM are separate readiness fields.

The transparent sensitivity view is:

`normalized total cost = observation cost + relative model-call cost × model calls`

Model-call weights are swept over `0, 0.25, 0.5, 1, 2, 4, 8, 16`. This avoids choosing one local/cloud economic assumption.

Break-even call-cost thresholds for `PLUS_ACRE` versus `ONLY`:

| Domain | 12B threshold | 27B threshold |
|---|---:|---:|
| Vision | -0.495 | 0.432 |
| Causal | 0.353 | 2.408 |
| Debugging | -0.132 | 2.333 |
| Troubleshooting | -0.731 | 0.693 |
| LifeOps | 0.000 | 1.800 |

A non-positive threshold means ACRE is already no more expensive at zero model-call cost because it also reduced observation cost. For 12B, only causal requires a positive relative call cost (`0.353`) before ACRE is cheaper. For 27B the threshold ranges from `0.432` to `2.408`, because ACRE raises external observation cost while sharply reducing calls.

Ask-user cost remains explicit at 8.0. Energy was not measured because no already-reliable energy instrumentation was present.


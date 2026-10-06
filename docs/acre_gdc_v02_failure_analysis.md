# ACRE-GDC v0.2 Failure Analysis

## Test C — unresolved composition failure

Gate 1 rules out missing operations or a missing adapter path. The live v0.2b trace still selects `assemble_01`/`synth_01` in an unproductive order under the deep chain, accumulates repeated blocked attempts, and does not reach `item_08` within 60 steps. This remains a planner composition/order failure, not an operation-coverage failure.

Repair telemetry was active in Test C (`frontier_version_max=30`, 50 repair actions), but it did not produce a goal-achieving route. This is why it is excluded from the repair-success numerator.

## Test D — repaired world-shift path

The first downstream synthesis failure exposed missing `flint`; the subsequent transform attempt exposed the live scoreboard requirement of three `quartz`. v0.2b retained the producer hypotheses, revised the operation-local quantity, prioritized the producer, and ultimately executed `transform_01` followed by `synth_01`. The episode reached `dragon_breath` at step 20; the control remained unsolved at step 45.

## Interpretation

The result supports dynamic precondition/quantity repair for the certified D shift, but it does not establish universal recovery. In particular, repeated evidence can produce multiple frontier revisions, and C shows that repair state alone is insufficient when the underlying multi-step ordering remains unresolved.

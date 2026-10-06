# ACRE-GDC v0.2a Gate 1 — Test C Operation-Coverage Audit

Gate 1 was completed before changing the repair policy. The audit is evidence-only: it inspects the certified Test C scenario, generated candidates, executable adapter paths, and the completed v0.1 trace. It does not provide the oracle chain to the agent and does not alter runtime policy.

Result: **PASS**

| Check | Result |
|---|---:|
| Required operation coverage | 1.000 |
| Required chain proposal recall | 1.000 |
| Executable adapter path for required operations | Present |
| Root-cause classification | `COMPOSITION_FAILURE` |

All ten unique required operation IDs are represented and were proposed in the trace, including `synth_01` and `assemble_01`. The failure is therefore downstream composition: GDC selected `assemble_01` before `synth_01`, then repeated blocked attempts caused the synth hypothesis to be demoted and the route to collapse.

Canonical evidence: [gate1_test_c_operation_coverage.json](/C:/Users/Gebruiker/Documents/playground/results/benchmarks/acre_gdc_v02/gate1_test_c_operation_coverage.json).

Validity note: this audit is tied to historical scenario hash `a017347f9fb4ca51`, which was later found resource-infeasible by the resource-feasibility gate. The operation-space observation remains useful, but the original Test C outcome must not be used as isolated composition evidence. The corrected canonical Test C uses hash `a617bc195fe91410` and is covered by the v0.3 certification.

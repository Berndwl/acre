# ACRE-DRIG v0.4 — epistemic arbitration

The research router classifies the missing capability as `NO_MODEL`, `SMALL_MODEL`, `LARGE_MODEL`, `OBSERVATION`, `TOOL`, `ASK_USER`, `STOP_GATHERING` or `ACT_NOW`. It is a thin evaluator around the existing DRIG hook, not a new general routing subsystem.

Across 50 fixed episodes:

| Router | Success | Calls | Tokens | End-to-end latency |
|---|---:|---:|---:|---:|
| Always 12B | 0.90 | 1.96 | 939.9 | 6.18 s |
| Always 27B | 0.58 | 1.54 | 515.0 | 54.19 s |
| Static capability router | 0.82 | 1.84 | 825 | 15.48 s |
| Real-LLM self-router | 0.84 | 1.30 | 466 | 3.90 s |
| ACRE epistemic router | 1.00 | 0.20 | 69.3 | 2.49 s |
| Evaluator oracle router | 1.00 | 0.20 | 69.3 | 2.49 s |

The equality with the oracle is benchmark-specific: the controlled cases expose exactly the structured distinctions encoded by the frozen selector. It must not be generalized to arbitrary routing tasks.

The primary real-model failures were early stop, failure to stop, malformed structured output and wrong resource routing. No hidden chain-of-thought is stored; traces contain only selected resource, concise reason code, costs and verified outcomes.


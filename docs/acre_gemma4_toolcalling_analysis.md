# Gemma 4 12B Tool-Calling Analysis

## Main finding

Gemma's raw general-controller behavior was weak, but its constrained semantic behavior was useful. ACRE improved the complete system by taking tool need, tool selection, verification, and stopping out of Gemma's responsibility.

| Model / condition | Tool-needed accuracy | Tool selection | Argument accuracy | Raw schema validity | Unnecessary calls | Missed calls | End-to-end tool success |
|---|---:|---:|---:|---:|---:|---:|---:|
| Gemma raw structured action | 70.0% | 28.6% | 50.0% | 0.0% | 15 | 0 | 28.6% |
| Gemma + deterministic fence adapter | 70.0% | 28.6% | 50.0% | 100% adapter-valid | 15 | 0 | 28.6% |
| Gemma + ACRE Full | 100% system routing | ACRE-selected | 100% on 10-task argument-only subset | gateway validated | 0 on 15 Tier-0 tasks | 0 | 80% overall task success |
| Qwen 27B raw structured action | 70.0% | 0.0% | 0.0% | 5.7% | 15 | 0 | 0.0% |
| Qwen 27B + ACRE Full | 100% system routing | ACRE-selected | not separately rerun | gateway validated | 0 on Tier-0 tasks | 0 | 70% overall task success |

`Tool-needed accuracy` counts unnecessary calls on the 15 no-model tasks as errors. Every raw model response proposed a tool, so both models scored 35/50. Tool-selection accuracy is evaluated only on the 35 tool/model-relevant tasks.

## Failure localization

For Gemma's 35 relevant tasks:

- Need detection: 35/35 calls occurred, but the model also called tools unnecessarily on all 15 deterministic tasks.
- Correct tool: 10/35 (28.6%).
- Correct semantic action: 10/35 (28.6%).
- Argument accuracy on labelled argument tasks: 50%.
- Bare-JSON serialization: 0/35. All outputs were recoverable after removing Markdown code fences.
- Adapter validity: 35/35.
- False-success assumptions without verification: 10/50 (20%). Full ACRE reduced this to 0/50 and recovered all ten injected failures.

The greatest measured gain came from capability routing and responsibility reduction, followed by deterministic interface repair. No model weights or ACRE core logic changed.

Verdict: **ACRE_TOOL_CONTROL_PRIMARILY_ROUTING_BENEFIT**.

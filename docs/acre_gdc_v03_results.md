# ACRE-GDC v0.3 — Results

## Executive result

**Outcome B — partial support.** v0.3 repairs the deep-composition ordering failure observed in v0.2b, while the full deep Test C remains incomplete because the live adapter does not provide enough additional source resource after the required producer runs. The regression gates remain green.

Run: `gdc-v03-20261003T221041Z`  
Artifact directory: `results/benchmarks/acre_gdc_v03/`

## Paired gate results

| Test | v0.2b | v0.3 | v0.3 ordering violations | v0.3 blocked selections |
|---|---:|---:|---:|---:|
| A | pass | pass | 0 | 0 |
| B | pass | pass | 0 | 0 |
| C | fail | fail | 0 | 0 |
| D | pass | pass | 0 | 0 |
| E | pass | pass | 0 | 0 |
| F | pass | pass | 0 | 0 |

Aggregate:

- v0.2b: 5/6 goals achieved, 100 actions, 25 LLM calls, 37,740 tokens.
- v0.3: 5/6 goals achieved, 94 actions, 20 LLM calls, 30,010 tokens.
- Mean hoarding rate: 0.0 for both agents.
- Scenario hashes and memory hashes matched in every pair.
- Test C ordering audit: v0.2b first invalid operation `assemble_01`; v0.3 first plan-ready operation `mine_block_01`.

## D regression improvement

Test D still succeeds, while v0.3 reduces the episode from 20 to 14 steps, from 7 to 2 LLM calls, and from 9 repair actions to 0. This is a regression-preserving improvement, not evidence that all deep chains are solved.

## C interpretation

The candidate reaches the required causal frontier and never executes a blocked downstream composition node. It nevertheless exhausts the currently exposed `block_01` quartz supply before the final repeated transform/synthesis sequence can finish. The remaining failure is therefore resource/adapter feasibility, not the original prerequisite-ordering failure.


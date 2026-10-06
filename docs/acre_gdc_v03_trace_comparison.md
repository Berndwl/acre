# ACRE-GDC v0.3 — Trace Comparison

## Deep Test C

Frozen scenario: `persist_L4_s401_ep2_Y`  
Scenario hash: `a017347f9fb4ca51`  
Memory hash: `ff19f0a5e23591b3`

| Property | v0.2b | v0.3 |
|---|---|---|
| First decisive choice | `assemble_01` at step 8/10 depending on replay | `mine_block_01` as first plan-ready action |
| Readiness state | absent | explicit READY/BLOCKED/SATISFIED |
| Blocked downstream selection | present | 0 |
| Ordering violations | present in causal trace | 0 |
| Final goal | not achieved | not achieved |
| Terminal cause | missing totem after invalid ordering | insufficient exposed quartz/source capacity |

The baseline trace shows positive scores for `assemble_01`, `fuse_01`, and `synth_01` despite missing inputs. The candidate trace performs the available prerequisite chain first: mining, transform, smelt, tool crafting, and amethyst acquisition. It later attempts the remaining prerequisite acquisition and does not bypass the missing resource by executing an invalid consumer.

## Regression Test D

The candidate also changes the trace shape in a beneficial way: it follows plan-ready acquisition and execution directly, reaches the goal in 14 steps, and eliminates the nine baseline repair actions. The baseline reaches the same goal in 20 steps after seven LLM calls.

## Trace sources

- Paired summary: `results/benchmarks/acre_gdc_v03/paired_v02_vs_v03.csv`
- Aggregate summary: `results/benchmarks/acre_gdc_v03/aggregate_analysis.json`
- Plan telemetry: `results/benchmarks/acre_gdc_v03/plan_nodes.csv`
- Ordering telemetry: `results/benchmarks/acre_gdc_v03/ordering_violations.csv`
- Forensic baseline: `docs/acre_gdc_v03_test_c_forensic.md`


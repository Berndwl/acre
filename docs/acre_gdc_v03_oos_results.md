# ACRE-GDC v0.3 — OOS Hardening Results

## Verdict

```text
ACRE-GDC v0.3 OOS HARDENING:
NO NEW DOMINANT ARCHITECTURAL FAILURE IDENTIFIED
```

Run ID: `acre_gdc_v03_oos_hardening_final_20261004T`  
Benchmark revision: `oos-v0.1-frozen-before-outcomes`

All 21 episodes were benchmark-valid and all 21 goals were achieved.

| Family | Valid episodes | Successes | Rate |
|---|---:|---:|---:|
| Depth | 3 | 3 | 100% |
| Branching | 3 | 3 | 100% |
| Multiple routes | 3 | 3 | 100% |
| Scarcity | 3 | 3 | 100% |
| Deceptive branch | 3 | 3 | 100% |
| World-shift reroute | 3 | 3 | 100% |
| Cold start | 3 | 3 | 100% |

Aggregate:

- OOS success rate: `21/21 = 1.000`
- Benchmark-valid episodes: `21/21`
- Ordering violations: `0`
- Blocked candidate selections: `0`
- Mean safe-action hoarding: `0.0`

## Depth scaling

| Causal depth | Success | Actions | LLM calls |
|---:|---:|---:|---:|
| 6 | yes | 7 | 0 |
| 8 | yes | 9 | 0 |
| 10 | yes | 11 | 0 |

The depth family scaled linearly in this tested range without a sharp degradation frontier.

The complete machine-readable evidence is in [aggregate_analysis.json](../results/benchmarks/acre_gdc_v03_oos_hardening/aggregate_analysis.json), [episodes.csv](../results/benchmarks/acre_gdc_v03_oos_hardening/episodes.csv), and [scenario_validity.csv](../results/benchmarks/acre_gdc_v03_oos_hardening/scenario_validity.csv).


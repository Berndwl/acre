# ACRE-GDC v0.3 — Final Certification

## Verdict

```text
V0.3_CERTIFIED_6_OF_6
```

Run ID: `acre_gdc_v03_final_certification_20261004T`  
Benchmark revision: `v0.3-corrected-canonical-C-and-D`

All six valid canonical targeted scenarios were solved in one clean paired run. The v0.3 candidate used the same scenario and memory snapshots as the v0.2b comparator; all memory hashes matched within each pair.

| Test | Success | Steps | LLM calls | Hoarding | Ordering violations | Blocked selections | Final frontier |
|---|---:|---:|---:|---:|---:|---:|---:|
| A | yes | 5 | 0 | 0.0 | 0 | 0 | 0 |
| B | yes | 5 | 0 | 0.0 | 0 | 0 | 0 |
| C | yes | 16 | 2 | 0.0 | 0 | 0 | 0 |
| D | yes | 14 | 2 | 0.0 | 0 | 0 | 0 |
| E | yes | 5 | 0 | 0.0 | 0 | 0 | 0 |
| F | yes | 5 | 2 | 0.0 | 0 | 0 | 0 |

Aggregate v0.3 candidate metrics: 6/6 success, 50 actions, 6 LLM calls, 7,880 tokens, 0 ordering violations, 0 blocked selections, and 0.0 mean safe-action hoarding.

## Certification claim

ACRE-GDC v0.3 successfully solves the corrected targeted live benchmark suite used to develop canonical identity, goal relevance, dynamic frontier repair, and partial-order causal composition.

This does not establish general planning, global optimality, or finite-resource reasoning as a required capability.

## Architecture status

Canonical identity, goal-conditioned relevance, goal frontier, safe-action hoarding suppression, persistence use, cold-start composition, prerequisite ordering, partial-order composition, dynamic frontier repair, quantity/precondition revision, and the tested corrected L4 chain are supported by this certification. Finite-resource reasoning and general planning remain not established as necessary capabilities.

The machine-readable source is [aggregate_analysis.json](../results/benchmarks/acre_gdc_v03_final_certification/aggregate_analysis.json).


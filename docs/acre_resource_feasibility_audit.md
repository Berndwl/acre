# ACRE-GDC Resource Feasibility Gate v0.1 — Audit

## Frozen-world verdict

**TEST C RESOURCE FEASIBILITY: INVALID**

Primary classification:

```text
BENCHMARK_RESOURCE_INFEASIBLE
```

The certified pre-repair world contains two finite `block_01` nodes producing quartz. Initial quartz inventory is zero. No station produces quartz, no renewable quartz source is defined, and no hidden source is present in the scenario configuration.

The valid route needs two `transform_01` runs:

- first run: 2 quartz → 1 charcoal for `craft_tool_01`;
- second run: 2 quartz → 1 charcoal for `synth_01`.

Therefore `MIN_REQUIRED_QUARTZ = 4`, while `TOTAL_PHYSICALLY_OBTAINABLE_QUARTZ = 2`, giving margin `-2`.

The same shortfall also propagates to brick and charcoal: one brick node can support only one of the two downstream consumers, and two quartz nodes can support only one transform run.

## Source classification

The four causal source nodes are finite, one-shot, physically placed, reachable in the scenario, and represented by legitimate `MINE` actions. The failure is not classified as an adapter-unavailable defect: the adapter can acquire each source node once; the benchmark simply does not place enough source capacity for the route.

## ACRE resource defect

No ACRE resource-reasoning defect is established. The v0.3 trace acquired and consumed exactly the available two quartz, then issued unsuccessful acquisition attempts because no further quartz node existed. It did not overconsume quartz on an optional branch and did not make the infeasible world solvable through different scheduling.

## Oracle decision

An oracle/live completion run is not required after the negative capacity margin is established. No real-resource route can complete a four-quartz demand from two finite quartz nodes. A benchmark repair is therefore justified before using C as an agent capability gate.

## Benchmark-only repair result

The benchmark was repaired without changing ACRE-GDC v0.3: two additional finite `block_01` quartz nodes were added, preserving the chain, recipes, goal, spawn, regions, distractors, and mechanics. The repaired scenario hash is `a617bc195fe91410`; the memory hash remained `ff19f0a5e23591b3`.

The unchanged v0.3 controller then achieved Test C in 16 steps, with 2 LLM calls, 0 ordering violations, and 0 blocked-candidate selections. This confirms the previous C failure was benchmark resource capacity, not evidence of an ACRE finite-resource reasoning defect.

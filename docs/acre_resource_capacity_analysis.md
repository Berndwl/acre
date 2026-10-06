# ACRE-GDC Resource Feasibility Gate v0.1 — Capacity Analysis

## Resource table

| Resource | Minimum required | Physical capacity | Margin | Classification |
|---|---:|---:|---:|---|
| quartz | 4 | 2 | -2 | finite one-shot source shortfall |
| brick | 2 | 1 | -1 | finite one-shot source shortfall |
| charcoal | 2 | 1 | -1 | derived from available quartz |
| clay_ball | 1 | 1 | 0 | derived from one brick |
| amethyst_shard | 1 | 1 | 0 | finite one-shot source |
| phantom_membrane | 1 | 1 | 0 | conditional recipe output |
| totem_of_undying | 1 | 1 | 0 | conditional recipe output |

## Source table

| Resource | Source | Type | Capacity | Reachable | Adapter action |
|---|---|---|---:|---|---|
| quartz | `block_01@(101,81,98)` | finite one-shot | 1 | yes | `MINE:block_01` |
| quartz | `block_01@(103,81,105)` | finite one-shot | 1 | yes | `MINE:block_01` |
| brick | `block_02@(105,81,99)` | finite one-shot | 1 | yes | `MINE:block_02` |
| amethyst_shard | `block_03@(115,81,111)` | finite one-shot | 1 | yes | `MINE:block_03` |

The required source table and machine-readable values are preserved in [resource_capacity.csv](../results/benchmarks/acre_resource_feasibility_gate/resource_capacity.csv) and [resource_sources.csv](../results/benchmarks/acre_resource_feasibility_gate/resource_sources.csv).

## Minimal benchmark repair

The benchmark was repaired by adding exactly two additional `block_01` quartz nodes. The chain depth, operations, recipes, goal, spawn, regions, distractors, and mechanics remain unchanged. This supplies 4 quartz total, giving zero quartz slack: the route is exactly feasible and still tests conservation.

## Repaired replay

The benchmark-only replay is stored separately under `results/benchmarks/acre_gdc_resource_gate_repair/`. The paired result is:

| Controller | Goal | Steps | LLM calls | Ordering violations | Blocked selections |
|---|---:|---:|---:|---:|---:|
| v0.2b | pass | 21 | 7 | 0 | n/a |
| v0.3 | pass | 16 | 2 | 0 | 0 |

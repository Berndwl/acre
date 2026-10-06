# ACRE-GDC Resource Feasibility Gate v0.1 — Trace Analysis

## ACRE v0.3 quartz ledger

The preserved v0.3 trace acquired two quartz and consumed both in the first transform:

| Step | Operation | Acquired | Consumed | Remaining quartz capacity | Result |
|---:|---|---:|---:|---:|---|
| 1 | `mine_block_01` | 1 | 0 | 1 | success |
| 2 | `mine_block_01` | 1 | 0 | 0 | success |
| 3 | `transform_01` | 0 | 2 | 0 | success |
| 8 onward | `mine_block_01` retries | 0 | 0 | 0 | block missing |

The first seven successful operations produce the expected partial chain: two quartz, one charcoal, one brick, one clay ball, one stone pickaxe, and one amethyst shard. The final two quartz needed for the second transform do not exist in the frozen world.

## Attribution

There is no earlier ACRE resource mistake to identify. The first impossible requirement is structural: the minimum route demands four quartz while the world contains two. This is not `RESOURCE_OVERCONSUMPTION`, `RESOURCE_RESERVATION_FAILURE`, or `RESOURCE_QUANTITY_PLANNING_FAILURE`; those diagnoses require a physically feasible route.

The machine-readable ledger is [acre_quartz_ledger.csv](../results/benchmarks/acre_resource_feasibility_gate/acre_quartz_ledger.csv), and the aggregate verdict is [aggregate_analysis.json](../results/benchmarks/acre_resource_feasibility_gate/aggregate_analysis.json).

The repaired replay uses all four quartz nodes: two for the first transform, two for the second transform, and completes `synth_01` followed by `assemble_01`. This is exact-budget execution: no quartz slack is available.

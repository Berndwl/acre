# ACRE-GDC v0.3 — Test C Forensic Analysis

## Frozen baseline

This analysis uses the completed v0.2b live trace without changing planner logic.

- Scenario: `persist_L4_s401_ep2_Y`
- Scenario hash: `a017347f9fb4ca51`
- Memory hash: `ff19f0a5e23591b3`
- v0.2b run: `gdc-20261003T153459Z`
- Agent: `ACRE-GDC`, dynamic repair enabled
- Horizon: 60 steps
- Result: goal not achieved

The full pre-v0.3 trace is preserved at `results/benchmarks/acre_gdc_v02/trace_persist_L4_s401_ep2_Y_ACRE-GDC.jsonl`.

## Ground-truth causal DAG

The evaluator-side operation dependency graph is:

```text
item_08 / heart_of_the_sea
└─ assemble_01
   ├─ item_07 / clay_ball
   │  └─ smelt_01
   │     └─ item_02 / brick
   │        └─ mine_block_02
   └─ item_06 / totem_of_undying
      └─ synth_01
         ├─ item_05 / phantom_membrane
         │  └─ fuse_01
         │     ├─ item_04 / amethyst_shard
         │     │  └─ mine_block_03 [requires stone_pickaxe]
         │     └─ item_02 / brick
         │        └─ mine_block_02
         └─ item_03 / charcoal
            └─ transform_01
               └─ item_01 / quartz
                  └─ mine_block_01
```

The tool branch is a prerequisite for `mine_block_03`:

```text
mine_block_01 -> transform_01 -> craft_tool_01 -> stone_pickaxe
```

The valid route also requires movement to the region containing the deep-resource block and downstream stations.

## Quantity-expanded feasibility

The unique-operation DAG is not sufficient because producer operations may need to execute more than once:

| Resource | Producer | Consumers | Minimum required production |
|---|---|---|---:|
| quartz | `mine_block_01` | `transform_01` twice | 4 |
| charcoal | `transform_01` | `craft_tool_01`, `synth_01` | 2 |
| brick | `mine_block_02` | `smelt_01`, `fuse_01` | 2 |
| clay_ball | `smelt_01` | `assemble_01` | 1 |
| amethyst_shard | `mine_block_03` | `fuse_01` | 1 |
| phantom_membrane | `fuse_01` | `synth_01` | 1 |
| totem_of_undying | `synth_01` | `assemble_01` | 1 |

Thus a feasible execution must revisit `mine_block_01`, `transform_01`, and `mine_block_02` after earlier consumers have run. The v0.2 oracle lists unique causal operations, but the live adapter exposes consumable inventory, so v0.3 must represent remaining quantities rather than mark each operation simply satisfied.

## ACRE-known graph at the first invalid choice

At step 8, ACRE’s persisted hypotheses marked all relevant operations `TRUE`, including:

```text
transform_01, craft_tool_01, smelt_01, fuse_01, synth_01, assemble_01
```

The internal goal path included all of them, but it did not expose predecessor edges or a READY/BLOCKED state for each candidate. Its evaluator-only frontier correctly identified `mine_block_01` and `mine_block_02` as frontier candidates, but policy selection still treated downstream operations as executable goal-path alternatives.

## Ordering constraints

The important precedence constraints are:

```text
mine_block_01[2] < transform_01[1]
transform_01[1] < craft_tool_01
craft_tool_01 < mine_block_03
mine_block_02[1] < smelt_01
smelt_01 < assemble_01
mine_block_03 < fuse_01
mine_block_02[2] < fuse_01
fuse_01 < synth_01
mine_block_01[4] < transform_01[2]
transform_01[2] < synth_01
synth_01 < assemble_01
```

`assemble_01` must not execute before `synth_01`; `synth_01` must not execute before `fuse_01` and the second charcoal production; `fuse_01` must not execute before its second brick and the tool-gated amethyst mining.

## First invalid decision

At step 8:

- Inventory: `stone_pickaxe=1`, `clay_ball=1`, `amethyst_shard=1`, plus a non-goal `raw_iron` drop.
- Goal frontier: `mine_block_01`, `mine_block_02`.
- Selected action: `assemble_01`.
- Candidate state: `assemble_01`, `fuse_01`, and `synth_01` all had positive goal relevance and equal combined score (`0.48`); none was marked blocked by unsatisfied inputs.
- Valid alternatives: `mine_block_02` was the immediate prerequisite acquisition for the brick branch; `mine_block_01` was the producer needed for another transform/charcoal cycle.
- Consequence: the worker rejected `assemble_01` for missing totem. Repair then selected `synth_01` and `fuse_01` while their inputs were also absent, creating avoidable contradictions and stale frontier revisions.

This is the decisive v0.2b error: goal relevance was available, but dependency readiness and lookahead were not.

## Resource and irreversibility audit

- `quartz` is consumed by `transform_01`; it must be reacquired for the second charcoal cycle.
- `charcoal` is consumed by both `craft_tool_01` and `synth_01`; one production is insufficient.
- `brick` is consumed by both `smelt_01` and `fuse_01`; one mining action is insufficient.
- `smelt_01` and station recipes are inventory-consuming operations. They are not safely interchangeable with “operation satisfied” flags.
- No irreversible world-state commitment is required to explain the first failure. The primary issue is readiness plus quantity scheduling, not an irreversible lock.

## Exact failure classification

Primary:

```text
PREREQUISITE_ORDERING_FAILURE
QUANTITY_SCHEDULING_FAILURE
COMPETING_GOAL_RELEVANT_ACTIONS
MISSING_LOOKAHEAD
KNOWN_CHAIN_EXECUTION_FAILURE
```

Secondary:

```text
RESOURCE_CONSUMPTION_CONFLICT
STALE_FRONTIER_DEPENDENCY
```

The evidence supports a minimal causal plan skeleton with partial-order readiness and quantity-expanded resource accounting. A full general planner is not justified by this gate.

## v0.3 paired replay result

The frozen scenario was replayed with the v0.3 plan skeleton under the same scenario and memory hashes. The candidate produced `mine_block_01` as its first plan-ready action, recorded zero ordering violations, and selected zero blocked candidates. It therefore removes the original v0.2b causal ordering failure.

The candidate still did not achieve the goal within 60 steps. After the available quartz was consumed, the live adapter exposed no further successful `block_01` acquisition, so the remaining repeated transform/synthesis demand could not be satisfied. This is a resource-availability/adapter-capacity limitation discovered after ordering was repaired; it does not invalidate the ordering result.

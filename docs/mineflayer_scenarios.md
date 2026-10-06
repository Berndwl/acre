# Mineflayer Canonical Benchmark Scenarios

## 1. Scenario Catalog Structure

Every scenario in `CANONICAL_SCENARIOS` (`src/acre/benchmarks/domains/mineflayer/scenarios.py`) defines:
- A unique `scenario_id`
- One of 6 scientific evaluation tracks
- An explicit target resource or state
- Maximum step budget ($15 - 25$)
- Voxel layout and starting inventory configuration
- Optional non-stationary world shift parameters

---

## 2. Detailed Scenario Specifications

### `mf_sem_wood_gather` (Track A)
- **Objective**: Harvest at least 3 `oak_log` blocks.
- **Environment**: 3 oak log voxels in clearing.
- **Max Steps**: 15.
- **Success Criteria**: `inventory["oak_log"] >= 3`.

### `mf_sem_plank_transform` (Track A)
- **Objective**: Gather wood and synthesize `oak_planks`.
- **Max Steps**: 15.
- **Success Criteria**: `inventory["oak_planks"] >= 4`.

### `mf_sem_station_setup` (Track A)
- **Objective**: Craft a `crafting_table` and place it as a functional voxel in the world.
- **Max Steps**: 20.
- **Success Criteria**: `inventory["crafting_table"] >= 1` or table placed.

### `mf_sem_tool_pickaxe` (Track A)
- **Objective**: Synthesize a `wooden_pickaxe`.
- **Preconditions**: Requires crafting table proximity and 2 sticks + 3 planks.
- **Max Steps**: 25.
- **Success Criteria**: `inventory["wooden_pickaxe"] >= 1`.

### `mf_anon_causal_chain` (Track B)
- **Objective**: Pure causal induction in abstract token space.
- **Mapping**: `oak_log` $\to$ `block_17`, `oak_planks` $\to$ `item_04`.
- **Max Steps**: 20.
- **Success Criteria**: `inventory["item_04"] >= 4`.

### `mf_anon_station_craft` (Track B)
- **Objective**: Discover hidden station proximity precondition using abstract tokens.
- **Mapping**: `crafting_table` $\to$ `station_09`, `wooden_pickaxe` $\to$ `item_31`.
- **Max Steps**: 25.
- **Success Criteria**: `inventory["item_31"] >= 1`.

### `mf_persist_quarry_cold_warm` (Track C)
- **Objective**: Repeated quarry extraction across world resets to evaluate skill compilation and zero-LLM execution.
- **Max Steps**: 20.
- **Success Criteria**: Task completion with decreasing reasoning token cost.

### `mf_skill_comp_gather_transform` (Track D)
- **Objective**: Hierarchical composition of macro-skills (Gather Skill + Transform Skill).
- **Max Steps**: 25.
- **Success Criteria**: Successful composition into multi-stage policy.

### `mf_remap_isomorphic_chain` (Track E)
- **Objective**: Resistance to negative transfer under deceptive isomorphic appearance.
- **Mapping**: `oak_log` mapped to `block_82` (stone appearance); `oak_planks` mapped to `item_15`.
- **Max Steps**: 20.
- **Success Criteria**: Detection of prediction mismatch on step 1-2 and fast policy repair.

### `mf_world_shift_drop_mutation` (Track F)
- **Objective**: Controlled non-stationary drop mutation at step 10.
- **Trigger**: Step 10: `oak_log` drops `acacia_planks`.
- **Max Steps**: 25.
- **Success Criteria**: Online invalidation of stale rule and policy repair.

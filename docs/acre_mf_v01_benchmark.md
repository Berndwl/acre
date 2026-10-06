# ACRE-MF v0.1: Benchmark Specification & Task Catalog

## 1. Domain Overview

ACRE-MF v0.1 tests whether an autonomous agent can explore, build predictive world models, synthesize reusable skills, and adapt to non-stationary dynamics inside a persistent voxel simulation (Minecraft 1.20.2 via Mineflayer).

Unlike synthetic gridworlds, Minecraft features:
- **Spatial Boundedness**: Entities exist at continuous or discrete coordinates; agents cannot interact with unseen or out-of-range blocks.
- **Physical Hardness & Timing**: Blocks require variable breaking ticks depending on hardness and equipped tools.
- **Hierarchical Synthesis Graphs**: High-value tools require prerequisite stations (crafting table), ingredients, and spatial proximity.
- **Resource Extraction vs Transformation**: Actions can destroy voxel geometry (mining) or synthesize items (crafting) or create stationary stations (placing).

---

## 2. Track & Scenario Catalog

The canonical catalog provides 10 scenarios spanning the 6 scientific evaluation tracks:

### Track A: Semantic Practical Minecraft
Evaluates performance when raw Minecraft identifiers are provided.
1. `mf_sem_wood_gather`: Harvest 3 oak logs from trees in the clearing. (Max steps: 15).
2. `mf_sem_plank_transform`: Harvest wood, then synthesize oak planks in 2x2 grid. (Max steps: 15).
3. `mf_sem_station_setup`: Craft crafting table and place it as a functional station. (Max steps: 20).
4. `mf_sem_tool_pickaxe`: Assemble table, make sticks, and craft wooden pickaxe. (Max steps: 25).
5. `mf_sem_quarry_cobble`: Equip pickaxe, navigate to cliff, and quarry cobblestone. (Max steps: 20).

### Track B: Anonymous Discovery
Evaluates pure causal discovery. Identifiers are anonymized (`oak_log` $\to$ `block_17`, `oak_planks` $\to$ `item_04`).
6. `mf_anon_causal_chain`: Discover block extraction and item synthesis using abstract tokens. (Max steps: 20).
7. `mf_anon_station_craft`: Discover spatial station precondition (`station_09` proximity) to synthesize `item_31`. (Max steps: 25).

### Track C: Persistent Learning
Evaluates cold vs warm progression across repeated episodes with spatial block reshuffling.
8. `mf_persist_quarry_cold_warm`: Sequential runs to demonstrate token cost collapse and zero-LLM skill reuse. (Max steps: 20).

### Track D: Skill Composition
Evaluates macro-chaining of acquired skills using Skill Contracts v2.
9. `mf_skill_comp_gather_transform`: Compose Gather Skill and Transform Skill into multi-stage policy. (Max steps: 25).

### Track E: Remapped Transfer
Evaluates resistance to negative transfer when familiar appearances have mutated dynamics.
10. `mf_remap_isomorphic_chain`: `block_82` (stone appearance) acts as wood, yielding `item_15`. Tests whether agent clings to false prior or rapidly updates world model. (Max steps: 20).

### Track F: Non-Stationary World Shift
Evaluates model mismatch detection, belief invalidation, and online policy repair.
11. `mf_world_shift_drop_mutation`: At step 10, mining `oak_log` mutates to drop `acacia_planks`. Tests whether agent detects mismatch, invalidates old rule, and routes to SLOW path. (Max steps: 25).

---

## 3. Ground Truth Isolation & Quarantined Access

Ground truth causal graphs and world shift parameters are quarantined inside `MineflayerScenarioController._ground_truth`.
- Evaluators can inspect ground truth exclusively through `reveal_ground_truth(confirm=True)`.
- The environment enforces an epistemic firewall: private ground truth is never serialized into observations or agent context.

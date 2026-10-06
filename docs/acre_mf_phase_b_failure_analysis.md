# ACRE-MF Strong Live Baseline Benchmark
## Phase B: Architectural Failure Modes & Forensic Autopsy (MF-SLB-B)

**Date:** 2026-10-02  
**Benchmark ID:** `MF-SLB-B v0.1`  
**Focus:** Detailed forensic post-mortem of cold-start failures at Levels 2–5.

---

## 1. Introduction: The Central Mystery of Phase A

In Phase A, both Adaptive ACRE and Qwen Plan + Executor achieved 0% success on Levels 2–5 under a budget of 10 LLM calls. A natural hypothesis was that 10 calls was simply too restrictive for discovering multi-step causal graphs, and that increasing the budget to 24 or 100 calls would unlock solutions.

Phase B thoroughly tested this hypothesis with budgets up to 100 calls and 150,000 tokens.
**Result:** 0% success across all non-L1 levels.
This document provides the precise architectural root causes for both systems.

---

## 2. Adaptive ACRE Architectural Failure: Recipe Shadowing & Fast-Route Trapping

### 2.1 The Multi-Recipe Station Disambiguation Defect
In Level 1, `station_01` hosts exactly one recipe: `transform_01` (converts `iron_nugget` $\rightarrow$ `flint`).
In Level 2 and above, `station_01` is overloaded with multiple distinct recipes:
- Recipe 1: `transform_01` (`iron_nugget` $\rightarrow$ `flint`)
- Recipe 2: `craft_tool_01` (`flint` + `iron_nugget` $\rightarrow$ `iron_pickaxe`)

In the frozen ACRE agent (`src/acre/benchmarks/agents/qwen_plan_executor.py` and `_select_action` / `_compute_voi`):
1. Candidate station actions are keyed solely on station alias: `USE_STATION station_01`.
2. The agent's VOI evaluator scores the epistemic gain of interacting with `station_01` as a monolithic entity.
3. Once the agent executes `transform_01`, the station interaction returns `success=True`.
4. The router registers high confidence on `station_01`.
5. However, `craft_tool_01` requires a distinct combination of inputs (`flint` + `iron_nugget`) and produces a tool. Because the agent cannot separately address or evaluate `craft_tool_01` in its action selection space, the simpler recipe **permanently shadows** the advanced recipe.

### 2.2 The FAST-Route Trap in Levels 4 and 5
On Levels 4 and 5, ACRE only made **4.0 LLM calls total** before falling into an inescapable loop:
- Trace log evidence:
  ```text
  Step 01 | SLOW  | MINE block_01 -> PASS
  Step 02 | SLOW  | MINE block_01 -> PASS
  Step 03 | SLOW  | MINE block_02 -> PASS
  Step 04 | SLOW  | TRANSFORM station_01 -> PASS
  Step 05 | FAST  | USE_STATION station_01 -> FAIL (missing items)
  Step 06 | FAST  | USE_STATION station_01 -> FAIL
  ...
  Step 35 | FAST  | USE_STATION station_01 -> FAIL
  ```
- Because the router considered the action `USE_STATION station_01` to be governed by a compiled or high-priority contract, it routed the action through FAST execution without delegating to the SLOW route (LLM).
- Consequently, even with a budget of 100 calls, ACRE used only 4 calls and idled out on physical steps.

---

## 3. Qwen Plan + Executor Architectural Failure: Premature Spatial Transitions

### 3.1 Greedy Spatial Progression
In Levels 2 through 5, the environment contains two regions: `REGION_A` (where basic resources and `station_01` reside) and `REGION_B` (where advanced minerals like `block_03` and `station_02` reside).
To solve the scenario:
1. The agent must mine resources in `REGION_A`.
2. Transform resources at `station_01` in `REGION_A`.
3. Craft a tool (`iron_pickaxe`) at `station_01` in `REGION_A`.
4. Only THEN move to `REGION_B`.
5. Mine `block_03` using the crafted tool.

In Qwen Plan + Executor:
- The planner's heuristic planning mechanism uses forward greedy search to reach the goal item (`item_04` in `REGION_B`).
- Seeing that `block_03` is in `REGION_B`, the planner schedules:
  ```text
  Step 01: MINE block_01
  Step 02: MINE block_01
  Step 03: MINE block_02
  Step 04: MINE block_02
  Step 05: TRANSFORM station_01
  Step 06: MOVE_TO REGION_B
  Step 07: MINE block_03
  ```
- Crucially, step 06 moves to `REGION_B` **before** crafting the pickaxe!

### 3.2 Spatial Deadlock in REGION_B
Once in `REGION_B`:
1. Step 07 executes `MINE block_03`.
2. Live Minecraft rejects the action: `requires_tool: iron_pickaxe`. The bot receives 0 drops.
3. This triggers the causal replanning trigger: `ACTION_FAILURE`.
4. The agent invokes Qwen to replan.
5. In its prompt, the agent's current region is `REGION_B`. The planner sees recent error `tool required`, and generates a plan to mine `block_01` and craft.
6. But `block_01` is physically located in `REGION_A`!
7. The bot attempts `MINE block_01` while physically standing in `REGION_B`. The live Mineflayer bot cannot dig a block across the region boundary. The action fails immediately.
8. This triggers another `ACTION_FAILURE`, causing another LLM replanning call.
9. The agent enters a replanning thrash cycle: `MINE block_01` (fail) $\rightarrow$ `OBSERVE` $\rightarrow$ `MINE block_01` (fail) until all physical steps (20 to 35 steps) expire.

---

## 4. Why More Budget Cannot Overcome Architectural Flaws

| System | Flaw | Why Increasing Budget Fails |
| :--- | :--- | :--- |
| **Adaptive ACRE** | Action space keys stations by alias, not recipe; FAST route lacks negative feedback interruption | ACRE never calls the LLM once it enters the FAST loop; having 100 available calls is useless if 0 are requested |
| **Qwen Plan+Executor** | Lack of global spatial-dependency tracking; replanning generates out-of-region actions | Each additional call generates the same invalid action (`MINE block_01` while in `REGION_B`), consuming calls without progress |

---

## 5. Cold Start vs. Longitudinal Learning

These findings reveal a profound insight for cognitive architectures:
- **Cold-start discovery of long-horizon causal chains is an artificial and brittle test.**
- In real-world exploration, intelligent agents do not re-discover fire and metallurgy from scratch within 20 physical actions on every task.
- Intelligent behavior arises from **persistence**: transferring learned skill contracts (e.g., "how to craft a pickaxe") across episodes so that higher-level planning can operate on compiled primitives.
- This leads directly to the core rationale for **Phase C (Cold vs. Warm Persistence)**.

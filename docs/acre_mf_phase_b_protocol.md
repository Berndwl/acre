# ACRE-MF Strong Live Baseline Benchmark
## Phase B: Live Cold-Start Budget Curves & Thresholds (MF-SLB-B) — Preregistration Protocol

**Date:** 2026-10-02  
**Status:** FROZEN  
**Benchmark ID:** `MF-SLB-B v0.1`  
**Execution Environment:** LIVE_MINEFLAYER against `127.0.0.1:25565` (Minecraft Java Edition 26.1)

---

## 1. Executive Summary & Objective

Phase A established that under a strict 10-call cold-start budget:
- Both **Adaptive ACRE** and **Qwen Plan + Executor** achieve 100% success on Level 1 (basic discovery).
- Both architectures fail Levels 2–5 under 10 calls without warm memory or prior skill contracts.
- **Qwen + Raw Memory** failed 100% across all levels (dominated baseline).

Phase B investigates the central scientific question:
> **At what LLM-call and token budgets do Adaptive ACRE and Qwen Plan + Executor begin to solve each difficulty level from a cold start? Does either architecture consistently require fewer generative reasoning resources to reach the same success level?**

---

## 2. Invariants & Scope

1. **State Authority:** Minecraft Java Server (`127.0.0.1:25565`) is the sole causal authority. Real block destruction, real physical movement, real inventory mutations, and real server scoreboard world shifts. No simulation or synthetic state fallbacks.
2. **Architecture Freeze:** `src/acre/core/` is frozen. No modifications to Belnap lattice, VOI, adaptive tri-route thresholds, Skill Contracts v2, or memory consolidation.
3. **Planner Freeze:** Qwen Plan + Executor architecture remains unchanged: multi-step plan generation via Qwen, deterministic step execution, re-invocation only on failure, contradiction, novel sensory state, plan invalidation, or plan completion.
4. **No Persistence:** Every episode is an independent cold start with no cross-episode knowledge transfer, no preserved world model, and no pre-warmed skill contracts.
5. **Fresh Seeds:** Primary evaluation uses fresh paired seeds `[201, 202, 203, 204, 205]` not previously inspected or used for tuning.
6. **Strict Pairing:** For every (difficulty, seed, budget), both agents receive identical arena layout, spawn point, aliases, resource allocations, and scoreboard mechanics (`HASH_ACRE == HASH_QWEN`).

---

## 3. Experimental Variables

### 3.1 Primary Agents
- **Adaptive ACRE:** Frozen epistemic core, tri-route FAST/MEDIUM/SLOW routing, Belnap 4-valued state, Value of Information (VOI) action selection, Skill Contracts v2 execution, prediction model. Calls LLM only on SLOW route.
- **Qwen Plan + Executor:** Stateful LLM planner. Generates multi-step plans, executes deterministically via executor without step-by-step LLM calls, replans on standard causal triggers.
- **Oracle (Control):** Optimal known path (0 LLM calls) used to certify solvability across all seeds.

### 3.2 Difficulty Levels (L1–L5)
- **L1 (Basic Discovery):** 3 mechanics, 1 region, 0 shifts, 0 distractors (Max steps: 15). Goal: `item_03`.
- **L2 (Multi-Step):** 5 mechanics, 2 regions, 0 shifts, 1 distractor (Max steps: 20). Goal: `item_04`.
- **L3 (Full Chain + Shift):** 7 mechanics, 2 regions, 1 world shift, 2 distractors (Max steps: 25). Goal: `item_06`.
- **L4 (Complex + Unknown-Unknown):** 9 mechanics, 2 regions, 1 shift + 1 unknown-unknown, 3 distractors (Max steps: 30). Goal: `item_08`.
- **L5 (Full Stress):** 11 mechanics, multi-station branch, 2 shifts, 4 distractors (Max steps: 35). Goal: `item_10`.

### 3.3 LLM-Call & Token Budgets
| Call Budget | Token Ceiling | Classification |
| :---: | :---: | :--- |
| **4** | 6,000 | Ultra-constrained (L1 verification / L2 lower bound) |
| **8** | 12,000 | Low budget |
| **12** | 18,000 | Medium-low budget (near Phase A threshold) |
| **16** | 24,000 | Medium budget |
| **24** | 36,000 | High budget |
| **UNLIMITED** | 150,000 | Practically unlimited (safety ceiling: 100 calls, 150 HL actions) |

---

## 4. Evaluation Strategy: Adaptive Threshold Search

To ensure rigor while maintaining computational feasibility across live Minecraft interactions:
1. **L1 Control Check:** Evaluated at lowest budget (4 calls) to confirm no regression from Phase A.
2. **L2–L5 Evaluation:** Evaluated across the budget matrix. Monotonic threshold search identifies:
   - `MIN_CALL_BUDGET_FOR_SUCCESS`
   - `MIN_TOKEN_USAGE_FOR_SUCCESS`
3. **Outcome Categorization:**
   - `SUCCESS_BELOW_BUDGET`
   - `SUCCESS_AT_BUDGET`
   - `BUDGET_EXHAUSTED`
   - `ARCHITECTURAL_FAILURE`
   - `RESOURCE_FAILURE`
   - `INFRASTRUCTURE_FAILURE`

---

## 5. Statistical & Analytical Metrics
- Paired completion rates (McNemar's test, $\alpha=0.05$).
- Marginal value of additional calls ($\Delta \text{Success} / \Delta \text{Calls}$).
- Tokens and calls consumed per discovered mechanic and per successful episode.
- Mid-episode world shift resilience (calls remaining at shift vs. calls used post-shift).
- Inference saturation point for each architecture.

---

## 6. Research Questions (B1–B20)
- **B1:** At what call budget does ACRE first solve L2 reliably?
- **B2:** At what call budget does Qwen Planner first solve L2 reliably?
- **B3:** Repeat for L3–L5.
- **B4:** Does ACRE reach success at lower budgets?
- **B5:** Does Qwen reach the same success if given unlimited inference?
- **B6:** Does ACRE reach the same success if given unlimited inference?
- **B7:** Which architecture saturates earlier?
- **B8:** Which consumes fewer actual calls despite identical ceilings?
- **B9:** Which consumes fewer tokens per successful task?
- **B10:** Does ACRE reserve more inference capacity for post-shift recovery?
- **B11:** Does Qwen overspend calls during initial planning?
- **B12:** Does ACRE fail because the correct hypothesis is never proposed?
- **B13:** Does Qwen fail because its plans omit the correct hidden mechanic?
- **B14:** At what difficulty does each architecture become architecture-limited rather than budget-limited?
- **B15:** Does the Phase A 20% vs 20% result disappear when budgets increase?
- **B16:** Does either architecture achieve success at L5 cold start?
- **B17:** How steeply do costs grow with difficulty?
- **B18:** Does ACRE's structured reasoning produce better sample efficiency?
- **B19:** Is Qwen Plan + Executor competitive when cost is ignored?
- **B20:** What budget should be recommended for the later Cold vs. Warm Persistence benchmark?

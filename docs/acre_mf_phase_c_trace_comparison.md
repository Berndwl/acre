# ACRE-MF Phase C: Trace Comparison & Divergence Analysis
## Paired Empirical Trace Analysis: Persistent ACRE vs Fresh ACRE

**Date:** 2026-10-02  
**Benchmark ID:** `MF-PERSIST v0.1`  
**Scenario Analyzed:** `persist_L2_s401_ep2_Y` (Level 2, Seed Family 401, Layout Y)  

---

## 1. Experimental Conditions

Both agents operated in the **exact same Minecraft world**:
- Identical platform, block coordinates, station coordinates, spawn position, and server state.
- Goal: `item_04` (`phantom_membrane`), requiring tool craft at `station_01` and mining `block_03`.
- The **only difference**:
  - `Persistent ACRE`: Loaded consolidated memory from Episode 1 (containing verified skills for `MINE:block_01` and `TRANSFORM:station_01`).
  - `Fresh ACRE`: Started with a clean slate (0 prior skills, 0 prior mechanics).

---

## 2. Same-State Divergence Audit

| Step | Agent | Route | Action | Target | Outcome | Inventory After | Telemetry / Mechanism |
|---|---|---|---|---|---|---|---|
| **Step 1** | **Persistent** | `MEDIUM` | `MINE` | `block_01` | PASS | `{'brick': 1}` | Explores known target in new position. |
| | **Fresh** | `MEDIUM` | `MINE` | `block_01` | PASS | `{'brick': 1}` | Explores novel block. |
| **Step 2** | **Persistent** | `MEDIUM` | `MINE` | `block_01` | PASS | `{'brick': 2}` | Probes second block. |
| | **Fresh** | `MEDIUM` | `MINE` | `block_02` | PASS | `{'brick': 1, 'copper_ingot': 1}` | Probes alternative block for diversity. |
| **Step 3** | **Persistent** | `MEDIUM` | `USE_STATION` | `station_01` | FAIL | `{'brick': 2}` | Probes station; missing ingredients. |
| | **Fresh** | `MEDIUM` | `USE_STATION` | `station_01` | FAIL | `{'brick': 1, 'copper_ingot': 1}` | Probes station; fails. |
| **Step 4** | **Persistent** | `SLOW` | `MINE` | `block_01` | PASS | `{'brick': 3}` | Reverts to known resource. |
| | **Fresh** | `SLOW` | `USE_STATION` | `station_01` | FAIL | `{'brick': 1, 'copper_ingot': 1}` | Re-attempts alternative recipe. |
| **Step 5** | **Persistent** | **`FAST`** | `MINE` | `block_01` | PASS | `{'brick': 4}` | **DIVERGENCE:** Invokes compiled skill via FAST route. |
| | **Fresh** | **`SLOW`** | `MINE` | `block_01` | PASS | `{'brick': 2, 'copper_ingot': 1}` | Still evaluating hypotheses on SLOW route. |
| **Steps 6–14** | **Fresh** | `SLOW`/`MED` | `MINE`/`CRAFT` | `block_03` | **PASS** | `{'phantom_membrane': 1}` | **FRESH ACHIEVES GOAL AT STEP 14!** |
| **Steps 6–30** | **Persistent** | `FAST`/`MED` | `MINE` | `block_01` | PASS | `{'brick': 18}` | **PERSISTENT HOARDS 18 BRICKS AND FAILS!** |

---

## 3. Forensic Interpretation

1. **How Persistent Memory Caused the Divergence:**
   At Step 5, Persistent ACRE possessed a compiled `Skill Contract v2` for `MINE:block_01:mine_block_01` with high confidence ($0.95$). Because the skill was available, VOI candidate selection awarded it a high score, routing directly to `FAST`.
2. **The Exploration Lockout:**
   Fresh ACRE, having NO compiled skills, was forced onto the SLOW route. The SLOW route's epistemic uncertainty compelled the agent to try a diverse sequence of unvalidated operations: mining `block_02`, crafting `tool_01`, and mining `block_03`.
3. **The Architectural Lesson:**
   Without goal-directed causal planning, persistent skills act as an "attractor" toward low-risk, safe-action execution. The agent is trapped by its own competence at simple tasks.

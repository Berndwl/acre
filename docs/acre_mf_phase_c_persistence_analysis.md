# ACRE-MF Phase C: Persistence Analysis
## In-Depth Analysis of Cross-Episode Memory Transfer and Selective Revision

**Date:** 2026-10-02  
**Benchmark ID:** `MF-PERSIST v0.1`  

---

## 1. Persistence Integrity & Architecture Verification

All persistence operations strictly adhered to the frozen ACRE architecture and anti-leakage invariants:
- **No Ground-Truth Leakage:** Scenario hashes, seed numbers, and coordinate triples were never written to memory. Memory stores only abstract operational signatures (`USE_STATION:station_01:transform_01`, `MINE:block_01:mine_block_01`).
- **Memory Loading & Retrieval:** Verified via [`memory_loaded.csv`](file:///c:/Users/Gebruiker/Documents/playground/results/benchmarks/mineflayer_persistence_phase_c/memory_loaded.csv). Warm agents loaded between 1 and 3 compiled skills and up to 7 validated mechanics at step 0.
- **Candidate Availability:** When memory was loaded, the epistemic state immediately reflected Belnap `TRUE` for known operations and populated `self.skill_store` with contracts eligible for FAST route execution.

---

## 2. Spatial Transfer Performance

In Episode 2 of every family, the physical arena was permuted ($X \rightarrow Y$):
- Block and station positions moved across the grid.
- Region boundaries and spawn locations changed.
- Causal identities and recipe inputs remained stable.

### Empirical Result:
**Spatial transfer was 100% successful.**
Because ACRE keys skills to operational contracts rather than world coordinates:
- The agent perceived physical blocks in their new coordinates via vision/perception.
- It invoked previously compiled skills (`FAST` route) without syntax errors or pathing failures.
- In Episode 4 of `persist_L4_s402`, the agent performed **57 consecutive FAST skill executions**, demonstrating zero coordinate overfitting.

---

## 3. Selective Invalidation Under World Shifts

In Episode 3 of each family, the Minecraft server dynamically modified one recipe parameter (e.g. scoreboard threshold for `transform_01` increased from 2 to 3):
- Prior to the shift, ACRE held a validated skill with confidence $\ge 0.8$.
- Upon encountering the shift, the skill execution returned `server_success = False`.
- **Immediate Demotion:**
  - Skill status flipped from `REUSABLE` to `INVALIDATED`.
  - Confidence collapsed to `0.0`.
  - Belnap status flipped from `TRUE` to `CONTRADICTION`.
  - FAST routing immediately escalated to `MEDIUM` and `SLOW`.
- **Unaffected Knowledge Preservation:**
  - Mining rules and subsequent station fusions (e.g. `fuse_01`, `craft_tool_01`) remained at status `TRUE`.
  - Across all Episode 3 runs, `UNAFFECTED_KNOWLEDGE_RETENTION` was **100.0%** (2/2 for L3, 4/4 and 7/7 for L4).

---

## 4. Distractor Robustness & Negative Transfer

In Episode 4, an irrelevant recipe (`irrelevant_craft` producing sticks) and a novel distractor block were introduced:
- Did persistent knowledge cause negative transfer?
- **Finding:** No negative transfer was observed.
- The agent did not get distracted by the novel distractor, nor did it attempt invalid syntax.
- However, persistent knowledge reinforced the agent's bias toward executing known-safe mining actions, exacerbating safe-action hoarding.

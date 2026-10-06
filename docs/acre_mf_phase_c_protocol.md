# ACRE-MF Phase C: Persistence vs Goal-Directed Composition (MF-PERSIST)
## Preregistration Protocol & Experimental Design

**Date:** 2026-10-02  
**Status:** FROZEN BEFORE PRIMARY EXECUTION  
**Benchmark ID:** `MF-PERSIST v0.1`  
**Target:** Hardened Adaptive ACRE on Live Minecraft Java Server (`127.0.0.1:25565`)  
**Backend:** `LIVE_MINEFLAYER` (Server Authoritative)  
**Inference Budget Ceiling:** 16 LLM calls, 24,000 tokens  
**Target Difficulties:** Level 2, Level 3, Level 4  
**Longitudinal Seed Families:** Fresh seeds `[401, 402, 403, 404, 405]`  

---

## 1. Central Research Question

> When ACRE encounters the same causal mechanics across multiple episodes with different spatial layouts, does retained knowledge materially reduce rediscovery cost and enable previously unsolved deep tasks?
> And critically: if persisted knowledge is available but the goal is still not completed, is the remaining bottleneck goal-directed causal composition rather than memory?

---

## 2. Hypotheses

- **$H_1$ (Persistence Solves Convergence):** Deep task failures in cold start were caused by rediscovery overhead. With persisted causal knowledge, warm episodes succeed rapidly with sharply reduced LLM calls, physical interaction steps, and experiments.
- **$H_2$ (Persistence Improves Efficiency Only):** Persistence reduces calls and redundant experiments, but deep goal completion remains limited by causal planning/composition.
- **$H_3$ (Goal-Directed Composition Bottleneck):** Even with 80–100% of the causal graph known and persisted at episode start, the agent cannot compose a multi-stage goal sequence and saturates into safe-action hoarding.

---

## 3. Architecture & Parameter Freeze

1. **Architecture Freeze:** Current Hardened ACRE is 100% frozen:
   - `ActionCandidate` with operation signatures
   - Belnap 4-valued epistemic state
   - Value of Information (VOI) scoring
   - Skill Contracts v2
   - FAST / MEDIUM / SLOW routing tier
   - Loop escape invariant (`MAX_CONSECUTIVE_IDENTICAL_FAILED_FAST_ACTIONS <= 1`)
   - Proposal recall invariant (`OPERATION_PROPOSAL_RECALL = 1.0`)
   - No backward chaining, no new planner, no controllability model added.
2. **Fixed Physical Horizons:**
   - Level 2: 30 steps
   - Level 3: 45 steps
   - Level 4: 60 steps
3. **Fixed LLM Budget:**
   - 12 baseline calls, hard ceiling of 16 calls, 24,000 tokens max.

---

## 4. Longitudinal Episode Structure (Per Seed Family)

Each seed family consists of 4 sequential episodes with identical causal mechanics but altered spatial configurations:

1. **Episode 1 (COLD):**
   - Clean slate: zero prior memory, empty skill store, empty world model.
   - Spatial layout: Layout $X$.
   - Consolidates verified mechanics and skills upon completion.
2. **Episode 2 (WARM — Spatial Permutation):**
   - Loads consolidated memory from Episode 1.
   - Spatial layout: Layout $Y$ (permuted block & station coordinates; mechanics identical).
   - Paired control: `Adaptive ACRE Fresh` runs on identical Layout $Y$ with zero memory.
3. **Episode 3 (WARM — World Shift):**
   - Loads consolidated memory.
   - Spatial layout: Layout $Z$.
   - A hidden server-side world shift occurs mid-episode (modifying one recipe requirement).
   - Tests selective invalidation: does the agent revise only the shifted mechanic while preserving unaffected knowledge?
   - Paired control: `Adaptive ACRE Fresh`.
4. **Episode 4 (WARM — Distractor Robustness):**
   - Loads consolidated memory.
   - Spatial layout: Layout $W$.
   - Novel distractor block and unused station recipe introduced.
   - Tests negative transfer vs focus retention.
   - Paired control: `Adaptive ACRE Fresh`.

---

## 5. Memory Layers & Persistence Boundary

The persistence mechanism enables only existing ACRE memory structures:
- **EVENTS:** Epistemic interaction history and failure fingerprints.
- **WORLD MODEL:** Verified causal mechanics (`when -> effect`) with Belnap status `TRUE`.
- **SKILLS:** Reusable `Skill Contracts v2` bound to verified operation candidates.

**Prohibited Information (Zero Leakage):**
- No scenario seeds or ground truth IDs.
- No absolute arena coordinates (spatial positions must be perceived afresh).
- No unobserved recipes or future world-shift schedules.
- No trajectory playback.

---

## 6. Primary Evaluator-Side Metrics

1. `WARM_CALL_REDUCTION`: $1 - \frac{\text{Calls}_{\text{Persistent}}}{\text{Calls}_{\text{Fresh}}}$
2. `WARM_ACTION_REDUCTION`: $1 - \frac{\text{Steps}_{\text{Persistent}}}{\text{Steps}_{\text{Fresh}}}$
3. `PERSISTENCE_CAPABILITY_GAIN`: $\text{Success}_{\text{Persistent}} - \text{Success}_{\text{Fresh}}$
4. `REDISCOVERY_RATE`: $\frac{\text{Previously Known Mechanics Probed As Novel}}{\text{Total Known Mechanics}}$
5. `UNCHANGED_KNOWLEDGE_RETENTION`: Fraction of non-shifted mechanics preserved after world shift.
6. `REQUIRED_CHAIN_KNOWN_FRACTION`: Fraction of ground-truth goal causal path known at episode start.
7. `SAFE_ACTION_HOARDING_RATE`: Proportion of physical actions spent on redundant known-safe gathering.
8. `GOAL_DIRECTED_COMPOSITION_FAILURE`: Classified when $\ge 75\%$ of required chain is known, but agent fails to synthesize final goal.

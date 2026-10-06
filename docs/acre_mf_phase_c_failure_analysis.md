# ACRE-MF Phase C: Failure Analysis
## Complete Failure Taxonomy & Forensic Diagnosis

**Date:** 2026-10-02  
**Benchmark ID:** `MF-PERSIST v0.1`  

---

## 1. Distribution of Failure Modes

Across 81 live Minecraft episodes:

| Failure Classification | Count | Percentage |
|---|---|---|
| `PROGRESS_SATURATION` | 68 | 84.0% |
| `GOAL_DIRECTED_COMPOSITION_FAILURE` | 13 | 16.0% |
| `ACTION_REPRESENTATION_FAILURE` | 0 | 0.0% |
| `PROPOSAL_RECALL_FAILURE` | 0 | 0.0% |
| `ROUTING_FAILURE` | 0 | 0.0% |
| `NEGATIVE_TRANSFER` | 0 | 0.0% |
| `INFRASTRUCTURE_FAILURE` | 0 | 0.0% |

---

## 2. Forensic Analysis of Failure Modes

### 2.1 `PROGRESS_SATURATION` (84.0% of failures)
- Occurs primarily in **Cold episodes** and **unexplored Level 3 / Level 4 scenarios**.
- The agent explores the first 2–3 mechanics, then reaches an epistemic plateau where untried complex operations fail due to unmet prerequisites.
- The agent ceases discovering new mechanics and repeats accessible physical actions until the step limit is reached.

### 2.2 `GOAL_DIRECTED_COMPOSITION_FAILURE` (16.0% of failures)
- Occurs specifically in **Warm Persistent episodes** (Level 2 families 401 & 402, and Level 4 family 402).
- The agent starts the episode with 75%–80% of the ground truth causal tech tree already verified and compiled into reusable skills.
- Instead of using this knowledge to plan a forward execution path to the goal, the agent becomes trapped in a "safe-action hoarding" loop: executing trusted skills on known blocks (mining 20+ times) because these skills offer guaranteed success without risk.
- The agent never transitions from gathering raw materials to executing station transformations.

---

## 3. Invariant Verification

1. **Loop Escape Invariant:** `MAX_CONSECUTIVE_IDENTICAL_FAILED_FAST_ACTIONS <= 1` was strictly preserved. Failed actions immediately escalated.
2. **Proposal Recall:** `OPERATION_PROPOSAL_RECALL = 1.0` was maintained throughout.
3. **No Infrastructure Failures:** All 81 episodes ran with zero server crashes, network drops, or worker deadlocks.

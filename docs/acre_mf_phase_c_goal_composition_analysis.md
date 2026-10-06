# ACRE-MF Phase C: Goal-Directed Causal Composition Analysis
## Dissection of the Goal-Directed Composition Bottleneck

**Date:** 2026-10-02  
**Benchmark ID:** `MF-PERSIST v0.1`  

---

## 1. The Central Scientific Paradox

In earlier benchmarks (MF-SLB Phase B and MF-HORIZON), ACRE's failures on multi-step tasks were hypothesized to stem from:
1. *Insufficient physical step horizon* (falsified in MF-HORIZON).
2. *Insufficient inference budget* (falsified in MF-SLB Phase B and MF-HORIZON).
3. *Rediscovery cost / episodic amnesia* (tested here in MF-PERSIST).

In MF-PERSIST, we eliminated episodic amnesia. In Level 2 (families 401 & 402) and Level 4 (family 402), ACRE entered warm episodes with **75% to 80% of the ground-truth causal graph already discovered, validated, and loaded into persistent memory**.

### The Unexpected Outcome:
Despite knowing the necessary causal transformations, **Persistent ACRE failed 100% of warm episodes**.
In Level 2, the Cold agent succeeded in 14 steps, whereas the Persistent agent on the exact same world stalled and hit the 30-step limit with 0 completions.

---

## 2. Anatomical Breakdown: The Safe-Action Hoarding Trap

Why did memory harm rather than accelerate goal achievement?

```
┌────────────────────────────────────────────────────────┐
│               Persistent Memory Loaded                 │
│  - MINE(block_01) -> item_01 (VALIDATED, FAST)         │
│  - MINE(block_02) -> item_02 (VALIDATED, FAST)         │
│  - TRANSFORM(station_01) -> item_03 (VALIDATED)        │
└───────────┬────────────────────────────────────────────┘
            │
            ▼
┌────────────────────────────────────────────────────────┐
│            Candidate Generation & VOI Scoring          │
│  - Untested candidates: VOI = 0.50                     │
│  - Known MINE: VOI = 0.89 (when items < 2 or active)   │
│  - Known Skills: Confidence = 0.95 (Eligible for FAST) │
└───────────┬────────────────────────────────────────────┘
            │
            ▼
┌────────────────────────────────────────────────────────┐
│           Action Selection & Route Selection           │
│  -> Chooses MINE(block_01) via FAST                    │
│  -> Succeeded! (Inventory increments)                  │
│  -> Skill reinforced (Confidence = 0.95)               │
│  -> Next Step: MINE(block_02) via FAST                 │
│  -> Succeeded!                                         │
│  -> Repeats 28+ times (Hoarding 20+ items)             │
│  -> NEVER triggers multi-station synthesis!            │
└────────────────────────────────────────────────────────┘
```

### The Mechanism:
1. **Low-Risk Reward Trapping:**
   Mining actions for `block_01` and `block_02` are zero-risk, high-confidence operations. In the absence of a backward-chaining goal planner that mandates:
   > *"You have 2 items; stop mining and walk to station 01 to craft tool 01"*
   the local VOI and candidate evaluation sees that mining succeeds reliably and provides guaranteed sensory confirmation.
2. **Missing Precondition Deadlocks:**
   In cold starts, the agent tries random actions, fails, escalates to SLOW route, and prompts the LLM for exploration. But in warm starts, the agent possesses trusted skills; it executes on the FAST route without triggering LLM re-planning!
3. **Absence of Goal Inversion:**
   ACRE lacks an explicit causal planner that starts at `goal_item`, computes the backward dependency graph, and suppresses operations that do not advance the current frontier.

---

## 3. Evaluator-Side Diagnostics

| Metric | Cold (Ep 1) | Warm Persistent (Ep 2) | Diagnostic Implication |
|---|---:|---:|---|
| `REQUIRED_CHAIN_KNOWN_FRACTION` | 0.40–0.80 | **0.80** | Agent knows almost the entire causal graph. |
| `SAFE_ACTION_HOARDING_RATE` | 0.00 | **0.967–1.000** | 97–100% of actions are spent repeating safe mining. |
| `GOAL_RELEVANT_ACTION_RATE` | 0.357 | **0.000–0.033** | Almost zero actions contribute to goal synthesis. |
| `FRONTIER_DISTANCE` | 0 (Solved) | **3 (Stalled)** | Agent never transitions from gathering to synthesis. |

---

## 4. Formal Architectural Classification

This failure is formally certified as:
# **`GOAL_DIRECTED_COMPOSITION_FAILURE`**

Defined as:
> An architectural condition where an agent holds verified epistemic beliefs and functional skill contracts covering $\ge 75\%$ of the required causal transitions, yet its action selection policy fails to assemble and sequence those operations toward the final goal state.

Memory is **not** the bottleneck. The bottleneck is the **absence of goal-directed causal composition**.

# ACRE-MF Cold-Start Horizon Gate (MF-HORIZON)
## Preregistration Protocol & Experimental Design

**Date:** 2026-10-02  
**Status:** FROZEN  
**Benchmark ID:** `MF-HORIZON v0.1`  
**Target:** Hardened Adaptive ACRE on Live Minecraft Java Server (`127.0.0.1:25565`)  
**Architecture Freeze:** 100% Frozen (Epistemic Core & Hardened Agent untouched)  
**Inference Budget Freeze:** 24 LLM calls, 36,000 tokens ceiling (frozen across all primary ladder steps)

---

## 1. Central Hypothesis

- **$H_0$ (Architectural Ceiling):** Level 4 and Level 5 failures persist even when physical action horizons are expanded $2\times$ to $3\times$. The failures are fundamentally architectural (e.g. goal convergence, planning horizon, or spatial deadlock).
- **$H_1$ (Physical Horizon Bound):** Level 4 and Level 5 failures are primarily physical horizon-limited. When given sufficient physical interaction steps ($45–75$ steps for L4, $50–100$ steps for L5), Hardened ACRE discovers and executes the multi-step causal tech tree from a cold start without persistence.

---

## 2. Experimental Ladder & Scenarios

### 2.1 Target Scenarios (Fresh Hardening Seeds)
- **Level 2 Control:** Seed `302` (the sole failing seed from the Hardening Gate at 20 steps).
  - Ladder: `[20 (baseline), 30]`
- **Level 4:** Seeds `301`, `302`, `303` (9 mechanics, 2 regions, 1 world shift + 1 item instability unknown-unknown, 3 distractors).
  - Ladder: `[30 (baseline), 45, 60, 75]`
- **Level 5:** Seeds `301`, `302`, `303` (11 mechanics, multi-station branch, 2 regions, 2 world shifts, 4 distractors).
  - Ladder: `[35 (baseline), 50, 75, 100]`

### 2.2 Adaptive Stop Rule
For each seed:
1. Run horizon $H_i$.
2. If goal is achieved: **STOP** (record $H_i$ as `MIN_SUCCESSFUL_HORIZON`).
3. If run fails, inspect progress curve:
   - If `PROGRESS_SATURATION` is detected (10+ steps without discovering a new mechanic or advancing the goal chain) or an architectural deadlock occurs: **STOP** (classify failure mode).
   - If agent was still discovering new mechanics or actively progressing through the causal graph when max steps expired: proceed to next horizon $H_{i+1}$.

---

## 3. Evaluator-Side Metrics (Ground Truth Auditing Only)

The agent receives **zero** ground truth telemetry. The following metrics are computed post-hoc from server logs and state snapshots:
1. `MECHANIC_PROGRESS`: $\frac{\text{Validated Mechanics}}{\text{Total Hidden Mechanics}}$
2. `GOAL_CHAIN_PROGRESS`: $0.0$ to $1.0$ fraction of tech-tree depth reached.
3. `FRONTIER_DISTANCE`: Minimum number of causal operations remaining to goal at episode termination.
4. `DISCOVERY_VELOCITY`: New validated mechanics discovered per 10-step window.
5. `PROGRESS_SATURATION`: Boolean flag triggered if a 10-step window yields 0 new mechanics and 0 goal advancement.
6. `HORIZON_OVERHEAD`: $\frac{\text{ACRE Physical Steps}}{\text{Oracle Physical Steps}}$.
7. `MAX_CONSECUTIVE_IDENTICAL_FAILED_FAST_ACTIONS`: Must remain $\le 1$.
8. `OPERATION_PROPOSAL_RECALL`: Must remain $1.0$.

---

## 4. Failure Classification Taxonomy

- `HORIZON_LIMITED`: Agent actively making causal progress; no loops or deadlocks; terminated purely by step budget.
- `PROGRESS_SATURATION`: 10+ actions with 0 new mechanics discovered and 0 goal-chain advancement.
- `ACTION_REPRESENTATION_FAILURE`: Inability to distinguish distinct operations on the same target.
- `PROPOSAL_RECALL_FAILURE`: Evaluator-side operation never proposed by agent.
- `ROUTING_FAILURE`: Agent misroutes action to wrong tier (e.g. invalid FAST loop).
- `WORLD_SHIFT_RECOVERY_FAILURE`: World shift occurs and invalidates prior belief, but agent fails to adapt.
- `RESOURCE_EXHAUSTION`: Depletion of non-renewable items before goal reached.
- `GOAL_CONVERGENCE_FAILURE`: Agent discovers all mechanics but cannot sequence final synthesis.
- `INFRASTRUCTURE_FAILURE`: Disconnection, server timeout, or network crash.

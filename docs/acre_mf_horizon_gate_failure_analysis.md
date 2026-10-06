# ACRE-MF Cold-Start Horizon Gate (MF-HORIZON)
## Forensic Failure Analysis

**Date:** 2026-10-02  
**Status:** COMPLETE  
**Benchmark ID:** `MF-HORIZON v0.1`  

---

## 1. Primary Research Question Addressed

> Did Hardened Adaptive ACRE fail Level 4 and Level 5 during earlier benchmarks because the physical action horizon was too narrow (e.g. 30 or 35 steps), or is cold-start exploration bounded by an intrinsic cognitive bottleneck?

---

## 2. Failure Classification Breakdown

Out of 14 live ladder runs on Minecraft Java 26.1:

| Failure Mode | Count | Share |
|---|---|---|
| `PROGRESS_SATURATION` | **14** | **100.0%** |
| `HORIZON_LIMITED` | 0 | 0.0% |
| `ACTION_REPRESENTATION_FAILURE` | 0 | 0.0% |
| `PROPOSAL_RECALL_FAILURE` | 0 | 0.0% |
| `ROUTING_FAILURE` | 0 | 0.0% |
| `INFRASTRUCTURE_FAILURE` | 0 | 0.0% |

### Key Diagnostic Distinction:
- **`HORIZON_LIMITED`** requires that at the moment step budget is exhausted, the agent was still discovering new mechanics or advancing along the causal goal chain within the final 10 steps.
- **`PROGRESS_SATURATION`** is diagnosed when $\ge 10$ consecutive physical steps elapse with zero new mechanics discovered and zero advancement toward the goal chain.

Every single episode triggered `PROGRESS_SATURATION`. In fact, in most episodes, saturation set in by step 15–20.

---

## 3. Dissection of the Saturation Mechanism

### 3.1 What Hardening Successfully Fixed
The previous hardening gate resolved two critical architectural defects:
1. **Multi-operation representation**: `ActionCandidate` with operation signatures ensured that multiple recipes at the same station (`station_01:transform_01`, `station_01:craft_tool_01`, `station_01:assemble_01`) were treated as distinct nodes in the epistemic graph. Proposal recall remained $1.0$.
2. **Loop escape**: Fast-route looping on repeated failed interactions was eliminated (`MAX_CONSECUTIVE_IDENTICAL_FAILED_FAST_ACTIONS = 1`). Whenever an action failed, it escalated immediately.

### 3.2 The Remaining Cold-Start Bottleneck
Despite these fixes, why did the agent saturate?

1. **Greedy Resource Hoarding / Heuristic Exploitation**:
   When intermediate station operations failed due to unsatisfied complex preconditions (e.g., missing multi-item recipe inputs or un-smelted carriers), the VOI and heuristic candidate scoring shifted weight back to accessible, known-valid physical actions—predominantly mining `block_01` or `block_02`.
   - In Episode 14 (Horizon 60, Budget 100 calls), between steps 18 and 60, the agent mined `block_02` 20+ times, amassing 23 `copper_ingot` and 2 `allium`.
   - Because `MINE:block_02` reliably succeeded and returned observations, the local reward/epistemic gradient did not compel the agent to discard its inventory and search for non-obvious station transformations.

2. **Inference Ceiling vs. Episodic Horizon**:
   In Episode 14, we provided a massive 100-call LLM budget and 150,000 token limit. The agent only utilized **30 LLM calls**! It stopped calling the SLOW route because its epistemic state reached a stable fixed point: known stations had been probed once or twice, recipes had failed with current inventory, and the FAST/MEDIUM routes took over.

3. **Multi-Region Co-Coordination Gap**:
   In Level 4 and Level 5, the causal dependency graph spans across regions (`REGION_A` and `REGION_B`) and requires carrying transformed intermediate materials from `station_01` in Region A to `station_02` in Region B. The cold-start agent, having zero memory of the global graph topology, explores Region A, gets stuck on prerequisites, and fails to systematically shuttle across boundaries with the correct intermediate payload.

---

## 4. Conclusion on $H_0$ vs $H_1$

Expanding the physical action horizon from 30/35 to 45, 60, 75 steps provided zero capability uplift. The agent does not fail because it runs out of time while executing a working solution; it fails because cold-start heuristic search cannot synthesize a 9-to-11 step causal dependency chain without prior episodic structure.

Therefore, **cross-episode persistence is fundamentally required for capability**, not merely for efficiency.

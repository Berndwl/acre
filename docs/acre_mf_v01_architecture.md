# ACRE-MF v0.1: Architecture & System Design
**Mineflayer Cross-Domain Scientific Benchmark**

## 1. Executive Summary

ACRE-MF v0.1 evaluates whether the **frozen ACRE epistemic core** (`src/acre/core/`), originally validated on software investigation (`ACRE-RW`), can discover, maintain, compose, and revise causal world models in a persistent interactive voxel world (`Mineflayer` / Minecraft 1.20.2), or whether its empirical strengths were overfitted to software-specific cues (AST syntax, stack traces, compiler logs, git history).

The architecture maintains a strict, uncompromised boundary between **high-level epistemic intelligence** (hypothesis tracking, Belnap lattice truth values, predictive world models, value of information [VOI], and skill compilation) and **low-level sensory-motor execution** (pathfinding nodes, jump physics, dig ticks, block placements).

---

## 2. High-Level System Architecture

```
+---------------------------------------------------------------------------------------+
|                               FROZEN ACRE EPISTEMIC CORE                             |
|  - Belnap 4-Valued Lattice (TRUE, FALSE, BOTH, NEITHER)                              |
|  - Active Hypothesis Engine & Predictive World Model                                  |
|  - Value of Information (VOI) Action Selector & Lookahead Entropy Reducer            |
|  - Adaptive Router (FAST Path / MEDIUM Path / SLOW Path)                              |
|  - Skill Contracts v2 Library & Macro-Procedure Synthesizer                          |
|  - Continual Learning Memory (CLM) & Episodic Consolidation                           |
+---------------------------------------------------------------------------------------+
                                           ^
                                           | (GenericObservationEnvelope / GenericActionEnvelope)
                                           v
+---------------------------------------------------------------------------------------+
|                            ACRE BENCHMARK LAB ADAPTER LAYER                           |
|  - MineflayerObservationAdapter (Spatial Bounding, Inventory, Health, Aliasing)      |
|  - MineflayerActionAdapter (High-Level Action Translation: MINE, CRAFT, PLACE, MOVE)  |
|  - SemanticLeakageAuditor (Zero Raw Identifier Enforcement in Anon/Remap Modes)      |
|  - Quarantined Ground Truth Isolation Barrier                                         |
+---------------------------------------------------------------------------------------+
                                           ^
                                           | (NDJSON stdio IPC / In-Process Pure Python Engine)
                                           v
+---------------------------------------------------------------------------------------+
|                         MINEFLAYER BRIDGE SIDECAR & SIMULATOR                         |
|  - Node.js Sidecar (`mineflayer_bridge/bridge.js` @ Node v24.14.1)                   |
|  - Pinned Ecosystem: mineflayer 4.20.1, mineflayer-pathfinder 2.4.5, prismarine-*   |
|  - Deterministic In-Process Fallback Engine (`InProcessVoxelSimulator`)              |
|  - Low-Level Action Breakdown: Movement Nodes, Jumps, Dig Ticks, Crafting Clicks     |
+---------------------------------------------------------------------------------------+
```

---

## 3. Action Granularity & Separation of Concerns

Low-level pathfinding, jump physics, and tick-by-tick mining are **mechanical capabilities**, not causal reasoning. Treating every tick as a decision step artificially inflates agent trajectories and distorts intelligence metrics.

ACRE-MF v0.1 enforces a strict 2-tier action hierarchy:
1. **High-Level Epistemic Actions ($Cost = 1.0$)**:
   - `MINE(block)`: High-level intention to harvest a specific visible voxel.
   - `CRAFT_ATTEMPT(item, count)`: Synthesis intention using 2x2 personal grid or 3x3 crafting station.
   - `PLACE(item, target_pos)`: Placement intention to deploy a crafting table or structural block.
   - `MOVE_TO(target_pos)`: Strategic repositioning.
   - `OBSERVE_REGION(radius)`: Active perceptual inspection.
2. **Low-Level Motor Telemetry ($Actions_{LL}$)**:
   - Evaluated as execution cost in telemetry:
   $$\text{Total Ticks} = \text{Movement Nodes} + \text{Jumps} + \text{Dig Ticks} + \text{Place Ticks} + \text{Craft Clicks}$$
   - Dig ticks depend directly on block hardness ($\text{hardness} \times 10$) and equipped tool efficiency.

---

## 4. Epistemic World Model & Belnap Truth Tracking

The agent maintains an explicit hypothesis pool over environmental transitions:
$$H_i: \text{Action}(A, X) \implies \text{StateOutcome}(Y)$$

Every hypothesis is assigned a state on the Belnap 4-valued lattice:
- **$\mathbf{T}$ (True)**: Supported by empirical interventions and consistent observations.
- **$\mathbf{F}$ (False)**: Falsified by active intervention (e.g. attempting to mine stone with bare hands yields no cobblestone).
- **$\mathbf{B}$ (Both / Conflict)**: Active observation contradicts previous stable belief (triggers model mismatch and World Shift recovery).
- **$\mathbf{N}$ (Neither / Unknown)**: Candidate rule proposed by heuristic search but untested.

---

## 5. Tripartite Success Evaluation

To avoid conflating cognitive discovery with horizon constraints, ACRE-MF enforces three distinct evaluation levels:
1. **Capability Success ($\text{Succ}_{cap}$)**:
   - Measures whether the agent discovered the hidden causal relationship (mined target block, synthesized intermediate item, or validated hypothesis).
2. **Task Success ($\text{Succ}_{task}$)**:
   - Measures whether the domain target state was achieved (e.g. harvested $\ge 3$ logs, synthesized wooden pickaxe).
3. **Episode Success ($\text{Succ}_{ep}$)**:
   - Evaluates whether task success was achieved within the strict step budget ($step \le \text{max\_steps}$) without bot death ($\text{health} > 0$).

---

## 6. Dual-Mode Bridge Implementation

The benchmark incorporates a dual-mode communication bridge:
1. **Live Node.js Mineflayer Sidecar**:
   - Subprocess running `node mineflayer_bridge/bridge.js` communicating via line-delimited NDJSON over standard I/O.
   - Integrates `mineflayer`, `mineflayer-pathfinder`, and prismarine block physics.
2. **In-Process Pure Python Simulator (`InProcessVoxelSimulator`)**:
   - Zero-flake, deterministic in-process simulation implementing identical voxel world mechanics, block hardness tables, recipe graphs, and inventory mutations.
   - Guarantees 100% test reproducibility across CI environments where external Java Minecraft servers are absent.

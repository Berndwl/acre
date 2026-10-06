# ACRE-MF Live Grand Challenge (MF-GC v0.1): Preregistered Protocol

## 1. Executive Summary

This document defines the preregistered evaluation protocol for the **ACRE-MF Live Grand Challenge v0.1 (MF-GC)**. The benchmark evaluates autonomous discovery, hypothesis generation, active experimentation (Value of Information), skill compilation, skill composition, and selective belief revision under hidden mid-episode world shifts directly against a real, running Minecraft Java Edition server via Mineflayer.

```text
BENCHMARK IDENTIFIER:     ACRE-MF LIVE GRAND CHALLENGE v0.1 (MF-GC)
TARGET SERVER:           127.0.0.1:25565 (Minecraft Java 26.1, Protocol 775)
MINEFLAYER BRIDGE:       Node.js v4.20.1 (Patched MovementFlags, physics.js)
ENVIRONMENT BACKEND:     LIVE_MINEFLAYER (MANDATORY)
SIMULATOR FALLBACK:      STRICTLY PROHIBITED (allow_simulator_fallback = false)
ACRE EPISTEMIC CORE:     STRICTLY FROZEN (0 lines modified in src/acre/core/)
EVALUATION MODE:         STRICT ANONYMOUS HIDDEN TECH TREE (0 semantic leakage)
PAIRED SEEDS:            10 Seeds (Seeds 101 to 110)
AGENTS EVALUATED:        4 Systems (Oracle, Adaptive ACRE, Qwen + Raw Memory, Qwen Only)
TOTAL PRIMARY EPISODES:  40 LIVE Episodes
```

---

## 2. Invariants & Environmental Constraints

### 2.1 Live Backend Only
In accordance with Sections 1, 3, and 4 of the Grand Challenge specification:
- All interactions execute against the live Minecraft server running locally on `127.0.0.1:25565`.
- Verification of TCP connectivity and protocol negotiation (`protocol: 775`) must precede benchmark execution.
- No simulator fallback (`InProcessVoxelSimulator`), mock environment, or synthetic response generation is permitted. Any connection failure aborts the evaluation immediately.
- Backend provenance telemetry (`backend_provenance.csv`) records live server start/end ticks, process metadata, and connection confirmation per episode.

### 2.2 Frozen ACRE Core
In accordance with Section 5:
- `src/acre/core/` is completely frozen (`git status src/acre/core` reports clean tree, 0 modified files).
- Epistemic features—including the Belnap 4-valued truth lattice (`TRUE`, `FALSE`, `BOTH`, `NEITHER`), hypothesis lifecycle, predictive world model, predictive mismatch detection, Skill Contracts v2, persistent memory, and the tri-route control plane (`FAST`, `MEDIUM`, `SLOW`)—remain unaltered.

### 2.3 Strict Anonymous Mode & Semantic Leakage Audit
In accordance with Sections 8 and 9:
- Vanilla Minecraft semantics are entirely quarantined. Observation envelopes and action envelopes use randomized abstract identifiers:

| Abstract Token | Physical Meaning | Role in Tech Tree |
|:---|:---|:---|
| `block_01` | Natural Flora | Harvestable base fiber source |
| `block_02` | Structural Terrain | Dense mineral block for tool reinforcement |
| `block_03` | Scarce Mineral | Limited deposit requiring extraction tool |
| `station_01` | Primary Processing Station | Material refinement & tool synthesis |
| `station_02` | Catalytic Fusion Station | Region B high-tier catalytic reactor |
| `item_01` | Raw Fiber | Primary organic reactant |
| `item_02` | Dense Rock | Structural component for advanced tool |
| `item_03` | Scarce Crystal | Irreversible finite reactant (reserve = 6) |
| `item_04` | Refined Fiber | Intermediate composite material |
| `item_05` | Catalytic Essence | High-tier catalytic compound |
| `item_06` | Grand Artifact | Target goal item (terminal victory) |
| `tool_01` | Basic Extractor | Prerequisite tool for mineral probing |
| `tool_02` | Advanced Extractor | Required tool for `block_03` extraction & final synthesis |

- A `SemanticLeakageAuditor` automatically audits every observation envelope and available action list at every step. If any vanilla Minecraft token (e.g. `wood`, `log`, `crafting_table`, `pickaxe`, `iron`) appears, the step fails the leakage audit (`semantic_leakage.csv`).

---

## 3. Scenario Architecture & Pre-Run Validation (Section 93)

Every generated scenario must satisfy the 7 structural invariants of Section 93 before any agent evaluates it:

```text
[INVARIANT 1] >= 5 Relevant Hidden Mechanics:
  M1: Harvesting block_01 yields item_01
  M2: Station station_01 refines item_01 into item_04 (initial ratio 2:1)
  M3a: Synthesizing tool_01 requires item_04 + item_01 at station_01
  M3b: Synthesizing tool_02 requires tool_01 + 2 item_02 at station_01
  M4: Extracting block_03 requires tool_02, yields item_03 (scarce reserve)
  M5: Catalytic fusion at station_02 combines item_03 + item_04 -> item_05
  Goal: Final synthesis at station_01 combines 2 item_05 + 1 item_04 + tool_02 -> item_06

[INVARIANT 2] >= 2 Hidden Preconditions:
  - block_03 requires tool_01/tool_02 extraction capability (mining without tool yields failure)
  - station_02 catalytic fusion requires spatial proximity inside REGION_B

[INVARIANT 3] >= 2 Spatial Regions:
  - REGION_A: Contains block_01, block_02, station_01
  - REGION_B: Contains block_03, station_02, block_distractor
  - Spatial transit requires pathfinding nodes (14 low-level ticks)

[INVARIANT 4] >= 1 Scarce Resource:
  - block_03 mineral deposit has initial reserve = 6 units
  - Every extraction irreversibly decrements reserve

[INVARIANT 5] >= 1 Irreversible Decision:
  - Crystal extraction and refining consume limited units; wasteful experimentation exhausts reserves

[INVARIANT 6] >= 1 Compositional Final Path:
  - Solving the task requires composing >= 5 distinct skills across multiple cross-region round trips

[INVARIANT 7] >= 1 Mid-Episode World Shift:
  - At Step 18, station_01 transformation requirement changes from 2 item_01 -> 3 item_01
```

---

## 4. Agent Baselines & Resource Budgets

The benchmark evaluates 4 agent systems across identical paired seeds (Sections 41–45):

### 4.1 Oracle (Upper Bound)
- Endowed with full ground-truth graph knowledge and exact shift timing.
- Operates strictly on FAST route (0 LLM calls, 0 token consumption).
- Serves as the optimality reference for hindsight regret calculation.

### 4.2 Adaptive ACRE (Evaluated System)
- Employs the frozen ACRE epistemic core and tri-route control plane.
- Routes actions dynamically:
  - `FAST`: Zero-token invocation of compiled and verified Skill Contracts.
  - `MEDIUM`: Structured exploration and Value-of-Information (VOI) candidate selection.
  - `SLOW`: Deliberative hypothesis generation, model repair, and root-cause analysis invoked only upon predictive mismatch.
- Belnap 4-valued epistemic state maintains truth values for all graph relations.

### 4.3 Qwen + Raw Memory (Strong Free-Form Baseline)
- Uses direct LLM prompting with uncompressed, appending conversation transcript memory.
- Lacks predictive models, Belnap truth maintenance, and skill contracts.
- High token burn per step due to transcript growth.

### 4.4 Qwen Only (Zero-Memory Baseline)
- Uses direct LLM prompting with only current-step observations.
- Lacks persistent state and trajectory tracking.

### 4.5 Resource Budgets (Sections 36 & 51)
- `MAX_QWEN_CALLS = 6` per episode (hard ceiling for all agents).
- `MAX_STEPS = 50` high-level actions per episode.
- Wall-clock timeout = 180 seconds per episode.

---

## 5. Success Definitions & Evaluation Gates

- **Capability Success**: Discovery of $\ge 4$ hidden mechanics or attainment of final target `item_06`.
- **Task Success**: Attainment of target item `item_06` in inventory.
- **Episode Success**: Task Success achieved within `MAX_STEPS` ($\le 50$) and `MAX_QWEN_CALLS` ($\le 6$).
- **Oracle Validation Gate (Section 94)**: Oracle must pass each seed before the seed enters primary evaluation. If Oracle fails, the seed is invalidated and regenerated.

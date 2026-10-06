# ACRE-MF Strong Live Baseline Benchmark
## Phase B: Architectural & Parameter Freeze (MF-SLB-B)

**Timestamp:** 2026-10-02T16:53:00Z  
**Freeze Status:** SEALED & LOCKED

---

### 1. Frozen Epistemic Core
The entire generic reasoning engine in `src/acre/core/` remains frozen:
- `src/acre/core/belnap.py`: 4-valued lattice operations unchanged.
- `src/acre/core/hypothesis.py`: Lifecycle, verification, falsification, contradiction resolution.
- `src/acre/core/prediction.py`: Confidence metrics, mismatch detection, error propagation.
- `src/acre/core/router.py`: FAST / MEDIUM / SLOW routing gates.
- `src/acre/core/contracts.py`: Skill Contracts v2 invariant checking.
- `src/acre/core/voi.py`: Value of Information calculation.

### 2. Frozen Scenario Catalog
Scenario generator `src/acre/benchmarks/domains/mineflayer/slb_scenarios.py` is frozen:
- Scenario definitions, region boundaries, resource pools, station recipes, and scoreboard threshold progressions are identical to the certified Phase A definitions.
- Random seed initialization uses `level * 1000 + seed` deterministically.

### 3. Frozen Baseline Planner
The baseline architecture in `src/acre/benchmarks/agents/qwen_plan_executor.py`:
- `QwenPlanExecutor`: 5 causal replanning triggers (Action Failure, Contradiction, Novel State, Plan Invalidation, Plan Completion), FIFO trajectory window ($k=10$). No ACRE-exclusive structures (no Belnap, no VOI, no Skill Contracts).

### 4. Frozen Evaluation Parameters
- Primary evaluation seeds: `[201, 202, 203, 204, 205]`.
- Call budget ladder: `[4, 8, 12, 16, 24, 100 (UNLIMITED)]`.
- Token budget ceilings: `[6000, 12000, 18000, 24000, 36000, 150000]`.
- Primary execution backend: `LIVE_MINEFLAYER` against local Minecraft Java Edition 26.1 server at `127.0.0.1:25565`.

# ACRE Action Representation & Loop Escape Hardening
## Before vs. After Hardening: Side-by-Side Trace Comparison

**Benchmark:** ACRE-MF Strong Live Baseline (Level 4, Complex + Unknown-Unknown)  
**Environment:** `LIVE_MINEFLAYER` against local Minecraft Java Edition 26.1 server (`127.0.0.1:25565`)  

---

### 1. Side-by-Side Execution Traces

| Step | Phase B Baseline (`slb_L4_s201`, B24) | Hardened ACRE (`slb_L4_s301`, B24) | Divergence & Forensic Note |
| :---: | :--- | :--- | :--- |
| **01** | `MEDIUM \| MINE(block_01) -> PASS` | `MEDIUM \| MINE(block_01:mine_01) -> PASS` | Both gather initial raw resource. |
| **02** | `MEDIUM \| MINE(block_02) -> PASS` | `MEDIUM \| MINE(block_02:mine_02) -> PASS` | Both gather secondary resource. |
| **03** | `MEDIUM \| USE_STATION(station_01) -> FAIL` | `MEDIUM \| USE_STATION(station_01:transform_01) -> FAIL` | **Divergence Point 1:** Hardened ACRE targets specific recipe `transform_01`. |
| **04** | `SLOW \| USE_STATION(station_02) -> FAIL` | `SLOW \| USE_STATION(station_01:craft_tool_01) -> FAIL` | **Divergence Point 2:** Hardened ACRE tests sibling operation `craft_tool_01` on same station rather than abandoning station. |
| **05** | `SLOW \| USE_STATION(station_03) -> PASS` | `SLOW \| USE_STATION(station_01:assemble_01) -> FAIL` | Hardened ACRE systematically probes `assemble_01`. |
| **06** | **`FAST \| USE_STATION(station_01) -> FAIL`** | `SLOW \| USE_STATION(station_02:fuse_01) -> FAIL` | Phase B agent enters FAST loop trap. Hardened ACRE explores `fuse_01`. |
| **07** | **`FAST \| USE_STATION(station_01) -> FAIL`** | `SLOW \| USE_STATION(station_02:synth_01) -> FAIL` | Phase B agent stuck repeating failed action. Hardened ACRE explores `synth_01`. |
| **08** | **`FAST \| USE_STATION(station_01) -> FAIL`** | `SLOW \| USE_STATION(station_03:smelt_01) -> PASS` | Hardened ACRE validates `smelt_01` and acquires `clay_ball`! |
| **09** | **`FAST \| USE_STATION(station_01) -> FAIL`** | `MEDIUM \| MOVE_TO(REGION_A) -> PASS` | Hardened ACRE dynamically relocates to gather ingredients. |
| **10** | **`FAST \| USE_STATION(station_01) -> FAIL`** | `MEDIUM \| USE_STATION(station_03:smelt_01) -> FAIL` | Smelt requires additional fuel; escalated immediately. |
| **11** | **`FAST \| USE_STATION(station_01) -> FAIL`** | `SLOW \| MINE(block_01:mine_01) -> PASS` | Hardened ACRE gathers additional required inputs. |
| **12** | **`FAST \| USE_STATION(station_01) -> FAIL`** | `FAST \| MINE(block_01:mine_01) -> PASS` | Compiled mining skill executed on FAST route. |
| **13** | **`FAST \| USE_STATION(station_01) -> FAIL`** | `FAST \| MINE(block_01:mine_01) -> PASS` | Resource accumulation succeeds. |
| **14** | **`FAST \| USE_STATION(station_01) -> FAIL`** | `FAST \| MINE(block_01:mine_01) -> PASS` | Resource accumulation succeeds. |
| **15** | **`FAST \| USE_STATION(station_01) -> FAIL`** | `FAST \| MINE(block_01:mine_01) -> FAIL` | Block exhausted / item instability shift triggered. |
| **16** | **`FAST \| USE_STATION(station_01) -> FAIL`** | `MEDIUM \| MINE(block_02:mine_02) -> PASS` | **Immediate Loop Escape:** Following Step 15 FAST failure, next step escalates to MEDIUM and switches block! |
| ... | *(Repeated identical failure through Step 30)* | *(Diverse exploration across all blocks and stations)* | Phase B spent 25 steps doing nothing. Hardened ACRE remained autonomous. |

---

### 2. Autopsy of Divergence Points

#### Divergence Point 1 (Step 03–05): Operation vs. Target Granularity
- **Phase B Baseline:** Candidate generation created one action `USE_STATION(station_01)`. When it tested `station_01` and failed, it had no way to ask whether a different recipe was viable on `station_01`. It abandoned `station_01`, probed `station_02`, and then `station_03`.
- **Hardened ACRE:** Decomposed `station_01` into three distinct candidate operations: `transform_01`, `craft_tool_01`, and `assemble_01`. Each operation was scored independently in VOI and recorded as an independent Belnap hypothesis.

#### Divergence Point 2 (Step 06): The FAST Loop Escape
- **Phase B Baseline:** At Step 05, `station_03` succeeded, bringing `len(known_mechanics) >= 3`. The unhardened router had a hardcoded rule: `if len(known_mechanics) >= 3: return "FAST"`. At Step 06, it picked `USE_STATION(station_01)` which failed. The prediction model predicted `expected_success: False`. Because the outcome was `False`, the agent recorded `prediction_matched = True`! It remained on the FAST route and repeated the exact same failed action for 25 consecutive steps until max steps expired.
- **Hardened ACRE:**
  1. **Strict FAST Eligibility:** A FAST route is only permitted if a compiled skill contract with $\ge 0.8$ confidence exists for that *exact candidate operation* and its preconditions are met in the current inventory.
  2. **Immediate Escalation:** When a FAST action fails (as at Step 15), `self.last_action_route == "FAST"` triggers immediate escalation to `MEDIUM` (or `SLOW`), forbidding immediate FAST re-execution.
  3. **State Fingerprint Suppression:** If an action fails in state $S = (\text{region}, \text{inventory})$, that candidate's VOI in state $S$ is set to $0.0$. The agent is mathematically prevented from repeating the failure without acquiring new evidence.

---

### 3. Quantitative Comparison on Benchmark Metrics

| Metric | Phase B Baseline (`slb_L4_s201`) | Hardened ACRE (`slb_L4_s301`) | Status |
| :--- | :---: | :---: | :---: |
| **Max Consecutive Failed FAST Actions** | **25** | **1** | **96% Reduction (Target $\le 2$ Achieved)** |
| **Station Operations Proposed** | 1 (monolithic target) | 6 (all available) | **100% Proposal Recall** |
| **Station Operations Tested** | 1 | 6 | **All 6 independently tested** |
| **Failure Classification** | Conflated | `EXPECTED_EFFECT_MISMATCH`, `MISSING_PRECONDITION` | **Clean Epistemic Categorization** |
| **LLM Calls Used** | 4 (idled out with 20 unused) | 15 (actively utilized inference budget) | **Budget Utilization Restored** |

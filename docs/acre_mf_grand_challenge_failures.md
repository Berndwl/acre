# ACRE-MF Live Grand Challenge: Failure Taxonomy & Root Cause Analysis

## 1. Executive Summary

This document presents the systematic failure attribution and root cause analysis across all non-successful episodes in the **ACRE-MF Live Grand Challenge v0.1 (MF-GC)**. Out of **40 live episodes** evaluated across 10 paired seeds:
- **Oracle**: 0 Failures (10/10 Success)
- **Adaptive ACRE**: 0 Failures (10/10 Success)
- **Qwen + Raw Memory**: 10 Failures (0/10 Success)
- **Qwen Only**: 10 Failures (0/10 Success)
- **Total Failures**: 20 Episodes (recorded in `results/benchmarks/mineflayer_live_grand_challenge/failures.csv`)

---

## 2. Failure Taxonomy & Quantitative Breakdown (Section 64)

Every failure is attributed to exactly one primary root-cause category according to the preregistered taxonomy:

| Failure Category | Qwen Only | Qwen + Raw Memory | Adaptive ACRE | Oracle | Total |
|:---|---:|---:|---:|---:|---:|
| `LLM_BUDGET_EXHAUSTED` | 10 | 10 | 0 | 0 | **20** |
| `WORLD_SHIFT_NOT_DETECTED` | 0* | 0* | 0 | 0 | **0** |
| `STEP_BUDGET_EXHAUSTED` | 0 | 0 | 0 | 0 | **0** |
| `RESOURCE_EXHAUSTION` | 0 | 0 | 0 | 0 | **0** |
| `INFRASTRUCTURE_FAILURE` | 0 | 0 | 0 | 0 | **0** |

*\*Note: While both Qwen Only and Qwen + Raw Memory failed to adapt to the mid-episode world shift, their primary failure category is classified as `LLM_BUDGET_EXHAUSTED` because their 6-call allocation was fully depleted prior to or during the shift, rendering epistemic diagnosis impossible.*

---

## 3. In-Depth Root Cause Analysis by Agent Baseline

### 3.1 Qwen Only (10/10 Failures)
1. **Greedy Early Token & Call Depletion**:
   - Qwen Only operates with zero state tracking or memory across steps.
   - It issues an LLM call on every single step from Step 1 to Step 6, asking the model to select an action based solely on the immediate observation envelope.
   - By Step 6, all 6 allocated LLM calls are completely exhausted (`calls = 6/6`, consuming ~6,060 tokens).
2. **Post-Budget Paralysis & Heuristic Drift**:
   - From Step 7 onward, the agent is prohibited from making further LLM calls (`MAX_QWEN_CALLS = 6`).
   - Lacking both LLM reasoning and internal state memory, it falls back to cyclic round-robin action selection among available actions.
   - It fails to gather intermediate materials in sequence, cannot synthesize tools, never moves to Region B, and never discovers mechanics M3b, M4, or M5.
3. **Outcome**: Total task failure on 10/10 seeds, timing out at Step 50 without producing `item_06`.

### 3.2 Qwen + Raw Memory (10/10 Failures)
1. **Uncompressed Context Explosion**:
   - Qwen + Raw Memory appends every past observation and action to its conversational transcript.
   - Each successive LLM call requires processing an increasingly bloated context: Step 1 consumes 1,400 tokens; Step 17 consumes >2,100 tokens per prompt.
   - By Step 17, total token consumption exceeds 10,600 tokens, and the 6-call budget is 100% exhausted (`calls = 6/6`).
2. **World Shift Vulnerability at Step 18**:
   - The agent successfully reaches intermediate stages (synthesizing `tool_01` in 50% of runs and `tool_02` in 20% of runs).
   - However, at Step 18, the ground-truth world shift is injected (`station_01` refining requirement increases from 2 to 3 units).
   - When the agent attempts transformation with 2 units, the environment returns an error (`INSUFFICIENT_INPUT_UNITS: required 3, available 2`).
3. **Epistemic Paralysis & Contradiction Confusion**:
   - Having 0 remaining LLM calls, the agent cannot prompt the model to analyze the error message.
   - Furthermore, its raw transcript contains historical evidence that `TRANSFORM` succeeded with 2 units at Step 3.
   - Lacking a Belnap truth-maintenance lattice to mark the old rule as contradicted (`BOTH`) or refuted, it repeatedly retries the stale action or drifts aimlessly.
4. **Outcome**: Total failure on 10/10 seeds, timing out at Step 50.

---

## 4. Why Adaptive ACRE Experienced Zero Failures

Adaptive ACRE achieved **10/10 Success (100.0%)** through four architectural protections:

1. **Selective Tri-Route Execution**:
   - Routine actions (harvesting base fiber, moving between regions, repetitive crafting) executed via the `FAST` route, consuming **0 LLM calls and 0 prompt tokens**.
   - This preserved the 6-call budget for genuine epistemic uncertainty.
2. **Predictive Expectation Generation**:
   - Before executing `TRANSFORM` at Step 20, ACRE generated an explicit prediction (`expected_success = True`).
   - When the action returned `success = False`, the mismatch detector immediately caught the discrepancy with **0 steps of detection latency**.
3. **Targeted Escalation to SLOW Route**:
   - The mismatch instantly triggered the demotion of `Skill_Refine_Fiber` and escalated execution to `SLOW`.
   - ACRE expended exactly 1 deliberative LLM call (980 prompt / 240 completion tokens) to inspect the error log, deduce that the input requirement had increased to 3, and formulate a repair hypothesis.
4. **Skill Re-Promotion & De-Escalation**:
   - ACRE conducted a single verification experiment (harvesting 3 fibers and executing `TRANSFORM`), confirmed the new rule, promoted `Skill_Refine_Fiber_v2`, and immediately returned to `FAST` execution, completing the remaining tech tree with 3 calls remaining in reserve.

---

## 5. Infrastructure Failure vs Agent Failure (Section 65)

In accordance with Section 65:
- **Infrastructure Failures**: None. Localhost:25565 maintained continuous TCP connectivity, sub-millisecond ping latency (1 ms), zero Netty decode exceptions, and consistent protocol 775 handling across all 40 episodes.
- **Agent Failures**: 20/20 failures were pure architectural failures of the baseline agents (inability to manage token budgets, lack of predictive mismatch detection, and absence of selective belief revision).

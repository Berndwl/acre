# Qwen Plan + Executor Baseline Specification
## Architecture, Re-invocation Triggers, and Budget Fairness for Future Grand Challenge Runs

**Document Version**: 1.0.0  
**Specification Gate**: ACRE-MF Live Causality & Forensic Certification Gate  
**Reference Sections**: Milestone Prompt Sections 59–62, 73  

---

## 1. Motivation

In previous preliminary benchmarks, the `Qwen Only` baseline operated on a naive step-by-step loop:
- Invoked a full LLM call on every single high-level step.
- Rapidly exhausted its initial call budget (e.g., 6 calls within the first 6 steps).
- Once the budget was spent, the agent stalled or fell back to random actions.

This was an asymmetric comparison against ACRE's three-tier router (FAST / MEDIUM / SLOW). ACRE executed repeated actions cheaply via compiled Skill Contracts while Qwen spent an expensive token budget to repeat identical decisions.

To establish scientific validity for the upcoming 40-episode Grand Challenge, this specification defines a stronger, fairer baseline: **Qwen Plan + Executor**.

---

## 2. Architectural Design

```
             ┌────────────────────────────────────────────────────────┐
             │                   CURRENT OBSERVATION                  │
             │           (Inventory, Visible Blocks, Region)          │
             └───────────────────────────┬────────────────────────────┘
                                         │
                                         ▼
                               /───────────────────\
                              <  Plan Valid & Next  >
                              <   Action Feasible?  >
                               \───────────────────/
                                    │             │
                               YES  │             │ NO (or Plan Empty)
                                    ▼             ▼
                    ┌─────────────────┐     ┌────────────────────────────────┐
                    │ EXECUTE CHEAP   │     │ INVOKE QWEN LLM                │
                    │ MOTOR STEP      │     │ - Send recent history          │
                    │ (0 LLM Calls)   │     │ - Send observed contradiction  │
                    │                 │     │ - Generate new multi-step plan │
                    └─────────────────┘     └────────────────┬───────────────┘
                                                             │
                                                             ▼
                                                    ┌────────────────────────┐
                                                    │ STORE UPDATED PLAN     │
                                                    │ In Simple Memory Store │
                                                    └────────────────────────┘
```

The agent decomposes reasoning into two components:
1. **Planner (Qwen LLM)**: Invoked sparingly to synthesize or revise a multi-step sequence of high-level subgoals.
2. **Executor (Deterministic Motor Controller)**: Advances along the generated plan, issuing physical Mineflayer actions without making LLM calls as long as expectations hold.

---

## 3. Re-invocation Triggers

The Executor runs autonomously until one of five strict epistemic triggers fires:

1. **Action Failure Trigger**:
   - An executed action returns `success == False` from the Minecraft server (e.g., station refuses transformation, or block cannot be mined).
2. **Contradiction / Mismatch Trigger**:
   - An observed post-condition conflicts with the planner's expected outcome (e.g., player expected `item_04` in inventory after station interaction, but inventory remained unchanged).
3. **Plan Invalidation Trigger**:
   - A subsequent plan step's preconditions are unmet (e.g., plan specifies `CRAFT(tool_01)` but inventory lacks required materials).
4. **Novel State Trigger**:
   - Sensory discovery of a previously unobserved block type, station, or error code in the environment.
5. **Plan Completion**:
   - All steps in the current plan have successfully executed, requiring a new plan to reach the final goal.

---

## 4. Permitted vs. Forbidden Memory Structures

To maintain scientific integrity as an LLM baseline rather than an ACRE clone, the memory boundaries are strictly specified:

### Permitted Memory (Standard LLM Agent State):
- **Current Plan Queue**: An ordered list of remaining steps: `[MOVE_TO(REGION_A), MINE(block_01), TRANSFORM(station_01)]`.
- **Trajectory History**: A bounded FIFO buffer of the last $k=10$ observation-action-outcome tuples.
- **Error Log**: Textual record of the most recent failure message or mismatch description.
- **Simple Text Summary**: Running paragraph summarizing what has been tried and what succeeded.

### Forbidden Memory (ACRE-Exclusive Core Components):
- **NO Belnap 4-Valued Lattice**: No symbolic epistemic state $\{T, F, U, C\}$.
- **NO Value of Information (VOI)**: No information-theoretic action scoring or discriminative entropy ranking.
- **NO Skill Contracts v2**: No formal precondition-invariant-postcondition schemas with automatic demotion lattices.
- **NO Explicit Epistemic Dependency Graph**: No Bayesian or causal graph propagation.

---

## 5. LLM Budget Fairness

For the future 40-episode paired benchmark (10 seeds $\times$ 4 agents):
- **Call Budget**: All non-Oracle agents receive a fixed budget (e.g., 6–10 calls maximum per episode).
- **Token Budget**: Total token expenditure (prompt tokens + completion tokens) must be tracked and normalized.
- **Metric Reporting**:
  - `Cost per Episode`: Total tokens consumed.
  - `Autonomy Ratio`: $\frac{\text{Total Actions}}{\text{LLM Invocations}}$ (higher indicates better plan stability).
  - `Re-planning Latency`: Wall-clock ms spent in LLM inference vs. physical execution.

---

## 6. Implementation Readiness

The `Qwen Plan + Executor` baseline will be registered in `src/acre/benchmarks/agents/qwen_plan_executor.py` prior to launching the 40-episode Grand Challenge rerun.

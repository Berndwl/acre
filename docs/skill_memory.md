# ACRE Procedural Skill Memory

## 1. Procedural Compilation vs. Repeated LLM Planning

A major bottleneck of modern LLM agents is **repetitive deliberative planning**. When an agent learns to craft a stone pickaxe, it should not invoke a 7B or 70B parameter model to re-derive the craft steps on every future attempt. Doing so introduces:
1. **Unbounded Inference Latency**: 1,000–3,000 ms per step vs 0.02 ms for procedural dispatch.
2. **Stochastic Regression**: Token sampling variance means an agent may randomly hallucinate a wrong step even after succeeding 10 times previously.
3. **Severe Financial & Compute Waste**: Consuming thousands of prompt tokens for fixed mechanical actions.

ACRE implements **Procedural Skill Compilation**: turning empirical sequences of successful actions into deterministic, executable skills.

---

## 2. The 4-Stage Skill Lifecycle

To ensure unstable or accidental successes are not prematurely locked into policy, skills undergo rigorous lifecycle progression:

```mermaid
stateDiagram-v2
    [*] --> CANDIDATE: First Successful Execution (1 win)
    CANDIDATE --> REPEATED_SUCCESS: 2 Successes
    REPEATED_SUCCESS --> VALIDATED: 3+ Successes & Success Rate >= 80%
    VALIDATED --> REUSABLE: 5+ Successes & Success Rate >= 85%
    REUSABLE --> INVALIDATED: 2 Consecutive Failures or Environment Shift
    VALIDATED --> INVALIDATED: 2 Consecutive Failures
    INVALIDATED --> [*]: Replaced by Repaired Skill
```

### 2.1 Lifecycle State Definitions
- **`CANDIDATE`**: Registered upon an agent's first successful trajectory reaching a goal state. Untrusted for autonomous execution.
- **`REPEATED_SUCCESS`**: Demonstrated repeatability in a second episode under different initial conditions or random seeds.
- **`VALIDATED`**: Statistically significant reliability ($\ge 3$ trials, $\ge 80\%$ success rate). Eligible for local macro-planning.
- **`REUSABLE`**: Fully compiled procedural reflex ($\ge 5$ trials, $\ge 85\%$ empirical success rate). Completely silences the LLM and executes autonomously.
- **`INVALIDATED`**: Triggered when execution fails twice consecutively or when an underlying mechanic is contradicted. Invalidation is instantaneous.

---

## 3. Skill Preconditions and Compatibility Matching

Before a skill is dispatched, `SkillStore.find_compatible_skill(goal, state)` verifies all required preconditions:

```python
for sk in valid_skills:
    preconds_met = True
    for p in sk.preconditions:
        if p.startswith("have_"):
            item = p.replace("have_", "")
            if state["inventory"].get(item, 0) < 1:
                preconds_met = False
                break
        elif p.startswith("at_"):
            req_loc = p.replace("at_", "")
            if state.get("location") != req_loc:
                preconds_met = False
                break
    if preconds_met:
        return sk
```

### Precondition Syntax
- `at_<location_id>`: Requires the agent's spatial coordinate or room to match `<location_id>` (e.g. `at_loc_0`).
- `have_<item_id>`: Requires the presence of `<item_id>` in the agent inventory (e.g. `have_item_2`).
- `visible_<entity_id>`: Requires `<entity_id>` to be present in sensor perception.

---

## 4. Execution Engine & Zero-LLM Dispatch

When `QwenAcreSkillsAgent` steps through an episode:
1. **Active Skill Check**: If `self.active_skill` is currently engaged, the next action is pulled directly from `self.active_skill.steps[step_idx]`.
2. **Zero Neural Overhead**: No prompts are built, no token generation occurs, and no HTTP requests are dispatched.
3. **Execution Latency**:
   - LLM Generation: $\approx 1,200\text{ ms} - 3,000\text{ ms}$
   - Skill Store Dispatch: $\approx 0.016\text{ ms} - 0.025\text{ ms}$ ($\approx 50,000\times$ speedup)

---

## 5. Invalidation and Self-Healing on World Shifts

In dynamic environments, mechanics change (e.g., resources deplete, crafting recipes update, API endpoints migrate). If a reusable skill fails:
1. `record_execution_outcome(skill_id, success=False, reason=...)` increments `consecutive_failures`.
2. If `consecutive_failures >= 2`, status transitions to `INVALIDATED`.
3. The `NoveltyDetector` detects the failure and prompts Qwen for a targeted repair hypothesis.
4. Once the repaired sequence succeeds, a new versioned skill (e.g., `skill_craft_tool_v2`) is compiled.

```text
[Episode 1–30]   skill_craft_tool_v1 (1 wood + 1 stone) -> REUSABLE (30 wins)
[Episode 31]      Action fails! -> skill_craft_tool_v1 INVALIDATED
[Episode 31]      Qwen proposes: try 2 wood + 1 stone
[Episode 31]      Execution succeeds -> skill_craft_tool_v2 registered as CANDIDATE
[Episode 32–50]   skill_craft_tool_v2 promoted -> REUSABLE (19 wins, 0 LLM calls)
```

---

## 6. Composition of Macro-Skills

`SkillStore.compose_skills(composite_id, goal, sub_skill_ids)` enables hierarchical abstraction by chaining existing validated skills:
- $\text{Skill}_A$: Gather wood ($1\text{ step}$)
- $\text{Skill}_B$: Move to workshop and craft ($2\text{ steps}$)
- $\text{Composite Skill}$: Chained execution with merged preconditions and sum of costs.

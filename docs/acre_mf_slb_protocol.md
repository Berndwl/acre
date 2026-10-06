# ACRE-MF Strong Live Baseline Benchmark (MF-SLB) v0.1 Preregistration Protocol

This document serves as the formal preregistration protocol for the ACRE-MF Strong Live Baseline Benchmark (MF-SLB) v0.1. All experimental parameters described herein are frozen prior to primary data collection.

## 1. Agents (4 total)
- **Oracle**: Knows complete hidden mechanic graph. Executes optimal shortest path. 0 LLM calls. Establishes solvability ceiling.
- **Adaptive ACRE**: Frozen ACRE core. Tri-route FAST/MEDIUM/SLOW. Belnap epistemic state. VOI. Skill Contracts v2. Memory consolidation. LLM calls only on SLOW route.
- **Qwen Plan + Executor (PE)**: Real stateful planner. Multi-step plan generation via Qwen. Cheap deterministic execution. Re-invokes Qwen only on: action failure, contradiction/mismatch, plan invalidation, novel state, plan completion. Bounded memory (current plan, last 10 obs-act-outcome tuples, error log, text summary). NO ACRE features (no Belnap, no VOI, no Skill Contracts, no epistemic graph).
- **Qwen + Raw Memory**: Calls Qwen every step. Uncompressed full trajectory. Naive token accumulation. Control baseline.

## 2. Difficulty Levels (L1-L5)
- **L1 (Basic Discovery)**: 3 mechanics, 1 region, 0 world shifts, 0 distractors. Steps: 15.
- **L2 (Multi-Step)**: 5 mechanics, 2 regions, 0 world shifts, 1 distractor. Steps: 20.
- **L3 (Full Chain)**: 7 mechanics, 2 regions, 1 world shift, 2 distractors. Steps: 25.
- **L4 (Complex)**: 9 mechanics, 2 regions, 1 world shift + 1 unknown-unknown, 3 distractors. Steps: 30.
- **L5 (Full Stress)**: 10-12 mechanics, 2+ regions, 2 world shifts, 4+ distractors. Steps: 35.

## 3. Seeds
5 paired seeds per level: `[101, 102, 103, 104, 105]`
All agents run same seed with identical arena reset.

## 4. Budget Configurations
- **LLM Call Budgets**: `[2, 4, 6, 10, unlimited]`
- **Token Budgets**: `[4000, 8000, 16000, 32000, unlimited]`
- **Primary run**: budget=10 calls, 16000 tokens

## 5. Phases
- **Phase A**: Architecture Comparison (100 episodes: 5 levels × 5 seeds × 4 agents, budget=10)
- **Phase B**: Budget Curves (L3 level, all seeds, all budget configs, ACRE + Qwen PE only)
- **Phase C**: Replication (repeat Phase A seeds with fixed random order)

## 6. Metrics
- Goal completion (binary)
- Steps to goal
- LLM calls used
- Tokens consumed
- World-shift detection step
- World-shift recovery steps
- Prediction accuracy (ACRE)
- Plan stability / autonomy ratio (Qwen PE)
- Persistence benefit (warm vs cold)
- Skill reuse count

## 7. Statistical Tests
- McNemar's test for paired completion rates
- Wilcoxon signed-rank for step counts and token costs
- α = 0.05, Bonferroni correction for multiple comparisons

## 8. Model
- Qwen 2.5 72B (via local provider)
- Temperature: 0.0 (deterministic)
- Same model for all agents

## 9. Scenario Variation Across Seeds
For each seed within a level, vary:
- Resource block positions (within arena)
- Alias mapping (which physical items map to which anonymous names)
- Station positions
- Precondition values
- Distractor block types and positions
- World-shift target (which mechanic changes)
- Spatial layout (region boundary)

## 10. Research Questions (SLB1-SLB20)
- **SLB1**: Does ACRE achieve higher completion rates than Qwen PE at L3-L5?
- **SLB2**: Does ACRE use fewer LLM calls per successful episode?
- **SLB3**: Does ACRE detect world shifts faster?
- **SLB4**: Does ACRE recover from world shifts in fewer steps?
- **SLB5**: Does Qwen PE's plan stability degrade at higher difficulty?
- **SLB6**: Does ACRE's Belnap state reduce redundant exploration?
- **SLB7**: Does Skill Contracts v2 enable zero-LLM execution on repeated patterns?
- **SLB8**: Does VOI select more informative actions than Qwen PE's heuristic?
- **SLB9**: Does ACRE's memory consolidation reduce token cost vs Qwen Raw Memory?
- **SLB10**: At what budget does Qwen PE match ACRE's completion rate?
- **SLB11**: Is there a difficulty threshold below which ACRE provides no advantage?
- **SLB12**: Does ACRE's advantage grow with difficulty level?
- **SLB13**: Does ACRE preserve knowledge across episodes (persistence benefit)?
- **SLB14**: Does Qwen PE's autonomy ratio decrease under world shifts?
- **SLB15**: Does ACRE's prediction model improve over episode duration?
- **SLB16**: How many unknown-unknowns does each agent detect at L4-L5?
- **SLB17**: What is the token cost ratio (ACRE / Qwen PE) per successful episode?
- **SLB18**: Does ACRE compose skills for novel subgoals?
- **SLB19**: How does each agent behave when a world shift invalidates its current plan?
- **SLB20**: Is ACRE's advantage architecturally necessary or emergent from prompting?

## 11. Outcome Verdicts
- **Outcome A**: ACRE provides clear, significant value across metrics
- **Outcome B**: ACRE provides value only at high difficulty (L4-L5)
- **Outcome C**: ACRE and Qwen PE are statistically equivalent
- **Outcome D**: Qwen PE outperforms ACRE on some metrics
- **Outcome E**: ACRE advantage is real but driven by token efficiency only, not cognitive capability
- **Outcome F**: Inconclusive (e.g., Oracle fails too often, insufficient samples)

## 12. Oracle Solvability Gate
Every scenario at every seed must first be solved by Oracle. If Oracle cannot solve it, that scenario is marked INVALID and excluded from analysis.

## 13. World Shift Rules
- Each world shift must violate a prediction that the agent previously relied on
- Same shift applied to all paired agents on same seed
- Shift timing is deterministic per scenario definition

## 14. Persistence Experiment
- 4-episode longitudinal sub-benchmark: 1 cold + 3 warm episodes
- Same scenario structure, different spatial layout per warm episode
- Measure: cold episode cost vs warm episode cost, skill reuse count

---

### FREEZE HASH
All parameters above are **frozen** before primary data collection.

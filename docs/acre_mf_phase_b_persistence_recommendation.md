# ACRE-MF Strong Live Baseline Benchmark
## Phase B $\rightarrow$ Phase C: Persistence Benchmark Recommendation

**Date:** 2026-10-02  
**Benchmark ID:** `MF-SLB-C Proposal`  
**Data Provenance:** Derived directly from empirical Phase B saturation findings (325 live episodes).

---

## 1. Executive Recommendation

We formally recommend proceeding immediately to:

# ACRE-MF STRONG LIVE BASELINE BENCHMARK — PHASE C
## Cold vs. Warm Persistence & Cross-Episode Skill Transfer

### Core Recommendation Parameters:
- **Recommended LLM Call Budget:** **12 calls** (with a strict upper ceiling of **16 calls**).
- **Recommended Token Ceiling:** **18,000 tokens** (upper ceiling **24,000 tokens**).
- **Longitudinal Sequence Length:** **4 episodes per seed** (Episode 1: Cold Start; Episodes 2–4: Warm Start with randomized spatial positions).
- **Target Difficulty Focus:** **Level 2 (Multi-Step)** and **Level 3 (Full Chain + World Shift)**.

---

## 2. Scientific Justification for the 12–16 Call Budget

Phase B established the following empirical parameters:
1. **Budget 4 is too restrictive:** It permits only 4 actions before fallback, which leaves zero capacity for post-shift recovery.
2. **Budget 24+ is completely redundant:** Both agents hit cognitive saturation at $\le 17$ calls on L2/L3. Allocating 24 or 100 calls resulted in pure thrashing with 0% marginal utility.
3. **Budget 12–16 is the "Sweet Spot":**
   - On Level 2, an optimal solution requires 7 steps. A cold agent needs ~4–6 calls to probe hypotheses, plus 2–3 calls to handle recipe transitions.
   - On Level 3, an optimal solution requires 13 steps. A cold agent needs ~6 calls initially, plus 4 calls to recover from the mid-episode world shift.
   - Total generative requirement: 10–14 calls.
   - By constraining the budget to 12 calls (ceiling 16), a **Cold agent** will exhaust its budget or thrash, whereas a **Warm agent** (with persisted Skill Contracts) will execute the known sub-chains on the FAST route with **0–2 LLM calls**, reserving its entire generative budget for the novel goal or world-shift recovery!

---

## 3. Predicted Phase C Hypotheses (Preregistration Candidates)

### Hypothesis C1: The Warm Persistence Advantage
> Under a 12-call budget on Level 2, **Warm Adaptive ACRE** will achieve $\ge 80\%$ success, whereas **Cold Adaptive ACRE** and **Cold Qwen PE** will achieve $0\%$.

*Rationale:* In Episode 1, ACRE compiles Skill Contracts for resource gathering and transformation. In Episode 2 (with scrambled block positions), ACRE recognizes the preconditions and executes via FAST route, requiring only 1–2 SLOW route calls for spatial navigation.

### Hypothesis C2: Structural Skill Contracts vs. Text Memory in Warm Transfer
> Under a 12-call budget on Level 3, **Warm Adaptive ACRE** will significantly outperform **Warm Qwen Plan + Executor** ($p < 0.01$, McNemar's test).

*Rationale:* Qwen PE relies on bounded text summaries and FIFO trajectory windows. When spatial coordinates change in Episode 2, text summaries ("I previously mined block_01 at 101,81,100") cause spatial confusion. In contrast, ACRE's Skill Contracts v2 are parameterized abstract preconditions (`has(item_01, 2) -> produce(item_03)`), making them invariant to spatial permutation.

### Hypothesis C3: World-Shift Resilience under Budget Scarcity
> In Episode 3 under a world shift, **Warm Adaptive ACRE** will adapt within $\le 3$ calls, whereas **Warm Qwen PE** will exhaust its remaining budget on invalid plans.

---

## 4. Phase C Protocol Outline

```text
Sequence per Seed (Seeds 201..205):
  Episode 1 [COLD]: Arena Seed S (Layout A) - Fresh Agent
  Episode 2 [WARM]: Arena Seed S (Layout B) - Preserved State
  Episode 3 [WARM]: Arena Seed S (Layout C) - Preserved State + World Shift
  Episode 4 [WARM]: Arena Seed S (Layout D) - Preserved State + Novel Distractor
```

- **Persistence Storage:**
  - ACRE: Persisted `EpistemicGraph`, `SkillContractsV2`, and `BelnapLattice`.
  - Qwen PE: Persisted `text_summary`, `error_log`, and long-term memory buffer.
- **Evaluation Metric:**
  - `PERSISTENCE_BENEFIT = Steps(Cold) / Steps(Warm)`
  - `AUTONOMY_RATIO = Total Steps / Total LLM Calls`
  - `TOKEN_COMPRESSION_RATIO = Tokens(Cold) / Tokens(Warm)`

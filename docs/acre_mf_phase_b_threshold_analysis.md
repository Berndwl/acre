# ACRE-MF Strong Live Baseline Benchmark
## Phase B: Cold-Start Threshold & Saturation Analysis (MF-SLB-B)

**Date:** 2026-10-02  
**Benchmark ID:** `MF-SLB-B v0.1`  
**Data Basis:** 300 primary episodes across 6 budget ladders `[4, 8, 12, 16, 24, 100]` and 5 difficulty levels `[L1–L5]`.

---

## 1. Minimal Success Thresholds

The empirical threshold search sought to find the minimum generative resource allocation required to solve each level from a cold start.

| Level | ACRE Min Call Budget | Qwen PE Min Call Budget | ACRE Min Tokens | Qwen PE Min Tokens | Difference |
| :---: | :---: | :---: | :---: | :---: | :---: |
| **L1** | **4** | **4** | 3,170 | **318** | Qwen 10× cheaper |
| **L2** | **None ($\\infty$)** | **None ($\\infty$)** | **None** | **None** | Neither solved |
| **L3** | **None ($\\infty$)** | **None ($\\infty$)** | **None** | **None** | Neither solved |
| **L4** | **None ($\\infty$)** | **None ($\\infty$)** | **None** | **None** | Neither solved |
| **L5** | **None ($\\infty$)** | **None ($\\infty$)** | **None** | **None** | Neither solved |

### Threshold Observations:
1. **L1 Threshold:** Both agents hit 100% success at the lowest tested boundary of **4 calls**. Neither required any replanning or additional budget.
2. **L2–L5 Absence of Threshold:** Increasing the call budget from 4 to 8, 12, 16, 24, and finally 100 calls (with up to 150,000 token budget) did not unlock a single successful episode for either architecture on Levels 2 through 5.

---

## 2. Marginal Value of Generative Reasoning ($\Delta \text{Success} / \Delta \text{Calls}$)

We evaluate the marginal return on increasing LLM budget across each transition:

$$\text{Marginal Return} = \frac{\Delta \text{Success Rate}}{\Delta \text{Budget}}$$

| Transition | $\Delta \text{Budget}$ | L1 Marginal Return | L2 Marginal Return | L3 Marginal Return | L4 Marginal Return | L5 Marginal Return |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **4 $\rightarrow$ 8** | +4 calls | 0.0 (already 100%) | **0.0** | **0.0** | **0.0** | **0.0** |
| **8 $\rightarrow$ 12** | +4 calls | 0.0 | **0.0** | **0.0** | **0.0** | **0.0** |
| **12 $\rightarrow$ 16** | +4 calls | 0.0 | **0.0** | **0.0** | **0.0** | **0.0** |
| **16 $\rightarrow$ 24** | +8 calls | 0.0 | **0.0** | **0.0** | **0.0** | **0.0** |
| **24 $\rightarrow$ 100** | +76 calls | 0.0 | **0.0** | **0.0** | **0.0** | **0.0** |

**Conclusion:** For cold-start exploration in long-horizon causal domains, the marginal return of additional LLM calls beyond budget 4 is **strictly zero** for both architectures.

---

## 3. Inference Saturation Points

An architecture exhibits **inference saturation** when providing a higher budget does not result in higher call consumption—the agent stops calling the LLM due to internal loop traps or action step exhaustion.

### 3.1 Adaptive ACRE Saturation
- **L1:** Saturates at **3.0 calls** (3,170 tokens). The initial SLOW route establishes hypotheses, and the rest executes via FAST/MEDIUM routes to goal completion in 5 steps.
- **L2:** Saturates at **17.0 calls** (24,070 tokens). The agent exhausts the 20 physical step limit while alternating between station interactions.
- **L3:** Saturates at **13.0 calls** (18,504 tokens). Physical step limit of 25 steps terminates the episode.
- **L4 & L5 (Severe Early Saturation):** Saturates at exactly **4.0 calls** (4,410 tokens).
  - *Mechanism:* After initial exploration, VOI assigns highest value to `station_01`. Because station action execution succeeds in contacting the station, the router classifies this as a high-confidence FAST-route interaction. The agent executes `USE_STATION station_01` repeatedly across 20+ steps without ever falling back to the SLOW route.

### 3.2 Qwen Plan + Executor Saturation
- **L1:** Saturates at **1.0 calls** (318 tokens). The initial 4-step plan is fully valid and executes without re-invocation.
- **L2:** Saturates at **14.4 calls** (7,292 tokens). Re-plans on `MINE block_03` failures until step 20.
- **L3:** Saturates at **17.0 calls** (8,914 tokens). Re-plans on world-shift invalidation until step 25.
- **L4:** Saturates at **21.6 calls** (11,566 tokens). Re-plans on missing smelt pre-requisites until step 30.
- **L5:** Saturates at **26.2 calls** (14,062 tokens). Re-plans on tool prerequisites and station interactions until step 35.

---

## 4. Cold-Start Token Efficiency Comparison

On successful episodes (Level 1):

```text
Qwen Plan + Executor:   318 tokens / success (1 call)
Adaptive ACRE:        3,170 tokens / success (3 calls)
Cost Ratio:           ACRE consumed 9.97× more tokens on Level 1
```

Why did ACRE consume ~10× more tokens on Level 1?
- Qwen PE generated a single concise 4-step plan from prompt text and executed it deterministically.
- Adaptive ACRE initialized its full Belnap lattice, evaluated VOI across all candidate hypotheses, and routed through multiple SLOW route verification cycles before confirming the skill contract.
- In trivial 1-region scenarios (L1), the overhead of formal epistemic reasoning exceeds the overhead of direct planning.

---

## 5. Summary & Implication

Giving agents more budget does not bridge the gap from Level 1 to Levels 2–5. The bottleneck is not compute or token context; it is the **epistemic representation of multi-step, cross-region causal dependencies**.

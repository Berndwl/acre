# ACRE Benchmark Lab: Metrics & Scientific Accounting Standard

## 1. Scientific Requirement: Explicit Missing Value Representation

> [!IMPORTANT]
> **Strict Scientific Rule**: Unmeasured, non-applicable, or undefined metrics must be reported as **`N/A`**, never as `0` or `0.0`. A value of zero represents a measured numerical quantity (e.g., zero failures, zero regret); reporting unmeasured variables as zero invalidates scientific integrity.

---

## 2. Metric Definitions Catalog

### 2.1 Information Gain (IG)
Measures the reduction in Shannon entropy over the active hypothesis space $\mathcal{H}$:
$$IG(a) = H(\mathcal{H}) - \mathbb{E}_{o \sim P(o|a)}[H(\mathcal{H} | o)]$$
Reported as entropy bits reduced per exploratory action.

### 2.2 Value of Information Regret (VOI Regret)
Measures sub-optimality in experiment selection compared to the lookahead or myopic optimal diagnostic action $a^*$:
$$\text{Regret}(a) = \max_{a' \in \mathcal{A}} \text{VOI}(a') - \text{VOI}(a)$$
When no ground-truth oracle is active, reported as bounded empirical regret.

### 2.3 Model-Mismatch Rate
The frequency with which real runtime observations $o_{actual}$ sharply contradict world-model predictions $\hat{o}$ beyond threshold $\tau$:
$$\text{MismatchRate} = \frac{\sum_{t=1}^T \mathbb{I}[\|\hat{o}_t - o_t\| > \tau]}{T}$$

### 2.4 Epistemic Divergence
The step index or rate at which competing agent trajectories diverge in their selected diagnostic actions from a shared epistemic state.

### 2.5 Skill Transfer Ratio ($STR$)
The ratio of exploratory steps required to solve an isomorphic target domain $B$ from a cold start versus with learned Skill Contracts v2:
$$STR = \frac{\text{Steps}_{\text{Cold}}(B) - \text{Steps}_{\text{Warm}}(B)}{\text{Steps}_{\text{Cold}}(B)}$$
A value of $1.0$ indicates zero-shot immediate procedural execution; $0.0$ indicates no transfer benefit.

### 2.6 Negative Transfer
The performance penalty or increase in invalid actions caused by inappropriately reusing an outdated skill contract in a shifted domain. If an environment does not test domain transfer, this field is strictly recorded as **`N/A`**.

### 2.7 Token-Efficiency per Point
The total token cost incurred divided by the normalized task score:
$$\text{TokenEfficiency} = \frac{\text{Total Tokens Incurred}}{\text{Final Score}}$$

---

## 3. Server-Side Statistical Aggregation (95% CI)

For all multi-seed batch evaluations ($N = 1, 10, 100$), the Benchmark Lab computes rigorous summary statistics:

1. **Arithmetic Mean**:
   $$\bar{x} = \frac{1}{N} \sum_{i=1}^N x_i$$
2. **Median**:
   The 50th percentile of sorted outcomes.
3. **Sample Standard Deviation ($s$)**:
   $$s = \sqrt{\frac{1}{N-1} \sum_{i=1}^N (x_i - \bar{x})^2}$$
4. **95% Confidence Interval**:
   - For continuous scores and steps (Student's $t$ / Gaussian normal):
     $$\text{CI}_{95\%} = \left[ \bar{x} - 1.96 \frac{s}{\sqrt{N}}, \, \bar{x} + 1.96 \frac{s}{\sqrt{N}} \right]$$
   - For binary success rates: Wilson score interval with continuity correction.

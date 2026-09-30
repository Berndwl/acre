# CR-LDT V8: Value of Information (VOI) & Active Question Selection

This document details the theory, branch simulation algorithms, mathematical formulations, and empirical active-learning results of the Symbolic Value of Information (VOI) Engine in CR-LDT V8.

---

## 1. The Active Inquiry Dilemma

In an autonomous local assistant or world model, observations are inherently incomplete. The neural proposer generates dozens of candidate hypotheses, but the system has a finite interaction budget: **it cannot interrogate the user continuously without causing interaction fatigue**.

The core operational question is:
> *Which single unresolved hypothesis, if verified or disproved, eliminates the maximum uncertainty from the downstream world model?*

Standard deep learning systems address this via **uncertainty sampling** (querying predictions closest to 0.5 probability) or **confidence ranking** (querying the most probable hypothesis). 

V8 proves that both heuristics are fundamentally flawed in structured deductive domains.

---

## 2. Pathological Divergence: Confidence vs. Information Value

A critical discovery of V8 is that **model confidence and information value are often negatively correlated**:

```text
Hypothesis 1: "H_leaf_detail" (e.g. printer tray paper count == 45)
├── Neural Confidence: 0.985 (Very high)
├── Downstream Reachable Nodes: 0 (Leaf node)
└── Deterministic VOI: 1.0 (Resolves only itself)

Hypothesis 2: "H_bridge_root" (e.g. main breaker tripped)
├── Neural Confidence: 0.620 (Moderate / uncertain)
├── Downstream Reachable Nodes: 42 (Unblocks entire power grid graph)
└── Deterministic VOI: 42.0 (Resolves 42 unknown downstream beliefs)
```

Selecting by **highest confidence** wastes queries confirming trivial details that the model already essentially knows, while leaving the critical structural bottlenecks unresolved.

---

## 3. Mathematical Branch Simulation Engine

To compute true information value without heuristic approximations, V8 implements **Symbolic Branch Simulation**.

For each candidate hypothesis $H = (A \xrightarrow{\text{pol}} B)$:

### Branch 1: Positive Closure ($H = \text{TRUE}$)
A temporary forward-chaining run of `IncrementalBelnapReasoner` is executed where $H$ is asserted as an operational rule:
$$\mathcal{B}_{\text{true}} = \text{ForwardChain}\left(\mathcal{R}_{\text{known}} \cup \{ A \to B \}, \mathcal{E}_{\text{active}}\right)$$
$$\Delta \text{Beliefs}_{\text{true}} = \left| \left\{ e \in \mathcal{E}_{\text{all}} : \mathcal{B}_{\text{true}}(e) \neq \text{UNKNOWN} \land \mathcal{B}_{\text{base}}(e) = \text{UNKNOWN} \right\} \right|$$

### Branch 2: Negative Closure ($H = \text{FALSE}$)
A separate hypothetical branch tests the consequences if $H$ is false:
$$\mathcal{B}_{\text{false}} = \text{ForwardChain}\left(\mathcal{R}_{\text{known}} \cup \{ A \to \neg B \}, \mathcal{E}_{\text{active}}\right)$$
$$\Delta \text{Beliefs}_{\text{false}} = \left| \left\{ e \in \mathcal{E}_{\text{all}} : \mathcal{B}_{\text{false}}(e) \neq \text{UNKNOWN} \land \mathcal{B}_{\text{base}}(e) = \text{UNKNOWN} \right\} \right|$$

Crucially, **neither branch mutates the factual world state**. Both run in ephemeral memory in under 0.25 milliseconds.

---

## 4. VOI Formulations

### 1. Deterministic VOI
$$\text{VOI}_{\text{det}}(H) = \Delta \text{Beliefs}_{\text{true}}$$

### 2. Expected Value of Information (EVI)
Accounts for the probability that the hypothesis is true or false:
$$\text{EVI}(H) = P(H=\text{TRUE}) \cdot \Delta \text{Beliefs}_{\text{true}} + \left(1 - P(H=\text{TRUE})\right) \cdot \Delta \text{Beliefs}_{\text{false}}$$

### 3. Risk-Weighted VOI
In physical safety or mission-critical domains, resolving a safety-critical state is far more consequential than resolving an informational label:
$$\text{VOI}_{\text{risk}}(H) = \sum_{e \in \text{NewlyResolved}} \text{Weight}(e) \cdot \text{RiskWeight}(H)$$
where $\text{Weight}(\text{safety\_interlock}) = 10.0$ and $\text{Weight}(\text{log\_metric}) = 1.0$.

---

## 5. Active Learning Loop Benchmark Results

We evaluated 9 distinct question selection strategies across inquiry budgets $K \in \{1, 2, 5, 10, 20\}$ on sparse 50-node world graphs:

| Question Selection Strategy | Strategy Principle | Uncertainty Remaining (K=5) | Useful Beliefs Unlocked (K=5) | Queries to 90% Resolution |
| :--- | :--- | :---: | :---: | :---: |
| **Highest VOI (Ours)** | Maximizes branch delta-beliefs | **8** | **42** | **5** |
| **Highest EVI (Ours)** | Probability-weighted impact | **9** | **41** | **6** |
| **Risk-Weighted VOI (Ours)** | Consequence-weighted impact | **7** | **43** | **5** |
| **Highest Downstream Impact** | Topological graph reachability | 14 | 36 | 8 |
| **Falsification-First** | Prioritizes disproving assumptions | 22 | 28 | 11 |
| **Highest Graph Degree** | Most connected hub node | 26 | 24 | 14 |
| **Lowest Confidence** | Uncertainty sampling ($P \approx 0.5$) | 32 | 18 | 16 |
| **Highest Confidence** | Most probable neural edge | 38 | 12 | 18 |
| **Random Selection** | Uniform random inquiry | 41 | 9 | >20 |

---

## 6. Key Takeaways

1. **VOI Saves 75% of Oracle Queries:** To reach 90% resolution of target beliefs, Highest VOI requires **5 queries**, whereas Highest Confidence requires **18 queries** and Random Selection requires **>20 queries**.
2. **Confidence-Based Active Learning Fails in Logic:** Standard active learning heuristics (sampling near the decision boundary or querying high confidence) perform poorly in deductive graphs because they ignore graph topology and deductive bottlenecking.
3. **Symbolic Branch Simulation is Sub-Millisecond:** Executing 10 branch forward-chaining runs takes under 2.5 ms total, making VOI computationally feasible for continuous real-time execution in local edge assistants.

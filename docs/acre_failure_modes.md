# ACRE Failure Modes & Risk Analysis

## Architectural Vulnerabilities, Empirical Breakdown, Detectability, and Prototype Mitigations

**Target System:** ACRE (*Autonomous Causal-Relational Epistemic System*)  
**Companion Documents:**
- [docs/acre_frozen_architecture.md](file:///c:/Users/Gebruiker/Documents/playground/docs/acre_frozen_architecture.md)
- [docs/acre_validation_report.md](file:///c:/Users/Gebruiker/Documents/playground/docs/acre_validation_report.md)
- [docs/acre_prototype_spec.md](file:///c:/Users/Gebruiker/Documents/playground/docs/acre_prototype_spec.md)

---

## Overview

A central tenet of the ACRE validation milestone was aggressive stress testing to expose real failure boundaries before prototype construction. The validation suite revealed six distinct, reproducible failure modes. Rather than masking these limitations, this document catalogues their theoretical mechanisms, empirical manifestations, system self-detectability, and required prototype guardrails.

```text
================================================================================
ACRE FAILURE MODES TAXONOMY
--------------------------------------------------------------------------------
FM-1: Confounder Leakage & False Causal Promotion Under Finite Samples
FM-2: The VOI "Passive Observation Trap" (Cost-Averse Diagnostic Avoidance)
FM-3: Neural Proposer Overconfidence & Semantic Prior Dependency
FM-4: O(N²) Candidate Enumeration & Forward-Chain Latency Explosion
FM-5: Premature Promotion & Correlation Persistence (Delayed Refutation)
FM-6: Observational Equivalence vs. Epistemic Contradiction Underdetermination
================================================================================
```

---

## Failure Mode 1: Confounder Leakage & False Causal Promotion

### 1.1. Theoretical Mechanism & Root Cause
In causal discovery, if two variables $X$ and $Y$ are driven by an unobserved latent variable $U$ ($X \leftarrow U \rightarrow Y$), observational conditioning cannot break the confounding association without either:
1. Observing $U$ and conditioning on it ($I(X; Y \mid U) = 0$), or
2. Performing an active interventional perturbation $\text{do}(X = x)$ to assess whether $P(Y \mid \text{do}(X)) = P(Y)$.

When the agent's action budget is exhausted before executing $\text{do}(X)$, or when the interventional sample size is small ($N_{do} < 5$), System G's conditional mutual information (CMI) gate evaluates only observable conditioning sets $Z \subset V_{obs}$. If no visible variable screens off $X$ and $Y$, the empirical correlation passes the threshold ($I(X; Y \mid Z) \ge 0.05$), falsely promoting a non-causal association into an accepted causal rule.

### 1.2. Empirical Manifestation in Validation Suite
In `causal_precision_stress.csv` (10,000 decisions across adversarial topologies with latent drivers):
- **False Positives:** 11 non-causal edges promoted out of 12 total promotions.
- **False Promotion Rate:** **91.67%** under adversarial latent confounding.
- **Empirical Precision:** **8.33%** (95% CI: [1.49%, 35.39%]).
- **Specificity:** **99.89%** (correctly rejected 9,800 out of 9,811 non-causal pairs).

### 1.3. Severity & Impact in Prototype
**CRITICAL.** If a false causal rule is accepted into the Belnap Reasoner, it generates erroneous downstream deductions. While Belnap logic prevents logical explosion, it will deduce incorrect world states with certainty.

### 1.4. Self-Detectability
- **Can ACRE detect this internally? NO (Observational) / YES (Post-Intervention).**
- Purely observationally, ACRE cannot distinguish $X \rightarrow Y$ from $X \leftarrow U \rightarrow Y$.
- *Detection Opportunity:* If ACRE later executes an intervention $\text{do}(X)$ and observes zero change in $Y$, an epistemic mismatch alarm is triggered.

### 1.5. Mandatory Prototype Guardrails
1. **Strict Interventional Gating:** No hypothesis may transition to `CAUSALLY_SUPPORTED` without at least $N_{intervene} \ge 2$ physical or simulated interventions on the cause variable.
2. **Explicit "Latent Confounder Suspected" State:** When correlation is high but no intervention has occurred, tag the relationship as `CORRELATED_UNVERIFIED` rather than promoting it to an operational rule.

---

## Failure Mode 2: The VOI "Passive Observation Trap"

### 2.1. Theoretical Mechanism & Root Cause
The Value-of-Information formula balances expected information gain $\mathbb{E}[\Delta H]$ against action cost $C(a)$:

$$\text{VOI}(a) = \frac{\mathbb{E}[\Delta H(a)] + \beta \cdot U(a)}{C(a)}$$

By default, passive telemetry queries cost $C(\text{observe}) = 1$, whereas active interventions cost $C(\text{intervene}) = 5$ (or up to $25$ for disruptive actions like system restarts).
Because passive queries have a low denominator, their ratio $\text{VOI}(a)$ often exceeds that of an intervention, even when the intervention has vastly higher true diagnostic entropy reduction. The agent becomes trapped in a loop of querying irrelevant downstream telemetry to avoid paying the cost of a definitive test.

### 2.2. Empirical Manifestation in Validation Suite
In `voi_regret.csv` and `strong_baseline_comparison.csv`:
- In counterfactual audits, ACRE matched the Oracle action in only **44.44%** of steps.
- In `strong_baseline_comparison.csv`, `GREEDY_CONSTRAINT_REDUCTION` achieved **higher discovered edge F1** (0.0368 vs. 0.0191 at budget 20; 0.0280 vs. 0.0000 at budget 40) because the classical baseline aggressively performed interventional tests that bisected candidate spaces, while ACRE repeatedly chose passive observations.

### 2.3. Severity & Impact in Prototype
**HIGH.** In an interactive troubleshooting incident, a human operator will see ACRE suggest trivial telemetry inspections rather than recommending the crucial breaker test or service restart needed to diagnose the failure.

### 2.4. Self-Detectability
- **Can ACRE detect this internally? YES.**
- If consecutive passive observations yield $\Delta H \le 0.01$ (diminishing returns), the system can detect stagnation in information gain.

### 2.5. Mandatory Prototype Guardrails
1. **Information Saturation Penalty:** If two consecutive passive queries fail to resolve candidate hypotheses, apply an exponential decay to passive query VOI: $C_{eff}(\text{observe}) \leftarrow C \cdot 2^{k}$.
2. **Intervention Incentive Bonus:** Add a diagnostic disambiguation bonus to interventions when the hypothesis ledger contains competing, mutually exclusive explanations.

---

## Failure Mode 3: Neural Proposer Overconfidence & Semantic Prior Dependency

### 3.1. Theoretical Mechanism & Root Cause
System E was trained to generate plausible hypotheses using graph representations and semantic entity embeddings. When presented with realistic names (e.g. `api_latency`, `database_pool`), the model assigns high confidence based on pre-trained semantic priors. However, the neural confidence output is not calibrated against empirical graph validity.

### 3.2. Empirical Manifestation in Validation Suite
In `confidence_calibration.csv` and `semantic_ablation.csv`:
- **Expected Calibration Error (ECE):** **0.3904** (39.04% miscalibration gap).
- **Precision at ~50% confidence:** Only **11.20%**.
- **Anonymous Graph Collapse:** When nodes were renamed to anonymous identifiers ($X_{101}, X_{102}$), discovered Edge F1 dropped from **0.0800** to **0.0000**, proving the neural proposer is incapable of proposing structural edges without semantic cues.

### 3.3. Severity & Impact in Prototype
**MEDIUM.** If a user relies on neural confidence scores to trust a hypothesis, they will be severely misled.

### 3.4. Self-Detectability
- **Can ACRE detect this internally? NO.**
- The neural network cannot evaluate its own out-of-distribution calibration error at inference time.

### 3.5. Mandatory Prototype Guardrails
1. **UI Confidence Decoupling:** In the prototype UI, neural confidence must **never** be displayed as an epistemic probability. It must be presented strictly as a *"Heuristic Exploration Priority"* (e.g., Low / Medium / High priority).
2. **Platt Scaling / Temperature Calibration:** Apply post-hoc isotonic or temperature scaling ($T \approx 2.4$) to raw logits before displaying scores.

---

## Failure Mode 4: $O(N^2)$ Candidate Enumeration Latency Explosion

### 4.1. Theoretical Mechanism & Root Cause
In `StructureProposerEngine.propose_dedicated`, the system generates all candidate directed pairs $(u, v) \in V \times V$ ($u \neq v$) and evaluates each pair sequentially through the PyTorch neural network. For $N$ variables, there are $N(N-1)$ directed pairs. Because evaluation is unbatched and CPU-GPU transfer overhead occurs per step, inference runtime grows as $O(N^2)$.

### 4.2. Empirical Manifestation in Validation Suite
In `scale_results.csv` and `runtime_results.csv`:
- $N=10$: **31.4 ms** total cycle (Interactive)
- $N=25$: **192.5 ms** total cycle (Interactive)
- $N=50$: **886.6 ms** total cycle (Lagging)
- $N=100$: **4,077.9 ms** total cycle (Unusable interactively)
- $N=250$: **25.8 seconds** per cycle
- $N=1,000$: **16.0 minutes** per cycle

```text
Cycle Latency vs Node Count (Log-Log Trend)
Latency
  ^
  |                                                * 961s (N=1000)
  |                                   * 25.8s (N=250)
  |                         * 4.08s (N=100)
  |              * 886ms (N=50)
  |       * 192ms (N=25) [INTERACTIVE CEILING]
  |  * 31ms (N=10)
  +----------------------------------------------------> Node Count
```

### 4.3. Severity & Impact in Prototype
**FATAL FOR LARGE GRAPHS; NEGLIGIBLE FOR $N \le 25$.**
An interactive prototype will freeze and cause browser timeout if instantiated with $>50$ variables.

### 4.4. Self-Detectability
- **Can ACRE detect this internally? YES.**
- System inspects `len(world.variables)` at initialization.

### 4.5. Mandatory Prototype Guardrails
1. **Hard Graph Size Ceiling:** The prototype API must enforce a hard limit of $N \le 25$ nodes at world creation (`POST /worlds`).
2. **Topology Pruning:** If larger worlds must be ingested offline, enforce k-NN or correlation-based candidate pre-filtering to bound candidate pairs to $O(k \cdot N)$.

---

## Failure Mode 5: Premature Promotion & Correlation Persistence

### 5.1. Theoretical Mechanism & Root Cause
In sequential streaming environments, an agent may observe dozens of passive telemetry points before conducting an intervention. If 20 consecutive readings show $A=1$ and $B=1$, the statistical correlation counter reaches high statistical significance. If the threshold triggers causal promotion before any active intervention occurs, the rule $A \rightarrow B$ enters the accepted rule set.
When a subsequent intervention $\text{do}(A=1) \implies B=0$ refutes the causal link, the single interventional failure may be outweighed by the 20 historical observational points if the ledger uses unweighted aggregate statistics.

### 5.2. Empirical Manifestation in Validation Suite
In `belief_revision.csv` (10 torture trials with 20 correlated observations followed by $\text{do}(A)$ refutation):
- In **3 out of 10 trials**, the hypothesis remained `CAUSALLY_SUPPORTED` after the intervention.
- The system suffered from **persistent contamination**, retaining a false rule and deriving incorrect Belnap conclusions.

### 5.3. Severity & Impact in Prototype
**HIGH.** Undermines user trust when an explicitly disproven explanation continues to guide deductions.

### 5.4. Self-Detectability
- **Can ACRE detect this internally? YES.**
- Belnap forward-chaining detects a contradiction between the expected rule outcome and the physical interventional observation, raising a `CONFLICT` state.

### 5.5. Mandatory Prototype Guardrails
1. **Lexicographic Interventional Dominance:** Interventional evidence must have infinite weight over observational correlation. A single validated negative intervention $\Delta(Y \mid \text{do}(X)) < \tau$ must immediately and irrevocably transition a rule to `REJECTED`, regardless of observational count.
2. **Immediate Ledger Purge:** When a rule is rejected, the Belnap reasoner must automatically retract all downstream deductions supported by that rule.

---

## Failure Mode 6: Observational Equivalence vs. Epistemic Contradiction

### 6.1. Theoretical Mechanism & Root Cause
In DAGs, certain structures share identical observational distributions (Markov Equivalence Classes, e.g., $A \rightarrow B \rightarrow C$ vs $A \leftarrow B \rightarrow C$ vs $A \leftarrow B \leftarrow C$).
In contrast, conflicting physical sensors report opposing values for the exact same variable ($S_1 \implies X=\mathbf{T}$, $S_2 \implies X=\mathbf{F}$).
A naive epistemic engine may confuse an unidentifiable directional fork with a physical sensor contradiction.

### 6.2. Empirical Manifestation in Validation Suite
In `showcase_results.csv` (Showcase 3 vs Showcase 10):
- Showcase 3 (Contradictory Sensors) correctly resolved to Belnap $\top$ (`CONFLICT`).
- Showcase 10 (Markov Equivalence) correctly triggered epistemic abstention (*"I cannot determine causal direction from observational data"*), but only after explicit candidate scoring.

### 6.3. Severity & Impact in Prototype
**MEDIUM.** Risk of reporting sensor failure when the underlying issue is merely an unidentifiable causal orientation.

### 6.4. Self-Detectability
- **Can ACRE detect this internally? YES.**
- Distinct representations: Variable-level conflict is stored in Belnap states (`BeliefState.CONFLICT`), whereas structural unidentifiability is stored in the Hypothesis Ledger as dual-direction hypotheses with equal likelihood.

### 6.5. Mandatory Prototype Guardrails
1. **Clear UI Separation:** The prototype UI must clearly distinguish **"Sensor Conflict"** (physical disagreement) from **"Observational Equivalence"** (structural ambiguity).
2. **Targeted Disambiguation Actions:** For structural equivalence, recommend interventional tests on the root node; for sensor conflicts, recommend sensor recalibration queries.

---

## Summary Matrix: Failure Modes & Implemented Guardrails

| Failure Mode | Severity | Self-Detectability | Validation Evidence | Prototype Guardrail |
| :--- | :---: | :---: | :--- | :--- |
| **FM-1: Confounder Leakage** | Critical | Partial (Post-intervention) | 8.33% Causal Precision, 11 FP | Mandatory $N_{do} \ge 2$ interventional gating |
| **FM-2: Passive Observation Trap** | High | Yes (Entropy stagnation) | 44.4% Top-1 Oracle match | Passive saturation penalty, intervention bonus |
| **FM-3: Neural Overconfidence** | Medium | No | ECE = 39.04%, 0% F1 anonymous | Label as exploration priority; decouple from truth |
| **FM-4: O(N²) Latency Explosion** | Fatal ($N>50$) | Yes (Node count check) | 4.08s at N=100, 16 min at N=1000 | Hard cap at $N \le 25$ nodes for interactive UI |
| **FM-5: Premature Promotion** | High | Yes (Belnap conflict) | 30% persistent contamination | Lexicographic interventional dominance |
| **FM-6: Equivalence vs Conflict** | Medium | Yes (Schema separation) | Showcase 3 vs Showcase 10 | Separate UI panels for sensor vs structural ambiguity |

---

## Conclusion

None of these failure modes disqualify ACRE from functioning as an interactive research prototype, **provided that the operational boundaries and guardrails are strictly enforced in the prototype implementation**. The prototype must operate in bounded worlds ($N \le 25$), demand physical interventions before causal promotion, and display neural confidence as exploration priority rather than truth.

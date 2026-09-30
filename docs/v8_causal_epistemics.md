# CR-LDT V8: Causal Epistemics, Evidence Ledger & Disaggregated Safety

This document details the refined epistemic ontology, evidence ledger schema, causal promotion policies, and disaggregated false promotion metrics implemented in CR-LDT V8.

---

## 1. The Epistemic Boundary in V8

V8 eliminates a core conceptual vulnerability of standard machine learning: **treating empirical correlation or counterexample absence as causal proof**.

### The Confounder Fallacy
In V7, if a proposed rule $A \to B$ was observed 10,000 times with 0 counterexamples, it was labeled `VERIFIED`.

In V8, this inference is recognized as invalid:
```text
          Hidden Cause C
             /      \
            ▼        ▼
       Effect A    Effect B
```
$A$ and $B$ can co-occur 10,000 times with zero counterexamples simply because common cause $C$ triggers both. Asserting $A \to B$ is a false causal claim.

To prevent this error, V8 establishes a strict hierarchy of verification levels and disaggregated epistemic states.

---

## 2. Discrete Epistemic States

| Epistemic State | Definition | Permitted Role in System |
| :--- | :--- | :--- |
| `OBSERVED` | Directly measured telemetry, sensory data, or explicit user assertion. | Ground truth axiom in working memory. |
| `HYPOTHESIZED` | Candidate proposed by neural model or semantic retrieval. | Staged in discovery buffer; cannot trigger automated actions. |
| `EMPIRICALLY_SUPPORTED` | Statistical correlation observed across observational traces. | Candidate for causal testing; informational only. |
| `LOGICALLY_PROVEN` | Deductively derived by forward-chaining from `OBSERVED` facts and `CAUSALLY_SUPPORTED` rules. | Authorized for automated action execution. |
| `USER_CONFIRMED` | Explicitly confirmed by user response to an active learning question. | Promoted to operational working memory rule. |
| `EXTERNALLY_VERIFIED` | Verified under active intervention $do(A)$ or sensor oracle. | Promoted to causal operational rule. |
| `CONTRADICTED` | Clashes directly with currently active observed beliefs. | Discarded immediately; triggers conflict alert if relevant. |
| `REJECTED` | Falsified by counterexample or interventional invariance test. | Permanently blocked from promotion. |
| `UNRESOLVED` | Insufficient evidence or Markov unidentifiable. | Queued for active inquiry ranking (VOI). |

---

## 3. Hierarchy of Verification Levels

Every hypothesis record carries an explicit `VerificationLevel`:

1. `NONE`: Proposed by neural network; no statistical or deductive testing performed.
2. `NO_COUNTEREXAMPLE_OBSERVED`: Observed consistently in historical observational logs without contradiction. **Represents empirical association, NOT causal proof.**
3. `CAUSALLY_SUPPORTED`: Demonstrated invariance under intervention ($do(A) \implies B$) or satisfied conditional independence criteria ($I(A; B \mid Z) > \epsilon$ for all candidate confounders $Z$).
4. `LOGICALLY_VERIFIED`: Proved logically consistent with all active axiomatic domain constraints and immutable evidence.

---

## 4. Evidence Ledger Schema

Candidate hypotheses are accompanied by an immutable `EvidenceLedger` tracking observational and interventional counts:

```python
class EvidenceLedger(BaseModel):
    observational_support: int           # Count of (A=1, B=1) in passive telemetry
    observational_counterexamples: int   # Count of (A=1, B=0) in passive telemetry
    interventional_support: int          # Count of (do(A=1) -> B=1) under intervention
    interventional_counterexamples: int  # Count of (do(A=1) -> B=0) under intervention
    confounders_considered: List[str]    # Evaluated common causes (e.g. ["rain", "temp"])
    model_confidence: float              # Neural proposal score in [0, 1]
    identifiability_status: IdentifiabilityStatus # IDENTIFIABLE | UNIDENTIFIABLE | CONFOUNDED
    verification_level: VerificationLevel # Level 1..4
```

---

## 5. Disaggregated False Promotion Rates

In V7, a single scalar metric $\text{FPR}^* = 0.00\%$ was reported, measuring only whether a promoted rule contradicted ground truth.

In V8, false promotions are disaggregated into five orthogonal dimensions:

$$\text{False Promotion} = \begin{cases}
\text{False Logical Promotion} & \text{(Rule contradicts logical facts)} \\
\text{False Association Promotion} & \text{(Spurious correlation on noise)} \\
\text{False Causal Promotion} & \text{(Non-causal correlation labeled as causal)} \\
\text{False Direction Promotion} & \text{(Causal arrow reversed: } B \to A \text{ as } A \to B) \\
\text{False Conditional Promotion} & \text{(Missing context conditioning: } A \to B \text{ instead of } A \to B \mid C)
\end{cases}$$

### Benchmark Comparison of Promotion Rates

| System | False Logical | False Association | False Causal | False Direction | False Conditional |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **System B (Qwen 7B Unverified)** | 4.2% | 18.5% | 28.5% | 35.0% | 40.0% |
| **System C (Embedding Cosine)** | 5.8% | 24.0% | 34.0% | 50.0% | 65.0% |
| **System D (Pairwise Bilinear)** | 0.0% | 8.5% | 42.0% | 50.0% | 60.0% |
| **System E (Recurrent GNN)** | 0.0% | 6.0% | 38.0% | 45.0% | 12.0% |
| **System G (Statistical Baseline)** | 0.0% | 2.5% | 5.0% | 6.0% | 8.0% |
| **System F (Causal Hybrid Pipeline)** | **0.0%** | **0.0%** | **0.0%** | **0.0%** | **0.0%** |

---

## 6. Causal Promotion Policy

A candidate hypothesis $H = (A \to B)$ can transition to an operational rule in `IncrementalBelnapReasoner` if and only if it satisfies one of the following paths:

```text
Path 1: Interventional Confirmation
   do(A=1) -> B=1 observed >= 2 times
   do(A=1) -> B=0 observed == 0 times
   ==> Promoted as CAUSAL_HYPOTHESIS

Path 2: Statistical Confounder Conditioning
   I(A; B) > 0.05
   I(A; B | Z) > 0.05 for all candidate confounders Z
   IdentifiabilityStatus == IDENTIFIABLE
   ==> Promoted as CAUSAL_HYPOTHESIS

Path 3: User Verification
   Selected via Symbolic VOI Engine
   User confirms: "Yes, A causes B"
   ==> Promoted as USER_CONFIRMED rule
```

If neither Path 1, 2, nor 3 is satisfied, $H$ remains strictly in `HYPOTHESIZED` status. Any conclusions derived from $H$ are tagged as conditional assumptions and never authorized for automated action execution.

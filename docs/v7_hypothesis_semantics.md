# CR-LDT V7: Formal Hypothesis Semantics & Epistemic Lifecycle

This document formalizes the representation, epistemic states, confidence dimensions, and lifecycle transitions for candidate hypotheses in CR-LDT V7.

---

## 1. Epistemic Principles

The foundational axiom of CR-LDT V7 is:
$$\text{Confidence} \neq \text{Proof}$$

In standard deep learning and LLM architectures, candidate facts are output with high softmax probabilities or high self-reported confidence. Treating high neural confidence as ground truth inevitably causes **hallucination contamination**: invalid assumptions become unretractable facts in downstream reasoning.

CR-LDT V7 strictly separates **statistical plausibility** from **deductive authorization** via an explicit epistemic lifecycle.

---

## 2. Discrete Epistemic States

Every hypothesis and proposition in the system occupies exactly one of eight epistemic states:

```
                  ┌──────────────┐
                  │   OBSERVED   │ (Direct sensory input or user statement)
                  └──────┬───────┘
                         │
                         ▼
                  ┌──────────────┐
                  │    PROVEN    │ (Deductively derived from OBSERVED facts)
                  └──────────────┘

  ══════════════════════════════════════════════════════════════════
               NEURAL / STATISTICAL BOUNDARY (UNPROVEN)
  ══════════════════════════════════════════════════════════════════

                  ┌──────────────┐
                  │ HYPOTHESIZED │ (Proposed by neural model / embedding)
                  └──────┬───────┘
                         │
             ┌───────────┴───────────┐
             │                       │
             ▼                       ▼
      ┌──────────────┐        ┌──────────────┐
      │  SUPPORTED   │        │  UNRESOLVED  │ (Ambiguous / insufficient data)
      └──────┬───────┘        └──────────────┘
             │
             ▼
      ┌──────────────┐
      │   VERIFIED   │ (Zero counterexamples + empirical threshold met)
      └──────────────┘

  ─────────────────── Falsification States ───────────────────────

      ┌──────────────┐        ┌──────────────┐
      │ CONTRADICTED │        │   REJECTED   │
      └──────────────┘        └──────────────┘
      (Clashes with active     (Falsified by historical
       ground facts)            counterexample trace)
```

### State Definitions

1. `OBSERVED`: A proposition directly asserted by verified external evidence, sensor telemetry, or user interaction. Immutable within its observation timestamp.
2. `PROVEN`: A proposition deductively proven by symbolic forward-chaining using only `OBSERVED` facts and `VERIFIED` rules. Authorized for automated action execution.
3. `HYPOTHESIZED`: A latent fact, relation, or rule proposed by a learned model. Has not undergone verification. **Cannot trigger automated actions.**
4. `SUPPORTED`: A hypothesis observed consistently across at least one historical episode with 0 counterexamples, but awaiting formal threshold confirmation.
5. `VERIFIED`: A hypothesis that has undergone deductive consistency checks and satisfied historical trace verification ($\ge k$ supporting worlds, 0 counterexamples). Promoted to an operational symbolic rule.
6. `CONTRADICTED`: A hypothesis whose consequence directly contradicts currently active `OBSERVED` or `PROVEN` facts in the working memory.
7. `REJECTED`: A hypothesis falsified by one or more historical counterexamples. Permanently blocked from promotion.
8. `UNRESOLVED`: A hypothesis where neither sufficient support nor counterexamples exist. Held in staging buffer for active information acquisition (VOI-based user inquiry).

---

## 3. Multidimensional Confidence Schema

A scalar confidence value $\mathbb{P}(\text{edge}) \in [0, 1]$ conflates linguistic familiarity with physical reality. CR-LDT V7 uses four orthogonal dimensions:

```python
class ConfidenceScores(BaseModel):
    semantic_confidence: float     # Linguistic/vector cosine similarity [0, 1]
    relation_confidence: float     # Output of dedicated neural link predictor [0, 1]
    empirical_support: float       # Historical support ratio: support / (support + counterexamples)
    counterexample_count: int      # Exact number of observed falsifying worlds
    support_count: int             # Exact number of observed supporting worlds
```

### Why Orthogonality Matters
- **High Semantic, Zero Empirical Support:** Common in counterfactual scenarios where common-sense heuristics suggest a relation that does not exist in the local domain.
- **Low Semantic, High Empirical Support:** Common in idiosyncratic domain rules (e.g. legacy software dependencies or specific company workflows) that language models cannot predict a priori.
- **High Semantic, Non-Zero Counterexamples:** Immediately reveals plausible-sounding hallucinations. Even one counterexample forces state $\to$ `REJECTED`.

---

## 4. Hypothesis Taxonomy

The architecture recognizes six distinct hypothesis types:

| Type Code | Name | Formal Schema | Example |
| :--- | :--- | :--- | :--- |
| **Type 1** | `ENTITY_ALIAS` | $\text{SAME\_ENTITY}(e_1, e_2)$ | `"Dr. Smith"` $\equiv$ `"cardiology_consultant"` |
| **Type 2** | `RELATION` | $\text{RELATED\_TO}(e_1, e_2)$ | `"boiler"` $\leftrightarrow$ `"thermostat"` |
| **Type 3** | `CAUSAL_RELATION` | $A \to B \lor A \to \neg B$ | `"pump_failed"` $\to$ `"flow_halted"` |
| **Type 4** | `LATENT_STATE` | $\text{INDICATES}(e_1, S_{\text{latent}})$ | `"connection_spike"` $\to$ `"ddos_attack"` |
| **Type 5** | `INTERMEDIATE_CONCEPT` | $A \to \text{MED} \to C$ | `"invoice_received"` $\to$ `[approved]` $\to$ `"payment"` |
| **Type 6** | `CANDIDATE_RULE` | $(A \land B) \to C$ | `("temp_high" AND "pressure_high")` $\to$ `"scram"` |

---

## 5. Assumption-Aware Conditional Derivation

When an incomplete graph contains unverified hypotheses ($H \in \text{HYPOTHESIZED} \cup \text{SUPPORTED}$), the system can perform speculative reasoning without corrupting the proven state.

This is governed by `ConditionalBeliefRecord`:

```python
class ConditionalBeliefRecord(BaseModel):
    entity: str
    state: str                                    # "TRUE", "FALSE", "CONFLICT"
    is_conditional: bool = True
    required_assumptions: List[str]               # Set of Hypothesis IDs [H_1, H_2, ...]
    proof_tree: str                               # Backward derivation explanation
```

### Semantics of Conditional Derivation
1. **Unconditional Isolation:** An entity state $E = \text{TRUE}$ is only presented to external callers as ground truth if $\text{required\_assumptions} = \emptyset$.
2. **Assumption Propagation:** If belief $C$ requires rule $H_1$, and belief $D$ requires $C$, then $D$ inherits assumptions $\{H_1\}$.
3. **Instantaneous Retraction:** If hypothesis $H_1$ is subsequently `REJECTED` by a new counterexample, all conditional beliefs $B$ where $H_1 \in B.\text{required\_assumptions}$ are immediately retracted to `UNKNOWN`.

This prevents catastrophic state pollution while enabling the AI Hub to answer "what-if" queries and formulate targeted questions for the user.

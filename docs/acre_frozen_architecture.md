# ACRE Frozen Architecture & Hyperparameter Specification

**Status:** FROZEN  
**Milestone:** ACRE Independent Validation & Hardening  
**Parent Milestones:** CR-LDT V1–V9  
**No benchmark-driven architectural changes or hyperparameter modifications permitted.**

---

## 1. Executive Summary & Epistemic Cycle

The **ACRE** (*Autonomous Causal-Relational Epistemic System*) architecture is an autonomous epistemic engine that combines neural structure generation, statistical causal screening, 4-valued symbolic belief propagation, and decision-theoretic experiment selection.

The closed-loop discovery cycle is defined by 6 strictly partitioned stages:

```text
┌─────────────────────────────────────────────────────────────────────────┐
│                        HIDDEN WORLD ENVIRONMENT                         │
│           (Private SCM, latent variables, exogenous noise)              │
└─────────────────────────────────┬───────────────────────────────────────┘
                                  │ Public API: observe, query, intervene
                                  ▼
┌─────────────────────────────────────────────────────────────────────────┐
│ 1. RECURRENT RELATIONAL PROPOSER (System E, T=4)                        │
│    Embeds entities, propagates multi-hop relational context, proposes   │
│    candidate causal hypotheses H: A -> B with neural confidence.        │
└─────────────────────────────────┬───────────────────────────────────────┘
                                  ▼
┌─────────────────────────────────────────────────────────────────────────┐
│ 2. HYPOTHESIS LEDGER & EPISTEMIC LIFECYCLE                              │
│    Maintains pool of hypotheses, tracks observations, interventions,    │
│    competing explanations, and verification levels.                     │
└─────────────────────────────────┬───────────────────────────────────────┘
                                  ▼
┌─────────────────────────────────────────────────────────────────────────┐
│ 3. STATISTICAL / CAUSAL GATE (System G)                                 │
│    Screens for confounding (X <- Z -> Y via CMI), colliders, and        │
│    verifies interventional invariance do(X=1). Rejects or supports.     │
└─────────────────────────────────┬───────────────────────────────────────┘
                                  ▼
┌─────────────────────────────────────────────────────────────────────────┐
│ 4. INCREMENTAL BELNAP REASONER (4-Valued Deduction)                     │
│    Propagates accepted rules and direct evidence to fixed point.        │
│    Beliefs: UNKNOWN (0), TRUE (1), FALSE (2), CONFLICT (3).             │
└─────────────────────────────────┬───────────────────────────────────────┘
                                  ▼
┌─────────────────────────────────────────────────────────────────────────┐
│ 5. VALUE-OF-INFORMATION (VOI) PLANNER                                   │
│    Simulates branch consequences: W + (H=TRUE) vs W + (H=FALSE).        │
│    Computes expected information gain, resolving capacity & cost ratio. │
└─────────────────────────────────┬───────────────────────────────────────┘
                                  ▼
┌─────────────────────────────────────────────────────────────────────────┐
│ 6. ACTION SELECTION & EXECUTION                                         │
│    Selects optimal experiment (observe, repeat, query, intervene).      │
│    Dispatches to HiddenWorld and triggers belief revision on surprise.  │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## 2. Component Specifications

### 2.1. Recurrent Relational Proposer (System E)
- **Architecture**: Multi-hop Message Passing Graph Neural Network with Recurrent GRU State Update.
- **Layers**:
  - Entity Embedding Projector: Linear($D_{in}=64 \to D=64$) + LayerNorm + LeakyReLU(0.1).
  - Recurrent Relational Layer: 2-layer GCN message passing with pairwise relation gate.
  - Recurrent State Update: GRUCell($D=64, D=64$).
  - Bilinear Relation Scorer: Score($u, v$) = $\sigma(u^T W v + b)$.
  - Polarity Head: Linear($2D \to 2$) (Positive vs. Inhibitory edge).
- **Parameters**: 34,514 trainable parameters.
- **Recurrent Depth**: $T = 4$ unrolled iterations during proposal generation.
- **Input**: Deterministic hashed entity representations (or frozen text embeddings).
- **Output**: Ranked candidate hypotheses $H = (u \xrightarrow{pol} v)$ with prior confidence $p \in [0, 1]$.

### 2.2. Hypothesis Ledger & Epistemic Lifecycle
Every proposed edge is registered as a `CausalHypothesisRecord`:
- **States**:
  - `HYPOTHESIZED`: Proposed by GNN; awaiting observational/causal evidence.
  - `CAUSALLY_SUPPORTED`: Passed causal gate; promoted to operational symbolic rule.
  - `REJECTED`: Falsified by intervention or proven confounded.
  - `CONTRADICTED`: Deduced a belief that contradicted ground-truth direct observation.
  - `UNRESOLVED`: Candidate explanation competing with alternative hypotheses.
- **Identifiability States**:
  - `IDENTIFIABLE`: Disambiguated by intervention.
  - `CONFOUNDED`: Explaining away via observed common cause $Z$.
  - `MARKOV_EQUIVALENT`: Observational equivalence class; requires interventional perturbation.
  - `UNIDENTIFIABLE`: Latent confounding or unobservable feedback.

### 2.3. Statistical / Causal Gate (System G)
- **Discrete Mutual Information**:
  $$I(X; Y) = \sum_{x, y} P(x, y) \log_2 \frac{P(x, y)}{P(x) P(y)}$$
- **Conditional Mutual Information (CMI)**:
  $$I(X; Y \mid Z) = \sum_{x, y, z} P(x, y, z) \log_2 \frac{P(x, y \mid z)}{P(x \mid z) P(y \mid z)}$$
- **Confounder Test**: $X$ and $Y$ are declared confounded by $Z$ if $I(X; Y) > \epsilon_{indep}$ and $I(X; Y \mid Z) \le \epsilon_{indep}$.
- **Interventional Invariance**: Under $do(X = 1)$, $Y$ must transition to its expected polarity. If $P(Y \mid do(X)) \neq P(Y)$, causal edge is supported. Any counterexample immediately triggers rejection.

### 2.4. Incremental Belnap Reasoner
- **Semantics**: Belnap 4-valued bilattice $\mathcal{B}_4 = \{\text{UNKNOWN}, \text{TRUE}, \text{FALSE}, \text{CONFLICT}\}$.
- **Operations**:
  - Knowledge join ($\oplus$): Accumulates independent sources. $\text{TRUE} \oplus \text{FALSE} = \text{CONFLICT}$.
  - Logical negation ($\neg$): $\neg \text{TRUE} = \text{FALSE}$, $\neg \text{FALSE} = \text{TRUE}$, $\neg \text{UNKNOWN} = \text{UNKNOWN}$, $\neg \text{CONFLICT} = \text{CONFLICT}$.
- **Closure**: Forward chaining to monotone fixed point in $O(|V| + |E|)$ time.

### 2.5. Value-of-Information (VOI) Planner
- **Branch Simulation**: For candidate $H$, simulates two hypothetically complete world branches:
  1. $W^+ = W \cup \{H \to \text{TRUE}\}$
  2. $W^- = W \cup \{H \to \text{FALSE}\}$
- **Expected Information Gain (EIG)**:
  $$\text{EIG}(H) = p(H) \cdot \Delta \text{Beliefs}(W^+) + (1 - p(H)) \cdot \Delta \text{Beliefs}(W^-)$$
  where $\Delta \text{Beliefs}$ is the count of variables transitioning from UNKNOWN to resolved beliefs.
- **Cost-Weighted Utility**:
  $$\text{Utility}(a) = \frac{\text{ExpectedVOI}(a)}{\text{Cost}(a)} + \beta \cdot \mathbb{I}(a = \text{observe})$$

---

## 3. Frozen Hyperparameters Table

| Hyperparameter Category | Parameter Name | Frozen Value | Justification |
| :--- | :--- | :--- | :--- |
| **Model Dimensions** | Hidden Dimension $D$ | `64` | Balances expressiveness and memory footprint |
| **Model Dimensions** | Recurrent Depth $T$ | `4` | Enables multi-hop context propagation up to 4 hops |
| **Model Dimensions** | Total Parameters | `34,514` | Frozen System E recurrent weights |
| **Proposal Head** | Candidate Threshold $\tau$ | `0.40` | Generates top-K candidates without flooding ledger |
| **Proposal Head** | Max Proposals / Step | `15` | Bounds per-step hypothesis pool expansion |
| **Statistical Gate** | Independence Threshold $\epsilon_{indep}$ | `0.02` bits | Classical conditional independence cutoff |
| **Statistical Gate** | Min History for CMI $N_{min}$ | `10` samples | Ensures sample support for 3-way contingency tables |
| **Statistical Gate** | Collider Test Cutoff | `0.03` bits | Required divergence for V-structure detection |
| **Action Costs** | Observe Variable Cost | `1` | Cheap non-invasive sensory telemetry |
| **Action Costs** | Repeat Observation Cost | `3` | Majority-vote noise suppression (3 samples) |
| **Action Costs** | Query Relation Cost | `2` | Observational correlation / joint frequency draw |
| **Action Costs** | Intervene Cost | `5` | Active perturbation / perturbation overhead |
| **Planning & VOI** | Exploration Bonus $\beta$ | `0.10` | Mild tie-breaker favoring cheap observations |
| **Planning & VOI** | Stop VOI Threshold | `0.01` | Halts search when expected information gain vanishes |
| **Belief Revision** | Max Iterations to Fixed Point | `16` | Guaranteed convergence on finite graphs |

---

## 4. Invariant Operational Policies

1. **Strict Public Separation**: Agents interact with `HiddenWorld` strictly via public methods (`observe`, `repeat_observation`, `query_relation`, `intervene`). No access to private SCM fields.
2. **Deterministic Evidence Priority**: Direct observations and interventions take absolute precedence over derived beliefs.
3. **Surprise-Driven Purge**: When an observation contradicts a derived belief (`MODEL_MISMATCH`), the culprit rule and its parent hypothesis are purged, and symbolic closure is recomputed immediately.
4. **No Test-Time Fine-Tuning**: No model weights, decision thresholds, or heuristics are modified between evaluation suites.

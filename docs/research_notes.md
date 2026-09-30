# Research Notes: Contrastive + Recurrent Lattice Deduction

## 1. Executive Summary & Research Question

**Hypothesis:**
> Can semantic contrastive state/candidate representations combined with recurrent lattice-style deduction learn a more general process of iterative hypothesis elimination than a contrastive ranker alone?

This research prototype investigates the intersection of two modern paradigms:
1. **Contrastive Language Models (CLM)** (Contrastive-LM / Stanford / NVIDIA, Sept 2026): Fast, non-generative, System-1 decision models that independently embed states and candidate actions using frozen LLM backbones and lightweight projection heads, scored via dot-product similarity.
2. **Lattice Deduction Transformers (LDT)** (Davis, Haller, Alfarano, Santolucito, arXiv:2605.08605, NeurIPS 2026): Small recurrent transformers that emulate formal constraint solvers by projecting latent states through a bounded mathematical lattice between iterations, enforcing monotonic refinement and sound uncertainty/contradiction representation.

The central goal is **generalization**: testing whether a model learns the abstract, domain-invariant reasoning procedure of maintaining a candidate set, processing successive pieces of evidence, monotonically eliminating incompatible hypotheses, and preserving uncertainty under ambiguity—rather than relying on shallow semantic memorization.

---

## 2. Analysis of Existing Work

### 2.1 Contrastive Language Models (CLM)

* **Origins & Architecture:**
  - Designed as a fast "System 1" alternative to autoregressive LLM decoding for discrete choice, tool invocation, and decision-making.
  - Architecture: A frozen foundation model backbone (e.g., Qwen3-8B in CLM-v0.1; or smaller Qwen/MiniLM variants for local efficiency) acts as an encoder.
  - Dual Projection Heads: Two lightweight Multi-Layer Perceptron (MLP) heads ($~20$M params in the 8B model):
    - State Projector: $f_s(S) \in \mathbb{R}^d$
    - Action/Candidate Projector: $f_a(H) \in \mathbb{R}^d$
  - Scoring: Pairwise compatibility score via scaled dot product:
    $$s(S, H_i) = \frac{\langle f_s(S), f_a(H_i) \rangle}{\tau \sqrt{d}}$$
  - Softmax or sigmoid over scores yields choice probabilities.

* **Key Strengths:**
  - **Disaggregated Candidate Caching:** Candidates $H_1, \dots, H_K$ can be pre-computed and stored as static vectors. At inference time, only the dynamic state $S$ must be encoded.
  - **Runtime Open-Vocabulary Hypotheses:** Candidates are not bound to a fixed categorical vocabulary; any arbitrary natural language proposition can be scored.
  - **Sub-millisecond Latency:** Dot-product scoring is fast and easily scaled to thousands of candidates.

* **Critical Limitations:**
  - **Isolated Pointwise Scoring:** The score for candidate $H_i$ depends strictly on $f_s(S)$ and $f_a(H_i)$. Candidates cannot interact with one another (no candidate-to-candidate cross-talk or joint exclusion reasoning).
  - **No Multi-step Recurrence:** All reasoning is performed in a single forward pass.
  - **Absence of Lattice Semantics:** Has no structural notion of monotonic elimination, partial state constraints, or formal contradiction ($\bot$). Thresholding probabilities to determine viability lacks structural guarantees.

---

### 2.2 Lattice Deduction Transformers (LDT)

* **Origins & Architecture:**
  - Designed to bridge neural architectures with abstract interpretation and formal constraint solving (Davis et al., NeurIPS 2026).
  - Evaluated on challenging discrete reasoning tasks: Sudoku-Extreme, Snowflake Sudoku, and 30x30 Maze-Hard.
  - Core mechanism: A small looped (recurrent) transformer $F_\theta$ with weight tying across $T$ iterations.
  - Between forward passes, the latent state is projected into an explicit **information lattice** $(\mathcal{L}, \sqsubseteq, \sqcap, \sqcup)$:
    - Top ($\top$): Unconstrained state / all possibilities open.
    - Intermediate elements: Partial candidate subsets remaining viable.
    - Singleton elements: Unique deterministic solution.
    - Bottom ($\bot$): Inconsistency / contradiction / empty candidate set.

* **Monotonic Refinement:**
  - Deduction in constraint satisfaction is monotonic: new information eliminates candidates but never re-introduces previously refuted candidates:
    $$L^{(t+1)} \sqsubseteq L^{(t)}$$
  - In terms of candidate viability probabilities $v_i \in [0, 1]$:
    $$v_i^{(t+1)} \le v_i^{(t)}$$
  - The model is trained on-policy using step-by-step supervision from domain-agnostic abstract-interpretation approximations.

* **Key Strengths:**
  - **Empirical Soundness:** The model either converges to a correct singleton, maintains sound ambiguity (abstaining when evidence is insufficient), or reports contradiction ($\bot$).
  - **Parameter Efficiency:** An 800K parameter LDT outperforms frontier LLMs (which score 0% on Sudoku-Extreme) because recurrence allows deep reasoning without scaling parameter count.
  - **Generalization Across Depth:** Can "think longer" at test time by running more recurrent steps than observed in training.

* **Critical Limitations:**
  - **Fixed Discrete Grids:** LDT was formulated for fixed coordinate tokens (e.g. 81 cells in Sudoku with 9 values each, or grid cells in a maze). It does not natively accept open-ended, runtime-defined textual natural language hypotheses.

---

## 3. The Proposed Architecture: Contrastive + Recurrent Lattice Deduction

We introduce **ContrastiveLatticeReasoner**, unifying the open-ended semantic candidate representations of CLM with the recurrent monotonic lattice refinement of LDT.

```
                  ┌──────────────────────────────┐
                  │ State S (Problem + Evidence) │
                  └──────────────┬───────────────┘
                                 │
                   Frozen Semantic Backbone (Qwen/MiniLM)
                                 │
                   ┌─────────────┴─────────────┐
                   ▼                           ▼
        State Embedding (s)         Candidate Embeddings {h_i}
                   │                           │
         State Projector W_s         Candidate Projector W_c
                   │                           │
                   └─────────────┬─────────────┘
                                 ▼
                     Contrastive Initialization
                    z_i^(0) = <s_proj, h_i_proj>
                                 │
                   Initial Viability State: v_i^(0) = sigmoid(z_i^(0))
                                 │
                     ┌───────────┴───────────┐
                     │                       │
                     ▼                       │
    ┌─────────────────────────────────┐      │
    │  Recurrent Deduction Loop (t=1..T)│◄─────┘ (Lattice Feedback)
    │                                 │
    │  1. Candidate Interaction       │
    │     Self-Attention over {c_i^(t)}│
    │     Cross-Attention with State s │
    │                                 │
    │  2. Lattice Projection Head     │
    │     raw update delta_i^(t)      │
    │                                 │
    │  3. Differentiable Monotonicity │
    │     v_i^(t) = v_i^(t-1) * sig(.) │
    │     (guarantees v^(t) <= v^(t-1))│
    └────────────────┬────────────────┘
                     │
         Final Viability Vector v^(T) & Contradiction Head
                     │
       ┌─────────────┼─────────────┐
       ▼             ▼             ▼
 [Singleton]   [Uncertainty] [Contradiction]
 (1 viable)    (>1 viable)   (0 viable / bot)
```

### 3.1 Mathematical Specification

1. **Semantic Encoding (CLM Stage):**
   Given textual state $S$ and dynamic candidates $H_1, \dots, H_K$:
   $$\mathbf{e}_s = \text{Backbone}(S), \quad \mathbf{e}_{h,i} = \text{Backbone}(H_i)$$
   Using trainable projections:
   $$\mathbf{s} = \text{LayerNorm}(W_s \mathbf{e}_s), \quad \mathbf{h}_i = \text{LayerNorm}(W_h \mathbf{e}_{h,i})$$
   Initial contrastive compatibility logits:
   $$z_i^{(0)} = \frac{\mathbf{s}^\top \mathbf{h}_i}{\sqrt{d}}$$
   Initial lattice state:
   $$v_i^{(0)} = \sigma(z_i^{(0)}) \in [0, 1]$$

2. **Candidate Representation & Recurrence:**
   Each candidate maintains a latent state initialized by combining its semantic embedding, state context, and initial viability:
   $$\mathbf{c}_i^{(0)} = W_{init} [\mathbf{h}_i \,\|\, \mathbf{s} \,\|\, v_i^{(0)}]$$
   For recurrent deduction steps $t = 1, \dots, T$:
   $$\mathbf{C}^{(t)} = \text{SharedTransformerBlock}(\mathbf{C}^{(t-1)}, \text{context}=\mathbf{s})$$
   where $\mathbf{C}^{(t)} = [\mathbf{c}_1^{(t)}, \dots, \mathbf{c}_K^{(t)}]$. The transformer block includes candidate-to-candidate self-attention and cross-attention into the global state representation.

3. **Lattice Projection & Monotonic Refinement (LDT Stage):**
   The deduction head predicts an update logit $\alpha_i^{(t)} = W_{update} \mathbf{c}_i^{(t)}$.
   Under **monotonic refinement** (`monotonic_refinement=True`):
   $$v_i^{(t)} = v_i^{(t-1)} \cdot \sigma(\alpha_i^{(t)})$$
   Because $\sigma(\cdot) \in (0, 1)$, this strictly enforces:
   $$v_i^{(t)} \le v_i^{(t-1)}$$
   reflecting the mathematical lattice property: once a hypothesis is falsified by evidence ($v_i \to 0$), it cannot be resurrected in subsequent deduction steps.
   Under non-monotonic mode (`monotonic_refinement=False`):
   $$v_i^{(t)} = \sigma(\alpha_i^{(t)})$$

4. **Contradiction State ($\bot$):**
   A dedicated contradiction score $p_\bot^{(t)} = \sigma(W_\bot \text{Pool}(\mathbf{C}^{(t)}))$ is computed, and compared with the aggregate lattice state:
   $$\text{LatticeContradiction} \iff \max_{i} v_i^{(t)} < \tau_{elim}$$

---

## 4. Reused vs. Novel Components

| Component | Source / Ancestry | Our Design / Innovation | Status |
| :--- | :--- | :--- | :--- |
| **Frozen LLM Backbone** | CLM | Retained for open-vocabulary linguistic encoding; cached mode supported. | Established |
| **Dual Projection Heads** | CLM | Retained for fast state/candidate alignment. | Established |
| **Dot-Product Compatibility** | CLM | Reused as the initialization step $t=0$ for the lattice. | Established |
| **Looped Recurrent Block** | LDT | Generalized from grid tokens to variable-length textual candidate sets. | Adapted |
| **Lattice Information State** | LDT | Generalized from cell-value constraint sets to continuous candidate viability vectors. | Adapted |
| **Monotonic Refinement** | LDT | Formulated as a differentiable product $v_i^{(t)} = v_i^{(t-1)} \cdot \sigma(\cdot)$ over semantic embeddings. | **Novel** |
| **Multi-Domain Abstract Engine** | Classical AI / Logic | Procedural benchmark with shared latent logical graph across 4 domains. | **Novel** |
| **Trajectory Supervision** | LDT + CLM | Step-by-step intermediate supervision across multi-step evidence trajectories. | **Novel** |
| **Candidate Invariance** | Self-Attention | Permutation-invariant reasoning over arbitrary candidate orders and set sizes. | Established |

---

## 5. Baselines for Rigorous Ablation

To isolate whether any observed gains stem from contrastive embeddings, candidate interactions, recurrence, or the lattice formulation, we implement four controlled models:

1. **`ContrastiveRanker` (CLM Baseline):**
   - Independent state and candidate projections; dot-product scoring; no candidate-to-candidate interaction; no recurrence.
2. **`CandidateInteractionModel` (Interaction Baseline):**
   - Candidate embeddings pass through a small Transformer block with self-attention; single step; no recurrence.
3. **`RecurrentReasoner` (Recurrence Baseline):**
   - Candidate embeddings pass through $T$ recurrent iterations with tied weights; unconstrained viability updates (no monotonic lattice projection).
4. **`ContrastiveLatticeReasoner` (Proposed Model):**
   - Contrastive initialization + candidate interaction + recurrent deduction + explicit lattice viability state + configurable monotonic refinement.

---

## 6. Hypotheses & Experimental Predictions

1. **In-Distribution (ID):** All models with sufficient capacity will achieve reasonable accuracy on ID samples.
2. **Reasoning Depth (OOD-2):** As reasoning depth increases ($t \ge 5$), the static `ContrastiveRanker` will degrade sharply, while recurrent architectures (especially `ContrastiveLatticeReasoner`) will retain higher precision by iteratively pruning candidates.
3. **Candidate Count Scaling (OOD-3):** With large candidate sets ($K \ge 16$), pointwise contrastive ranking suffers from distractor interference; recurrent candidate interaction and monotonic elimination should better preserve precision.
4. **Held-Out Domain Transfer (OOD-5):** If the model learns the structural deduction operator rather than surface keywords, `ContrastiveLatticeReasoner` should transfer to an unseen domain (e.g. data pipelines) significantly better than the baseline ranker.
5. **Thinking Longer at Inference:** Running $T_{test} > T_{train}$ recurrent steps will improve or maintain performance on deep problems for the monotonic lattice model, whereas unconstrained recurrent models may experience drift or instability.

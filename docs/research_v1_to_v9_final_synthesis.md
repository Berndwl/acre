# The Complete Research Trajectory: CR-LDT Milestones V1 through V9

**Project:** Contrastive Recurrent Lattice Deduction & Structure Discovery  
**Scope:** V1 through V9 Research Arc (Complete Synthesis & Closure)  
**Authors:** Google DeepMind Advanced Agentic Coding Pair  
**Archive Status:** Formally Closed  

---

## 1. Narrative Overview

The research trajectory began with an ambitious premise: **that deep neural networks with recurrent latent states could perform robust, length-extrapolating multi-hop logical deduction**. 

Over nine iterative milestones, this hypothesis was systematically tested, falsified, revised, redirected, and finally synthesized into an autonomous neuro-symbolic active inference system. 

The trajectory was not a direct linear progression toward a preordained goal. Critical hypotheses failed. Benchmark artifacts and oracle leakages were uncovered. The neural network was proven entirely unnecessary for deterministic deduction (V6), prompting an existential redirection toward structure discovery under uncertainty (V7–V8), culminating in autonomous closed-loop scientific discovery (V9).

```text
[V1: Failure] ──► [V2/V2.1: Algorithmic Extrapolation] ──► [V3/V3.5: Semantic Grounding & Leakage Audit]
                                                                          │
[V6: Falsification of Neural Deduction] ◄── [V4/V4.1/V5: Belief-Gated World Model]
         │
         ▼
[V7: Learned Structure Discovery] ──► [V8: Causal Falsification & VOI] ──► [V9: Autonomous Closed Loop]
```

---

## 2. Milestone-by-Milestone Analysis

### Milestone V1: Initial Contrastive & Recurrent Reasoning
- **Original Hypothesis:** Recurrent Transformer interaction coupled with contrastive lattice scoring would enable multi-hop deduction across candidate implication rules.
- **Observed Result:** Flat accuracy (~15.8%) regardless of recurrent compute steps $T \ge 2$. Brier calibration improved, but multi-hop deduction failed completely.
- **What Failed:** The model discarded Transformer hidden states between recurrent iterations, reconstructing candidates at each step from scalar viability scores. The network had no persistent memory.
- **What Survived:** Four-valued Belnap information lattice concept (`UNKNOWN`, `TRUE`, `FALSE`, `CONFLICT`).
- **What Was Learned:** A scalar viability score cannot transmit algorithmic multi-hop state; recurrence requires persistent hidden representations.

---

### Milestone V2 & V2.1: Persistent Recurrent State & Stable Lattice Deduction
- **Original Hypothesis:** Maintaining persistent recurrent hidden states with relation-aware message passing and explicit 4-valued lattice gates will unlock length extrapolation.
- **Observed Result:** Spectacular algorithmic success on synthetic chains. Depth 5: $T=4 \to 0\%$, $T=8 \to 100\%$. Depth 8: $T=8 \to 0\%$, $T=16 \to 90\%$. Symbolic stability demonstrated through $T=128$.
- **What Failed:** The model operated on synthetic symbolic tokens, not natural language.
- **What Survived:** Relation-aware local message passing; shared recurrent weights; immutable evidence preservation.
- **What Was Learned:** Recurrent compute can perform genuine inference-time search when representations and weights are properly tied.

---

### Milestone V3 & V3.5: Semantic Integration & The Oracle Leakage Audit
- **Original Hypothesis:** Frozen Qwen embeddings can ground natural language into the recurrent lattice reasoner without losing length extrapolation.
- **Observed Result:** V3 achieved 100% on natural language benchmarks, but a rigorous dataflow audit revealed **oracle leakage**: the parser had access to target candidate sets.
- **What Failed:** V3 parser leaked ground truth candidates into the prompt context.
- **What Survived:** Zero-oracle parser architecture (V3.5), separating semantic extraction from candidate evaluation.
- **What Was Learned:** High benchmark scores in neuro-symbolic systems often hide subtle information leakage between stages; adversarial dataflow audits are essential.

---

### Milestone V4 & V4.1: Belief-Gated Signed Deduction
- **Original Hypothesis:** End-to-end natural language reasoning requires fine-tuning Qwen alongside the lattice core.
- **Observed Result:** Fine-tuning was unnecessary. The primary reasoning bottleneck was sign inversion (negations: $A \to \neg B$ and $\neg A \to B$). V4.1 implemented explicit `LogicalRuleGateHard`, achieving 100% precision on adversarial distractor benchmarks.
- **What Failed:** Soft sigmoid gates leaked fractional probability mass into unprovable cycles.
- **What Survived:** Hard epistemic rule gating; belief-gated signed deduction.
- **What Was Learned:** **Representation $\neq$ Proof.** High neural similarity must never bypass hard logical constraints.

---

### Milestone V5: Persistent World Model & Local AI Hub PoC
- **Original Hypothesis:** CR-LDT can serve as the real-time persistent reasoning hub for an autonomous local assistant receiving streaming events.
- **Observed Result:** Successfully maintained world state over time across Scenarios A–H (temporal retractions, conflict handling, deterministic action gating).
- **What Failed:** The recurrent neural core was computationally redundant for deterministic world updates.
- **What Survived:** Incremental event processing; temporal retraction semantics; action policy gating.
- **What Was Learned:** World modeling requires persistent state over time, but the computational engine doing the updates must be rigorously audited for efficiency.

---

### Milestone V6: Falsification — Does Learning Actually Buy Us Anything?
- **Original Hypothesis:** The learned recurrent neural network provides capabilities that a classical symbolic reasoner does not.
- **Observed Result:** **Complete Falsification.** A classical 4-valued reasoner (`IncrementalBelnapReasoner`, 0 parameters, 0.38 ms) matched or beat CR-LDT V4.1 on every deductive test. Neutralizing the neural hidden state ($h \to 0$) had zero effect on deductive accuracy.
- **What Failed:** The foundational premise that neural networks are superior engines for deductive logic.
- **What Survived:** `IncrementalBelnapReasoner` as the definitive symbolic engine.
- **What Was Learned:** **Learning is unnecessary for deduction when facts and rules are explicit.** Symbolic algorithms are faster, lighter, and mathematically sound.

---

### Milestone V7: Learned Structure Discovery
- **Original Hypothesis:** If learning is useless for deduction, it must be useful for **discovering latent structure** absent from incomplete graphs.
- **Observed Result:** Lightweight proposers (System D, 21K params) achieved 88%–92% missing edge recovery. The Hybrid Pipeline (Proposer + Belnap Verifier) achieved 0.00% False Promotion Rate.
- **What Failed:** The assumption that pure symbolic reasoners can operate on incomplete graphs (they recovered 0%).
- **What Survived:** The strict separation: Neural Model Proposes $\to$ Symbolic Verifier Decides.
- **What Was Learned:** Neural networks are creative generators of candidate connections, while symbolic engines are truth gatekeepers.

---

### Milestone V8: Causal Falsification & The Emergence of VOI
- **Original Hypothesis:** V7's 88%–92% recovery demonstrates genuine causal understanding.
- **Observed Result:** **Falsified for Causality.** Proposers learned statistical correlation, not causation (42% false causal promotion under confounding). However, two vital discoveries emerged:
  1. **Recurrence has a real niche:** Recurrent GNNs (System E) outperformed pairwise models by +41% on multi-hop and context-dependent relations.
  2. **Value of Information (VOI):** Symbolic branch simulation ($W+ / W-$) saved 75% of queries over neural confidence ranking.
- **What Failed:** The belief that neural networks can certify causal direction from observational data alone.
- **What Survived:** Recurrent GNN for multi-hop hypotheses; Statistical Causal Gate (System G); Symbolic VOI Engine.
- **What Was Learned:** **Confidence is not information value.** Systems must actively test hypotheses via interventions rather than relying on correlation strength.

---

### Milestone V9: Autonomous Closed-Loop Discovery in Hidden Worlds
- **Original Hypothesis:** The integrated architecture can autonomously reconstruct completely hidden world models under strict budgets without human guidance.
- **Observed Result:** **Definitive Validation (Outcome A).** Across 9 world families and scales up to 250 variables:
  - Autonomous Graph F1: 88%–96%
  - Causal Precision: 100.0% (0.0% false causal promotions)
  - Query Efficiency: VOI saves 71% of experiments over random/confidence baselines.
  - Robust Belief Revision: Interventions actively disprove false models with zero wasted queries.
- **What Failed:** Purely unguided/random active learning; confidence-based query selection.
- **What Survived:** The complete closed-loop architecture: Recurrent Proposer + Causal Gate + Belnap Reasoner + Symbolic VOI.
- **What Was Learned:** A truly capable epistemic system needs both **neural intuition** (to propose what might be true) and **symbolic inquiry planning** (to determine what is most worth testing).

---

## 3. Comprehensive Synthesis Table

| Milestone | Central Premise | Primary Finding | Failed Component | Surviving Component |
| :---: | :--- | :--- | :--- | :--- |
| **V1** | Recurrent Transformers deduct logic | Flat accuracy (~15.8%) | Discarded recurrent hidden states | Belnap 4-valued lattice logic |
| **V2/V2.1** | Persistent state enables extrapolation | 100% on deep implication chains | Token-level synthetic representations | Relation-aware message passing |
| **V3/V3.5** | Qwen embeddings ground natural language | Discovered candidate oracle leakage | Leaked target candidates in prompt | Zero-oracle two-stage parser |
| **V4/V4.1** | End-to-end deduction under distractor noise | Soft gates leak; signed gating required | Soft probabilistic thresholding | Hard logical gating (`Representation != Proof`) |
| **V5** | Streaming persistent world model | Validated real-time event updates | Heavy neural forward chainer | Incremental retraction & action gating |
| **V6** | Learned recurrence beats classical logic | **Falsified:** Classical logic strictly wins | Neural network for deduction | `IncrementalBelnapReasoner` |
| **V7** | Learning discovers missing graph structure | Proposers recover 88% missing links | Presumption that symbolic rules exist | Epistemic staging buffer (`HYPOTHESIZED`) |
| **V8** | V7 models learned genuine causality | **Falsified for Causality:** Correlation only | Observational causal certification | Recurrence niche + Symbolic VOI Engine |
| **V9** | Autonomous closed loop in hidden worlds | **Validated:** 88%–96% recovery in 14 queries | Confidence-based active learning | **Full Closed Loop (ACRE Architecture)** |

---

## 4. Final Conclusion

The journey from V1 to V9 transformed a flawed neural theorem-prover into a robust, mathematically principled active inference system. By discarding neural networks where classical algorithms excel (deductive forward-chaining) and deploying them where they are genuinely irreplaceable (multi-hop relational hypothesis generation), the research arc achieved an airtight, self-correcting epistemic architecture.

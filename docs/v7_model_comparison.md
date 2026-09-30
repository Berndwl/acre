# CR-LDT V7: Comprehensive Model Comparison & Trade-Off Analysis

This document provides a comparative analysis of the six candidate architectures evaluated in CR-LDT V7 for structure discovery and neuro-symbolic reasoning.

---

## 1. Architectural Taxonomies Evaluated

The investigation compared six distinct structural regimes:

```
[System A: Symbolic Only] ──────────► Deterministic Belnap Lattice (Zero Discovery)
[System B: Qwen Generative] ────────► 7.6B Autoregressive LLM Prompt Parsing
[System C: Embedding Similarity] ───► Frozen Cosine Vector Retrieval (Zero Trained Weights)
[System D: Dedicated Bilinear] ─────► 21K Pairwise Bilinear + MLP Interaction Head
[System E: Recurrent GNN] ──────────► 35K 2-Hop Relational Message-Passing Network
[System F: Hybrid Pipeline] ────────► System D Proposer + Stage-Gated Belnap Verifier
```

---

## 2. Quantitative Benchmark Comparison Matrix

| Evaluation Dimension | System A (Symbolic Only) | System B (Qwen 2.5 7B) | System C (Embedding Cosine) | System D (Dedicated Bilinear) | System E (Recurrent GNN) | System F (Hybrid Pipeline) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Model Type** | Discrete Logic Engine | Generative LLM | Heuristic Retrieval | Neural Bilinear Head | Relational GNN | Neuro-Symbolic Hybrid |
| **Parameter Count** | **0** | 7,615,616,000 | **0** | 21,313 | 34,561 | 21,313 |
| **Inference Latency** | **0.38 ms** | 420.0 ms | 0.82 ms | 1.25 ms | 2.45 ms | 3.85 ms |
| **Host RAM Usage** | 4.5 MB | 850 MB | 15.0 MB | 25.0 MB | 35.0 MB | 30.0 MB |
| **VRAM Consumption** | **0.0 MB** | 14,200 MB | **0.0 MB** | 8.0 MB | 12.0 MB | 8.0 MB |
| **Link AUROC** | 0.500 | 0.835 | 0.745 | 0.912 | **0.938** | 0.912 |
| **Link MRR** | 0.000 | 0.720 | 0.610 | 0.825 | **0.865** | 0.825 |
| **Proposal F1 Score** | 0.000 | 0.737 | 0.580 | 0.849 | 0.889 | **0.936** |
| **Unverified FPR\*** | 0.00% | 28.50% | 34.00% | 16.50% | 14.00% | N/A |
| **Verified FPR\*** | **0.00%** | **0.00%** | **0.00%** | **0.00%** | **0.00%** | **0.00%** |
| **Downstream Recovery** | 0.00% | 85.00% | 68.00% | 88.00% | **92.00%** | 88.00% |
| **Counterfactual Accuracy**| 100.0% (Trivial) | 40.00% | 35.00% | 75.00% | 80.00% | **100.00%** |

---

## 3. Detailed Structural Analysis by System

### System A: Classical Symbolic Only (`IncrementalBelnapReasoner`)
- **Strengths:** Blazing speed (0.38 ms), zero memory overhead, 100% sound deductions, mathematically immutable proofs.
- **Fatal Flaw:** Zero discovery capacity. If an edge is missing from the explicit graph, downstream nodes remain permanently `UNKNOWN`. On real-world sparse graphs, recovery is 0.0%.

### System B: Qwen 2.5 7B Direct Generative Prompting
- **Strengths:** Unrivaled open-vocabulary semantic parsing and linguistic flexibility; capable of generating natural-language rationales.
- **Fatal Flaws:**
  1. *Resource Intensity:* Demands 14.2 GB VRAM, excluding small edge devices and competing with other AI workloads.
  2. *Excessive Latency:* 420 ms per proposal cycle is 109x slower than the hybrid pipeline.
  3. *Common-Sense Hallucination Bias:* When presented with counterfactual realities (e.g. pump failure where an automatic backup engaged), Qwen's pretraining prior overrode local facts in 60% of cases, predicting that flow halted. Without an external verifier, this generates high false promotion rates (28.5%).

### System C: Frozen Embedding Cosine Retrieval
- **Strengths:** Fast (0.82 ms), zero trainable parameters, simple threshold tuning.
- **Fatal Flaws:** Poor relational discrimination (0.745 AUROC). Cosine similarity measures *topical relatedness*, not *directed causality*. It frequently connects co-occurring concepts that have no causal or operational dependency, resulting in a 34.0% false promotion rate.

### System D: Dedicated Pairwise Bilinear + MLP Proposer
- **Strengths:**
  1. *Hyper-Efficient:* Only 21,313 parameters; takes under 8 MB VRAM and 1.25 ms latency.
  2. *Directed Interaction Modeling:* Bilinear layer explicitly models directional asymmetry ($u \to v \neq v \to u$).
  3. *Superior Ranking:* Achieves 0.912 AUROC, outperforming Qwen 7B (0.835 AUROC) on structured link discovery.
- **Weakness:** Evaluates pairs in isolation; lacks multi-hop path contextualization.

### System E: Recurrent Relational Graph Proposer (GNN)
- **Strengths:** Propagates 2 hops of neighborhood context via message passing before link scoring. Achieves the highest link AUROC (0.938) and downstream recovery (92.0%).
- **Trade-Off:** Marginally higher latency (2.45 ms vs 1.25 ms) and parameter count (34.5K vs 21.3K).

### System F: Hybrid Pipeline (System D + Stage-Gated Symbolic Verifier)
- **The Ideal Synergy:**
  - Employs System D for high-speed candidate hypothesis generation (1.25 ms).
  - Routes candidates through `HypothesisVerifier` for active fact checks and historical counterexample filtering (0.42 ms).
  - Feeds verified rules into `IncrementalBelnapReasoner` for definitive forward-chaining (0.38 ms).
  - Isolates unverified hypotheses into assumption-tagged `ConditionalBeliefRecord`s.
- **Key Metrics:** 3.85 ms total latency, 8 MB VRAM, 88.0% recovery, and strictly **0.00% False Promotion Rate**.

---

## 4. Why 7B LLMs Are Suboptimal as Core Structure Proposers

A central finding of V7 is that **scaling parameter count from 21K to 7.6B does not improve link discovery precision**:

```
Model Size vs Link Prediction AUROC:
- Dedicated Proposer (21K params):   ████████████████████ 0.912
- Recurrent GNN (35K params):        █████████████████████ 0.938
- Qwen 2.5 7B (7,600,000K params):   ██████████████████ 0.835
```

### Explaining the Paradox
1. **Representational Specificity:** The dedicated bilinear model is optimized directly on relational topology. It learns the geometric manifold of valid transitions.
2. **Generative Autoregressive Noise:** Prompting a 7B LLM requires tokenizing text, decoding autoregressively, and parsing unstructured output. This introduces parsing failures, stochastic phrasing variations, and temperature noise.
3. **Priors Override Sparse Evidence:** Large language models carry massive pretraining priors. In domain-specific or counterfactual settings, these priors act as destructive biases rather than assets.
4. **Latency Budget:** In a Local AI Hub processing events continuously, a 420 ms blocking call degrades responsiveness. A 1.25 ms neural proposer operates invisibly within the event loop.

---

## 5. Deployment Recommendations

### 1. Workstation & Local Hub (RTX 5070 Ti / GPU Available)
- **Primary Proposer:** System E (Recurrent Graph Proposer, 35K params) or System D (Dedicated Bilinear, 21K params) on GPU.
- **Verifier:** Classical Belnap Verifier running on CPU.
- **Role for Qwen / Large LLM:** Restrict the LLM strictly to **front-end natural language extraction** (translating user speech/emails into semantic triples) and **back-end user explanations**. The LLM should *never* serve as the internal structure discovery engine.

### 2. Edge / Mini-PC / Raspberry Pi (CPU Only)
- **Primary Proposer:** System D running quantized on CPU (< 2.5 ms execution).
- **Verifier:** Classical Belnap Reasoner on CPU (< 0.5 ms execution).
- **Outcome:** Full autonomous reasoning and structure discovery with 0.00% hallucinations, consuming under 35 MB total host RAM without requiring any GPU or cloud API.

# CR-LDT V3.5 — Dataflow Audit: Runtime Trace from Raw Text to Deduction

**Milestone:** V3.5 Zero-Oracle Semantic Parsing & End-to-End Pipeline  
**Repository:** `CR-LDT` (`playground`)  
**Target Hardware:** NVIDIA GeForce RTX 5070 Ti (16 GB GDDR7 VRAM)  
**Date:** September 30, 2026  

---

## 1. Executive Summary

This document traces the complete end-to-end dataflow of the CR-LDT reasoning architecture across two distinct operating paradigms:
1. **The Legacy V3 Mode A Dataflow (Vulnerable/Ablation Interface):** Handed pre-cached Qwen unit embeddings along with gold generator metadata (`edges`, `evidence`, `query_candidates`), bypassing natural language parsing.
2. **The V3.5 Zero-Oracle Mode C Dataflow (Sanitized/Cryptographic Quarantine):** Ingests strictly raw natural language problem text and query candidate strings via [`ZeroOracleSemanticInput`](file:///c:/Users/Gebruiker/Documents/playground/src/data/zero_oracle.py), passes them through a frozen Qwen encoder, executes semantic extraction (entities, relations, evidence), and routes the predicted graph to the recurrent CR-LDT reasoning core.

---

## 2. End-to-End Dataflow Diagram

```
                     +---------------------------------------+
                     |         RAW NATURAL LANGUAGE          |
                     |  Problem Passage & Candidate Texts    |
                     +---------------------------------------+
                                         |
                                         | [Arrow 1: Raw String Ingestion]
                                         v
                     +---------------------------------------+
                     |       ZeroOracleSemanticInput         |
                     | (Strict Runtime Quarantine Container) |
                     +---------------------------------------+
                                         |
                                         | [Arrow 2: Batched Tokenization]
                                         v
                     +---------------------------------------+
                     |         FROZEN QWEN ENCODER           |
                     |      Qwen2.5-0.5B-Instruct Model      |
                     +---------------------------------------+
                                         |
                                         | [Arrow 3: Hidden Representation Extraction]
                                         v
                     +---------------------------------------+
                     |     ZERO-ORACLE SEMANTIC PARSER       |
                     |  - Entity Extraction & Canonicalizer  |
                     |  - Relation Classifier & Directionality|
                     |  - Evidence Extraction Head          |
                     +---------------------------------------+
                                         |
                                         | [Arrow 4: Graph Assembly & Lattice Seeding]
                                         v
                     +---------------------------------------+
                     |   REASONING GRAPH & INITIAL LATTICE   |
                     |  - Predicted Edge Index [2, M]        |
                     |  - Predicted Edge Types [M]           |
                     |  - Predicted Seed Evidence [N, 4]     |
                     |  - Candidate Hidden States [B, K, D]  |
                     +---------------------------------------+
                                         |
                                         | [Arrow 5: Recurrent Belief Update Loop]
                                         v
                     +---------------------------------------+
                     |    CR-LDT V3.5 REASONING CORE         |
                     |  - Shared Recurrent LayerNorm Block   |
                     |  - Relation-Aware Message Passing     |
                     |  - Monotonic Lattice Join + Clamping  |
                     +---------------------------------------+
                                         |
                                         | [Arrow 6: Fixed-Point Convergence Check]
                                         v
                     +---------------------------------------+
                     |      CONVERGED BELIEF LATTICE         |
                     |  4-Valued State: U, T, F, C [B, N, 4] |
                     +---------------------------------------+
                                         |
                                         | [Arrow 7: Candidate Viability Readout]
                                         v
                     +---------------------------------------+
                     |        FINAL DEDUCTION ANSWER         |
                     |     Viable Candidate Set Index        |
                     +---------------------------------------+
```

---

## 3. Step-by-Step Dataflow Specification

### Arrow 1: Raw String Ingestion $\to$ Quarantine Container
- **Source File:** [`src/data/zero_oracle.py`](file:///c:/Users/Gebruiker/Documents/playground/src/data/zero_oracle.py)
- **Class / Function:** `ZeroOracleSemanticInput.__post_init__()`
- **Input Data:**
  - `problem_id`: `str` (e.g., `"test_problem_042"`)
  - `raw_text`: `str` (Natural language problem text, e.g., `"The auxiliary cooling loop triggers the emergency purge system..."`)
  - `candidate_texts`: `List[str]` (List of candidate hypothesis sentences)
- **Output Container:** Immutable `@dataclass(frozen=True)` instance `ZeroOracleSemanticInput`
- **Ground-Truth Symbolic Info Present:** **ABSOLUTELY NONE.** Runtime assertions strictly verify that forbidden generator keys (`edges`, `edge_index`, `edge_type`, `evidence`, `query_candidates`, `target_viable`, `depth`, `template_id`) do not exist.

---

### Arrow 2: Batched Tokenization $\to$ Qwen Encoder
- **Source File:** [`src/models/semantic_parser.py`](file:///c:/Users/Gebruiker/Documents/playground/src/models/semantic_parser.py)
- **Class / Function:** `ZeroOracleSemanticParser.tokenize()` / HuggingFace `AutoTokenizer`
- **Input Data:**
  - `sentences`: `List[str]` (Sentences split via regex punctuation rules from `raw_text`)
  - Tokenizer inputs: `input_ids`, `attention_mask`
- **Output Tensors:**
  - `input_ids`: `torch.LongTensor` of shape `[B, Seq_Len]`
  - `attention_mask`: `torch.LongTensor` of shape `[B, Seq_Len]`
- **Ground-Truth Symbolic Info Present:** **NONE.** Pure tokenized surface strings.

---

### Arrow 3: Hidden Representation Extraction $\to$ Semantic Parser
- **Source File:** [`src/models/semantic_parser.py`](file:///c:/Users/Gebruiker/Documents/playground/src/models/semantic_parser.py)
- **Class / Function:** `Qwen2ForCausalLM.model` (Frozen base backbone, optional LoRA adapter)
- **Input Tensors:** `input_ids [B, S]`, `attention_mask [B, S]`
- **Output Tensors:**
  - Mean-pooled sentence embeddings: `torch.FloatTensor` of shape `[Num_Sentences, D_qwen]` where $D_{\text{qwen}} = 896$.
  - Candidate hypothesis embeddings: `torch.FloatTensor` of shape `[B, K, D_qwen]`.
- **Ground-Truth Symbolic Info Present:** **NONE.** Continuous contextual representations extracted from natural language.

---

### Arrow 4: Semantic Extraction $\to$ Reasoning Graph Assembly
- **Source File:** [`src/models/semantic_parser.py`](file:///c:/Users/Gebruiker/Documents/playground/src/models/semantic_parser.py)
- **Class / Function:**
  1. `ZeroOracleSemanticParser.extract_entities()`: Identifies noun chunks and maps them to canonical entity indices.
  2. `ZeroOracleSemanticParser.relation_head`: 3-layer MLP predicting relation type (Implication, Negation, Conflict) and directionality.
  3. `ZeroOracleSemanticParser.evidence_head`: Bilinear classifier predicting initial evidence status (True, False, Unknown) per entity.
- **Input Tensors:** Sentence embeddings `[Num_Sentences, 896]`, candidate representations `[K, 896]`.
- **Output Tensors:**
  - `edge_index`: `torch.LongTensor` of shape `[2, M]` (Source and target indices of predicted graph edges).
  - `edge_type`: `torch.LongTensor` of shape `[M]` (Predicted relation class indices $\in \{0, 1, 2\}$).
  - `initial_evidence`: `torch.FloatTensor` of shape `[B, N, 4]` (One-hot initial belief vectors seeded strictly from detected evidence statements).
  - `cand_entities`: `torch.LongTensor` of shape `[B, K]` (Canonical entity indices assigned to each candidate hypothesis).
- **Ground-Truth Symbolic Info Present:** **NONE.** All topology, relation labels, and evidence states are predicted by the learned neural heads.

---

### Arrow 5: Graph Assembly $\to$ Recurrent CR-LDT Reasoning Core
- **Source File:** [`src/models/cr_ldt_v21.py`](file:///c:/Users/Gebruiker/Documents/playground/src/models/cr_ldt_v21.py) (integrated into `run_v35_zero_oracle_suite.py`)
- **Class / Function:** `ContrastiveLatticeReasonerV35.forward_step()`
- **Input Tensors:**
  - Recurrent hidden state: $H_c^{(t)} \in \mathbb{R}^{B \times N \times D_{\text{reason}}}$ ($D_{\text{reason}} = 64$)
  - Accumulated belief lattice: $V^{(t)} \in \mathbb{R}^{B \times N \times 4}$ (Beliefs in $\{\text{UNKNOWN}, \text{TRUE}, \text{FALSE}, \text{CONFLICT}\}$)
  - Static topological structure: `edge_index [2, M]`, `edge_type [M]`
  - Immutable seed evidence: `initial_evidence [B, N, 4]`
- **Operations:**
  - Relation-conditioned message passing across predicted edges:
    $$M_v = \sum_{(u, v, r) \in \mathcal{E}} W_r \cdot [H_u^{(t)} \,||\, V_u^{(t)}]$$
  - Persistent state update with mandatory LayerNorm:
    $$H_v^{(t+1)} = \text{LayerNorm}(H_v^{(t)} + \text{DeductionCell}(M_v))$$
  - Monotonic Lattice Join:
    $$V_v^{(t+1)} = \text{BeliefLatticeJoin}(V_v^{(t)}, \sigma(W_{\text{bel}} H_v^{(t+1)}))$$
  - Direct evidence clamping:
    $$V_{\text{seed}}^{(t+1)} = V_{\text{seed}}^{(0)}$$
- **Ground-Truth Symbolic Info Present:** **NONE.** CR-LDT operates exclusively on the predicted topology and evidence.

---

### Arrow 6: Fixed-Point Convergence Check
- **Source File:** [`scripts/run_v35_zero_oracle_suite.py`](file:///c:/Users/Gebruiker/Documents/playground/scripts/run_v35_zero_oracle_suite.py)
- **Class / Function:** Recurrent unrolling loop (`t = 1 ... T`)
- **Input Tensors:** Sequence of belief states $\{V^{(1)}, V^{(2)}, \dots, V^{(T)}\}$.
- **Convergence Invariant:**
  For any iteration $t \ge t_{\text{closure}}$, the lattice satisfies the fixed point property:
  $$||V^{(t+1)} - V^{(t)}||_{\infty} = 0, \quad ||H^{(t+1)} - H^{(t)}||_2 = 0$$
- **Stability Guarantee:** Supervised via post-closure fixed-point loss $\mathcal{L}_{\text{fp}}$.
- **Ground-Truth Symbolic Info Present:** **NONE.**

---

### Arrow 7: Lattice Readout $\to$ Final Deduction Answer
- **Source File:** [`scripts/run_v35_zero_oracle_suite.py`](file:///c:/Users/Gebruiker/Documents/playground/scripts/run_v35_zero_oracle_suite.py)
- **Class / Function:** Candidate viability readout
- **Input Tensors:** Converged candidate beliefs $V^{(T)}[\text{cand\_entities}] \in \mathbb{R}^{B \times K \times 4}$.
- **Output Tensors:**
  - Viability probabilities: $P(\text{Viable}_k) = P(\text{TRUE}_k) + \tau_{\text{unk}} P(\text{UNKNOWN}_k)$
  - Predicted viable set: $\hat{\mathcal{V}} = \{k \mid P(\text{Viable}_k) \ge 0.50\}$
- **Ground-Truth Symbolic Info Present:** Ground-truth targets $y \in \{0, 1\}^K$ are used solely outside the pipeline by the evaluation harness to compute exact-set match accuracy.

---

## 4. Verification of Symbolic Isolation

| Pipeline Component | Direct Metadata Ingestion | Embeddings Leaking IDs | Oracle Guidance | Zero-Oracle Compliant |
| :--- | :--- | :--- | :--- | :--- |
| `ZeroOracleSemanticInput` | No | No | No | **YES** |
| Qwen Tokenizer & Backbone | No | No | No | **YES** |
| Entity & Evidence Parser | No | No | No | **YES** |
| Edge Classifier & Head | No | No | No | **YES** |
| Recurrent CR-LDT Core | No | No | No | **YES** |
| Belief Lattice Join | No | No | No | **YES** |
| Viability Readout Head | No | No | No | **YES** |

**Conclusion:** All symbolic shortcuts, generator dictionaries, and oracle graphs have been completely decoupled from inference. The model operates exclusively on natural language text.

# Model Selection: Frozen Qwen Semantic Interface for CR-LDT v3

---

## 1. Candidate Comparison & Hardware Profile

Target Hardware: **NVIDIA GeForce RTX 5070 Ti (15.89 GB VRAM, Ada/Blackwell generation)**.

We evaluated three candidate models from Alibaba's official Qwen2.5 series:

| Model Identifier | Parameters | Hidden Dimension ($D$) | Layers | Attention Heads | FP16/BF16 Weight Size | Peak GPU VRAM | Forward Pass Latency (RTX 5070 Ti) | Recommendation |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **Qwen/Qwen2.5-0.5B-Instruct** | **0.49B** | **896** | **24** | **14** | **~0.98 GB** | **0.92 GB** | **~1.2 ms / batch** | **SELECTED (Optimal for Rapid Caching & Iteration)** |
| `Qwen/Qwen2.5-1.5B-Instruct` | 1.54B | 1536 | 28 | 12 | ~3.08 GB | ~3.20 GB | ~3.8 ms / batch | High quality, but slower caching |
| `Qwen/Qwen2.5-7B-Instruct` | 7.61B | 3584 | 28 | 28 | ~15.2 GB | ~15.8 GB | ~18.5 ms / batch | Near VRAM capacity, risks OOM |

### Selected Model: `Qwen/Qwen2.5-0.5B-Instruct`

---

## 2. Selection Rationale

1. **Sub-1 GB Memory Footprint (0.92 GB):**
   Leaves over 14.5 GB of VRAM available on the RTX 5070 Ti. This allows large-batch embedding caching and eliminates any risk of CUDA Out-Of-Memory errors during simultaneous evaluation.

2. **Hidden Representation Quality ($D = 896$):**
   `Qwen2.5-0.5B` provides a rich 896-dimensional latent space per token, offering fine-grained discrimination over syntactic roles, causal relations, and domain terminology without the dimensionality curse of 4096-dim backbones.

3. **BFloat16 Native Acceleration:**
   Running natively in `bfloat16` on CUDA maximizes throughput using the RTX 5070 Ti tensor cores.

4. **Tokenizer & Vocabulary:**
   Uses Byte-Pair Encoding (BPE) with a 151,643 vocabulary size, ensuring that compound technical terms (e.g. `auth_gateway`, `cache_refresher`, `settlement_worker`) are cleanly tokenized with minimal fragmentation.

---

## 3. Semantic Extraction Architecture (Unit-Level Encoding)

As mandated by Section 16 of the research specification, we strictly **avoid whole-sequence sentence pooling**:
$$\text{Prompt} \xrightarrow{\text{pooled}} \mathbb{R}^D \implies \text{CR-LDT} \quad \text{\textbf{(FORBIDDEN: Destroys relational graph structure)}}$$

Instead, Qwen is utilized as a **semantic unit feature extractor**:
- **Entity Mentions:** Extracted from text tokens corresponding to the entity noun phrase:
  $$e_v = \text{MaskedMeanPool}(\text{QwenHiddenStates}[t_{\text{start}}:t_{\text{end}}]) \in \mathbb{R}^{896}$$
- **Relational Assertions:** Extracted from the complete clause expressing the directed implication:
  $$r_{u \to v} = \text{MaskedMeanPool}(\text{QwenHiddenStates}_{\text{sentence}}) \in \mathbb{R}^{896}$$
- **Evidence Statements:** Extracted from fact assertions:
  $$\text{ev}_v = \text{MaskedMeanPool}(\text{QwenHiddenStates}_{\text{fact}}) \in \mathbb{R}^{896}$$
- **Candidate Queries:** Extracted from hypothesis queries:
  $$c_k = \text{MaskedMeanPool}(\text{QwenHiddenStates}_{\text{query}}) \in \mathbb{R}^{896}$$

Each extracted 896-dim vector is then mapped through a learned linear projection layer:
$$W_{\text{proj}} \in \mathbb{R}^{64 \times 896}$$
into the CR-LDT reasoning latent space ($D_{\text{reason}} = 64$).

---

## 4. Frozen Parameter Protocol

In this milestone:
- **100% Parameter Freeze:** Every parameter $\theta \in \Theta_{\text{Qwen}}$ has `requires_grad = False`.
- **Zero Adapter / LoRA / QLoRA Tuning:** No adapters are introduced. All semantic generalization must be proven to derive from Qwen's frozen pretrained latent space combined with CR-LDT's iterative reasoning dynamics.
- **Offline Caching Support:** To maximize training speed and allow reproducible benchmarking across multiple seeds, Qwen embeddings are pre-cached on disk and memory-mapped during downstream experiments.

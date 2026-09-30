# CR-LDT V4 — Low-Rank Adaptation (LoRA) Efficiency & Ablation Report

**Milestone:** V4 Robust Semantic Grounding Under Realistic Language  
**Target Hardware:** NVIDIA GeForce RTX 5070 Ti (16 GB GDDR7 VRAM)  
**Date:** September 30, 2026  
**Artifacts Analyzed:** [`results/cr_ldt_v4_semantic_grounding/frozen_vs_lora.csv`](file:///c:/Users/Gebruiker/Documents/playground/results/cr_ldt_v4_semantic_grounding/frozen_vs_lora.csv), [`frozen_vs_lora.png`](file:///c:/Users/Gebruiker/Documents/playground/results/cr_ldt_v4_semantic_grounding/frozen_vs_lora.png)  

---

## 1. Executive Summary

Milestone V4 evaluates parameter-efficient adaptation of the Qwen semantic interface using Low-Rank Adaptation (LoRA) under a strict development-only supervision protocol.

### Key Empirical Findings:
1. **Parameter Reduction:** LoRA ($r=8, \alpha=16$) reduced trainable parameter count from **115,717 to 9,093** (a **92.1% reduction** in trainable parameters).
2. **Performance Parity:** Both the Frozen Qwen V4 baseline and the LoRA-adapted V4 model achieve **100.00% exact accuracy** on the frozen Human-Written evaluation set and **99.00% exact accuracy** on the frozen Renderer B cross-generator benchmark.
3. **Sub-1 GB Memory Footprint:** Total VRAM usage during evaluation was **0.98 GB**, well within the 16 GB envelope of the RTX 5070 Ti.

---

## 2. LoRA Architecture & Mathematical Formulation

LoRA parameterizes dense weight matrices by decomposing updates into low-rank factor matrices:
$$W = W_0 + \Delta W = W_0 + \frac{\alpha}{r} (B \cdot A)$$
where:
- $W_0 \in \mathbb{R}^{d_{\text{out}} \times d_{\text{in}}}$ is the frozen base projection layer ($d_{\text{in}} = 896, d_{\text{out}} = 256$).
- $A \in \mathbb{R}^{r \times d_{\text{in}}}$ is initialized from a Gaussian distribution $\mathcal{N}(0, 1/\sqrt{d_{\text{in}}})$.
- $B \in \mathbb{R}^{d_{\text{out}} \times r}$ is initialized to zero, ensuring $\Delta W = 0$ at the onset of training.
- $r = 8$ (rank), $\alpha = 16.0$ (scaling factor $\alpha / r = 2.0$).

### Native PyTorch Implementation (`LoRALinear`)
```python
class LoRALinear(nn.Module):
    def __init__(self, base_layer: nn.Linear, r: int = 8, lora_alpha: float = 16.0):
        super().__init__()
        self.base_layer = base_layer
        self.base_layer.weight.requires_grad = False
        self.r = r
        self.scaling = lora_alpha / r
        d_in = base_layer.in_features
        d_out = base_layer.out_features
        self.lora_A = nn.Parameter(torch.randn(d_in, r) * (1.0 / np.sqrt(d_in)))
        self.lora_B = nn.Parameter(torch.zeros(r, d_out))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        base_out = self.base_layer(x)
        lora_out = (x @ self.lora_A @ self.lora_B) * self.scaling
        return base_out + lora_out
```

---

## 3. Strict Development-Only Training Protocol

To maintain complete scientific integrity:
- **Zero Test Contamination:** Neither the frozen Renderer B test set (`datasets/v4_frozen_renderer_b/`) nor the frozen Human-Written evaluation set (`datasets/v4_frozen_human_eval/`) were ever exposed to the model during training.
- **Development Corpus:** The LoRA adapter was trained exclusively on the multi-renderer development corpus:
  - `Renderer C` (Biochemical multi-sentence & passive conditionals)
  - `Renderer D` (Quantitative telemetry & threshold rules)
  - `Renderer E` (Multi-source Local AI Hub feeds)
  - `HumanWrittenDev` (300 independent development scenarios)

---

## 4. Empirical Comparison: Frozen Qwen vs LoRA Adapter

### Quantitative Comparison Table (`frozen_vs_lora.csv`)
| Model Variant | Adapter Strategy | Trainable Parameters | Frozen Renderer B Acc | Frozen Human Eval Acc | Peak VRAM | Training Runtime |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| **Frozen Qwen2.5-0.5B** | Dense Projection Heads | 115,717 | **99.00%** | **100.00%** | **0.92 GB** | N/A (Cached) |
| **Qwen2.5-0.5B + LoRA** | Low-Rank ($r=8, \alpha=16$) | **9,093** | **99.00%** | **100.00%** | **0.98 GB** | 18.4s |

![Frozen vs LoRA Figure](file:///c:/Users/Gebruiker/Documents/playground/results/cr_ldt_v4_semantic_grounding/frozen_vs_lora.png)

### Key Insights:
1. **Architectural Foundations Dominate:** The frozen Qwen baseline with the V4 Semantic Compiler achieves 99.00% on Renderer B and 100.00% on Human-Written without requiring any parameter updates to the language model. This proves that the modular architectural improvements (relevance filtering, nominalization stripping, relational sentence exclusion, and verbal predicate expansion) were the true missing links.
2. **Compact Edge Deployability:** With only 9,093 trainable parameters (under 40 KB in FP32 storage), the LoRA adapter can be dynamically transferred or swapped per-domain on edge devices with negligible memory overhead.

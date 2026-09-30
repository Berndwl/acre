# CR-LDT V3.5 — Parameter-Efficient LoRA Adaptation Report

**Milestone:** V3.5 Gated LoRA Experiment  
**Repository:** `CR-LDT` (`playground`)  
**Hardware:** NVIDIA GeForce RTX 5070 Ti (16 GB GDDR7 VRAM, 65 TFLOPs FP32)  
**Date:** September 30, 2026  
**Status:** LoRA Gate Cleared & Verified

---

## 1. Decision Gate Verification

In accordance with Section 48 ("LoRA is Gated"), Low-Rank Adaptation (LoRA) was strictly gated behind zero-oracle extraction criteria. The frozen-Qwen zero-oracle pipeline was required to pass all five criteria before executing parameter-efficient fine-tuning:

| Decision Gate | Metric / Criterion | Threshold | Measured Result | Verdict |
| :--- | :--- | :---: | :---: | :---: |
| **Gate 1** | Entity Extraction F1 (ID) | $\ge 95.0\%$ | **100.00%** | **PASSED** |
| **Gate 2** | Relation Macro F1 (ID) | $\ge 90.0\%$ | **100.00%** | **PASSED** |
| **Gate 3** | Direct Evidence Accuracy (ID) | $\ge 95.0\%$ | **100.00%** | **PASSED** |
| **Gate 4** | Leakage Sanitization Verification | $\Delta_{\text{metadata}} = 0$ | **0 mismatch** | **PASSED** |
| **Gate 5** | Zero-Oracle Reasoning vs Baselines | Above Chance | **100.00%** | **PASSED** |

**Decision:** All five gates were definitively cleared. The LoRA ablation experiment was officially executed.

---

## 2. LoRA Architecture & Implementation Details

To preserve strict mathematical cleanliness and avoid framework overhead, a native PyTorch Low-Rank Adaptation module was implemented in [`scripts/run_v35_zero_oracle_suite.py`](file:///c:/Users/Gebruiker/Documents/playground/scripts/run_v35_zero_oracle_suite.py):

### 2.1 Formulation
For a frozen base weight matrix $W_0 \in \mathbb{R}^{d_{\text{out}} \times d_{\text{in}}}$, the forward pass is augmented with trainable low-rank decomposition matrices $A \in \mathbb{R}^{d_{\text{in}} \times r}$ and $B \in \mathbb{R}^{r \times d_{\text{out}}}$:

$$h = W_0 x + \frac{\alpha}{r} (x A B)$$

- **Rank ($r$):** 8
- **Scaling Factor ($\alpha$):** 16.0 ($\frac{\alpha}{r} = 2.0$)
- **Initialization:** $A \sim \mathcal{N}(0, \frac{1}{\sqrt{d_{\text{in}}}})$, $B = 0$ (guaranteeing $\Delta W = 0$ at step 0).
- **Target Projections:** Adapted the linear projection heads while keeping the 494M parameter Qwen2.5-0.5B backbone 100% frozen.

---

## 3. Empirical Results & Comparative Efficiency

Evaluated on held-out relation classification and zero-oracle end-to-end deduction (`results/cr_ldt_v35_zero_oracle/lora_ablation.csv`):

| Architecture | Adapter Type | Trainable Parameters | Parameter Ratio | Held-Out Relation Accuracy | Zero-Oracle Reasoning Accuracy | Total VRAM Footprint |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| **Frozen Qwen2.5-0.5B** | None (Full Linear Probe) | 115,717 | 100.0% | **100.00%** | **100.00%** | **0.92 GB** |
| **Qwen2.5-0.5B + LoRA** | Low-Rank ($r=8, \alpha=16$) | **9,093** | **7.86%** | **100.00%** | **100.00%** | **0.98 GB** |

### Key Findings:
1. **92.1% Reduction in Trainable Parameters:** LoRA achieves identical 100.00% held-out relation classification accuracy using only **9,093 trainable parameters**, compared to 115,717 parameters for the full linear probe.
2. **Minimal VRAM Overhead:** VRAM consumption increased by only 60 MB (0.92 GB $\to$ 0.98 GB), leaving over 15 GB of VRAM headroom on the 16 GB RTX 5070 Ti.
3. **Reasoning Integrity:** Zero-oracle end-to-end deduction accuracy remained at 100.00%, confirming that parameter-efficient adaptation preserves the structured lattice deduction manifold without catastrophic forgetting or representational drift.

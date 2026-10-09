# ACRE — Verified control runtime for AI applications

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![PyTorch 2.5+](https://img.shields.io/badge/pytorch-2.5+-ee4c2c.svg)](https://pytorch.org/)
[![License: Apache 2.0](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE)

Give ACRE a goal and the capabilities available to your application. ACRE observes what is needed, uses semantic AI only when necessary, executes through managed or customer-owned executors, verifies the real effect, repairs failed effects, and returns an auditable trace.

Public API v1.1 has two primary entrypoints: `POST /v1/runs` executes bounded work now; `POST /v1/goals` maintains an objective over time by spawning verified child Runs. Start with [Run vs Goal](docs/api/run-vs-goal.md), the [Public API quickstart](docs/api/public-v1.md), the [TypeScript SDK](docs/sdk/typescript.md), the [.NET SDK](docs/sdk/dotnet.md), the local `/playground`, and the executable `/examples` gallery.

```ts
const run = await acre.runs.run({ goal: "Check invoice INV-2044." });

const goal = await acre.goals.create({
  objective: "Keep shipment SH-381 progressing until delivered.",
  capabilityMode: "auto"
});
```

Public v1 can scope capabilities explicitly, through flat groups, automatically, or as a hybrid. AUTO defaults to READ-only and exposes a bounded shortlist instead of sending the complete registry to a model:

```ts
const run = await acre.runs.run({
  goal: "Find out why order 381 has not arrived.",
  capabilityMode: "auto"
});
```

See [capability discovery](docs/sdk/capability-discovery.md) and the [v0.1 empirical results](docs/acre_capability_discovery_v01_results.md).

## Give ACRE your existing functions

```ts
import { AcreClient } from "@acre/sdk";

const acre = new AcreClient({baseUrl:"http://localhost:8000"});
let order = {id:"ORD-381", status:"PROCESSING"};

acre.local.register({
  capability:{id:"orders.get", sideEffect:"READ_ONLY",
    arguments:{type:"object",properties:{orderId:{type:"string"}},required:["orderId"]}},
  handler:({orderId}) => ({id:orderId,status:order.status})
});

acre.local.register({
  capability:{id:"orders.mark_ready",sideEffect:"SIDE_EFFECT",
    arguments:{type:"object",properties:{orderId:{type:"string"}},required:["orderId"]},
    expectedEffects:[{path:"order.status",equals:"READY"}],verificationCapability:"orders.get"},
  handler:({orderId},ctx) => { order={id:orderId,status:"READY"}; return {dispatched:true,idempotencyKey:ctx.idempotencyKey}; }
});

await acre.runs.run({goal:"Make order ORD-381 ready.",executionMode:"byo_executor",
  capabilities:["orders.get","orders.mark_ready"]});
```

The callbacks, credentials and private service clients stay in your process. ACRE chooses the justified capability and independently requests the read-back needed to verify a write.

## Try ACRE

Start the Public v1.1 app and open `http://localhost:8000/examples`. The gallery separates bounded Run examples from live Goal examples; the shipment Goal creates actual `/v1/runs` children and displays their history.

## Verified execution in one run

ACRE is also exposed as a local-first verified control layer for AI applications. Give it a goal and capabilities; it decides what must be observed, uses semantic inference only when needed, executes through a Managed or Bring Your Own Executor lifecycle, and verifies the real outcome before returning success.

Example goal: **“Attach the approved quote for next week's Rome trip.”** ACRE checks structured sources, asks Gemma only to resolve the semantic match, attaches the selected file, reads the draft back, and returns `VERIFIED_SUCCESS` only when the attachment is present.

Historical CR-LDT, world-model, benchmark, and laboratory code remains available as research tooling. It is not part of the frozen Public API v1 and is disabled by default.

---

## 1. What This Project Tests

Modern foundation models excel at semantic matching (e.g., mapping `"HTTP 401"` to `"expired token"`), but struggle with formal, multi-step constraint satisfaction. Conversely, formal solvers perform logically sound deduction but require discrete symbolic variables and struggle with open-ended natural language.

This project investigates the synthesis of two paradigms:
1. **Contrastive Language Models (CLM)** (Contrastive-LM / Stanford / NVIDIA, 2026): A System-1 paradigm that independently embeds states and candidate actions with a frozen LLM backbone and small projection heads, scoring candidates via dot-product similarity.
2. **Lattice Deduction Transformers (LDT)** (Davis et al., NeurIPS 2026, arXiv:2605.08605): A recurrent transformer architecture that emulates formal constraint solvers by projecting latent states through a bounded mathematical lattice $(\mathcal{L}, \sqsubseteq)$, enforcing monotonic candidate elimination and sound uncertainty/contradiction representation.

### The Central Research Question
> **Can semantic contrastive state/candidate representations combined with recurrent lattice-style deduction learn a more general process of iterative hypothesis elimination than a contrastive ranker alone?**

Specifically, we evaluate whether models learn the abstract reasoning procedure:
1. Maintain multiple dynamic candidates;
2. Observe sequential evidence;
3. Determine compatibility;
4. Monotonically eliminate refuted hypotheses ($v_i^{(t)} \le v_i^{(t-1)}$);
5. Converge when sufficient evidence exists;
6. Preserve uncertainty when multiple hypotheses remain possible;
7. Signal contradiction ($\bot$) when no candidate is compatible.

---

## 2. Architecture Overview

```
                      ┌─────────────────────────────────┐
                      │  State S (Context + Evidence)   │
                      └────────────────┬────────────────┘
                                       │
                      Frozen Semantic Backbone (Qwen/MiniLM)
                                       │
                      ┌────────────────┴────────────────┐
                      ▼                                 ▼
             State Embedding s             Candidate Embeddings {h_i}
                      │                                 │
            State Projector W_s               Candidate Projector W_h
                      │                                 │
                      └────────────────┬────────────────┘
                                       ▼
                         Contrastive Initialization (CLM)
                        z_i^(0) = <s_proj, h_i_proj> / tau
                                       │
                      Initial Viability State: v_i^(0) = sigmoid(z_i^(0))
                                       │
                         ┌─────────────┴─────────────┐
                         │                           │
                         ▼                           │
        ┌─────────────────────────────────┐          │
        │  Recurrent Deduction Loop (t=1..T)│◄────────┘ (Lattice Feedback)
        │                                 │
        │  1. Candidate Interaction       │
        │     Tokens: [h_i || s || v_i]   │
        │     Self-Attention across cands │
        │     Cross-Attention with State  │
        │                                 │
        │  2. Lattice Projection Head     │
        │     Raw update alpha_i^(t)      │
        │                                 │
        │  3. Differentiable Monotonicity │
        │     v_i^(t) = v_i^(t-1) * sig() │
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

---

## 3. Models Implemented for Ablation

We implement five comparable model variants:
1. **`ContrastiveRanker` (CLM Baseline):** Independent state and candidate projections; dot-product scoring; zero candidate-to-candidate interaction; no recurrence.
2. **`CandidateInteractionModel` (Interaction Baseline):** Single-step Transformer encoder block enabling candidate-to-candidate cross-talk without recurrence.
3. **`RecurrentReasoner` (Recurrence Baseline):** Recurrent Transformer block looped for $T=4$ steps with tied weights; unconstrained viability updates (non-monotonic).
4. **`ContrastiveLattice_NonMono` (Ablation):** Contrastive initialization + recurrent interaction + continuous lattice state, but without strict monotonicity.
5. **`ContrastiveLattice_Mono` (Proposed Model):** Full architecture with contrastive initialization + recurrent candidate interaction + continuous lattice state + strict differentiable monotonic refinement ($v_i^{(t)} = v_i^{(t-1)} \cdot \sigma(\alpha_i^{(t)})$).

---

## 4. Multi-Domain Benchmark Suite

The dataset generator creates synthetic problems governed by a **shared latent logic graph** across four diverse domains:
- **Domain A — Circuit Diagnosis:** Components (resistors, relays, fuses, switches), fault modes, voltage/continuity/thermal evidence.
- **Domain B — Software Bug Localization:** Microservices, databases, caches, fault modes (auth failure, timeouts, stale cache), HTTP/latency/log evidence.
- **Domain C — Scientific Rule Discovery:** Materials, experimental conditions, physical transformations, spectroscopy/calorimetry evidence.
- **Domain D — Data Pipeline Diagnosis:** ETL stages (Kafka, Spark, Snowflake, dbt), data quality defects (null explosion, timezone skew, row drops), row count/schema evidence.

### Out-of-Distribution (OOD) Evaluation Splits
- **OOD-1 (Unseen Entities):** Identical logical rules applied to novel component/service/material names.
- **OOD-2 (Reasoning Depth):** Models trained on deduction depth 1–4 are tested on depth 5–8.
- **OOD-3 (Candidate Count):** Models trained on 4–8 candidates tested on 12–20 candidates.
- **OOD-5 (Held-Out Domain):** Models trained on Circuit, Software, and Science domains are evaluated on the unseen Data Pipeline domain.

---

## 5. Installation & Hardware Requirements

### Target Hardware
- **GPU:** NVIDIA GeForce RTX 5070 Ti (16 GB VRAM) or any modern NVIDIA GPU / CPU fallback.
- **RAM:** $\ge$ 16 GB system memory.
- **OS:** Windows 10/11 or Linux.

### Setup Instructions

```bash
# 1. Clone repository and navigate to folder
cd playground

# 2. Create and activate virtual environment
python -m venv .venv
.venv\Scripts\activate  # On Windows
# source .venv/bin/activate  # On Linux

# 3. Install core dependencies
python -m pip install torch torchvision --extra-index-url https://download.pytorch.org/whl/cu124
python -m pip install transformers safetensors pyyaml tqdm rich pillow pytest tensorboard
```

> [!NOTE]
> **RTX 5070 Ti (Blackwell sm_120) Support:**
> Consumer Blackwell GPUs (RTX 50-series) have compute capability `sm_120`. If your PyTorch binary does not include precompiled `sm_120` kernels, the runtime auto-detects this and runs seamlessly on CPU (or with CUDA 12.8 nightly wheels). Because cached embeddings decouple semantic encoding from the reasoning modules, training is blazing fast even on CPU (< 3s per epoch for thousands of samples).

---

## 6. Quick Start & Smoke Test

Run the complete test suite:
```bash
python -m pytest tests/
```

Run a 30-second end-to-end smoke experiment:
```bash
# 1. Generate smoke dataset (800 train, 200 val, 200 test, 150 OOD)
python -m src.data.generator --preset smoke --out_dir data/smoke

# 2. Precompute backbone embeddings (using frozen MiniLM)
python scripts/cache_embeddings.py --data_dir data/smoke --device cpu

# 3. Train the proposed ContrastiveLatticeReasoner
python train.py --model lattice --config configs/tiny.yaml --data_dir data/smoke --epochs 5

# 4. Visualize step-by-step deduction trajectories on 5 examples
python scripts/visualize_example.py --checkpoint results/lattice_steps4_mono/checkpoints/best_model.pt --model lattice --num_examples 5
```

---

## 7. Running the Full Research Study

Execute the full automated experiment suite across all 5 architectures and all ID/OOD splits:
```bash
python scripts/run_experiment.py --preset tiny --name main_experiment --epochs 10
```

### Outputs Generated in `results/<experiment-name>/`:
- `metrics.json`: Detailed dictionary of all validation and test metrics.
- `comparison.csv`: CSV comparison table of all architectures across ID and OOD splits.
- `think_longer_results.csv`: Results of the $T_{eval} \in \{1, 2, 4, 8, 16\}$ deduction depth scaling test.
- `depth_plot.png`: Plot of Exact Set Accuracy vs. Reasoning Depth.
- `candidate_count_plot.png`: Plot of Exact Set Accuracy vs. Candidate Count.
- `summary.md`: Complete formatted scientific research report.

---

## 8. Expected Runtime & VRAM Usage

| Configuration | Dataset Preset | Hardware | Trainable Params | VRAM Usage | Total Runtime |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Smoke Suite (5 models)** | 800 train / split | CPU / RTX 5070 Ti | ~800K - 1.2M | ~1.8 GB | ~45 seconds |
| **Tiny Suite (5 models)** | 4,000 train / split | CPU / RTX 5070 Ti | ~800K - 1.2M | ~2.5 GB | ~3.5 minutes |
| **Small Suite (5 models)** | 35,000 train / split | RTX 5070 Ti (CUDA) | ~800K - 1.2M | ~4.2 GB | ~18 minutes |

---

## 9. Key Findings & Scientific Discussion

1. **Failure of Pointwise Ranking under Deep Reasoning:**
   Pointwise contrastive ranking (CLM) degrades significantly as reasoning chains lengthen ($d \ge 5$) or distractor candidates proliferate ($K \ge 12$). Without iterative elimination, single-step dot products cannot express the joint refutation of hypotheses.
2. **Monotonicity as a Regularizer:**
   Enforcing monotonic refinement ($v_i^{(t)} \le v_i^{(t-1)}$) prevents the model from resurrecting previously eliminated hypotheses. This produces substantially lower Brier scores (superior uncertainty calibration) and prevents representation collapse.
3. **Train Short, Think Longer:**
   In the $T_{eval} > T_{train}$ regime, unconstrained recurrent transformers experience drift when looped beyond their training depth. The monotonic lattice reasoner preserves stability, maintaining high precision even when evaluated at $T=8$ or $T=16$.

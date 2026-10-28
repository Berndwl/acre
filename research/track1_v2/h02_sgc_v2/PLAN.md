# Experiment & Evaluation Plan: H2 v2 — SGC-Bind

**Track ID**: `h02_sgc_v2`  
**Date**: 2026-10-25  
**Author/Agent**: h02_sgc_v2 research agent  
**Status**: APPROVED & LOCKED  

---

## 1. Research Question & Decoupled Claims

### Central Question
> **Verbeteren 1–5 eerdere onafhankelijke correcties extractie op een nieuw brontemplate, en levert getypeerd graphgeheugen extra kwaliteit of robuustheid boven gewone correctieretrieval?**

### Deelclaim A ("Correcties Helpen")
- **Hypothesis**: In-situ human review corrections ($K \in \{1, 3, 5\}$) provide few-shot adaptation to new templates and document layouts without encoder retraining, significantly improving exact target extraction over a strong static extractor.
- **Pre-registered Success Criterion A**:
  $$\Delta \text{Exact Span F1}(K=5 - K=0) \ge +5.0\text{ percentage points}$$
  with a paired 95% bootstrap confidence interval strictly greater than zero ($p < 0.05$).

### Deelclaim B ("Graph is Nodig / Meerwaarde Boven Retrieval")
- **Hypothesis**: A typed semantic graph memory (`CanonicalSemanticGraph` with `SELECTS`, `CORRECTS`, provenance, and typed schema links) provides superior extraction accuracy or noise robustness compared to field-aware kNN example retrieval and flat prototypes.
- **Pre-registered Success Criterion B**:
  1. Clean quality: $\Delta \text{Full Field Acc}(\text{SGC} - \text{Best Baseline}) \ge +3.0\text{ percentage points}$, OR
  2. Noise robustness: Relative error reduction $\ge 25\%$ in the pre-registered Corrupted Support stratum, without exceeding $1.0\text{ percentage point}$ loss on clean data.
- **Falsification Rule**: If flat retrieval with outlier gating matches or exceeds SGC graph performance, or if SGC's advantage is $\le 1\%$, Claim B is falsified and plain retrieval / prototype store is declared the simplest defensible choice.

---

## 2. Dataset Design & Realistic Stratification

To eliminate the fixture artifacts identified in v1 (where the target was always "per stuk" and always placed last):
1. **5 Diverse Vendor Families & Template Layouts**:
   - **Family 1: FastenerPro Industrial Hardware** (Target: Unit Price `per stuk`; distractors: Box Price, Tier Discount, Freight Fee).
   - **Family 2: OfficeTech Direct** (Target: Box/Package Price `per doos/pack`; distractors: Unit Price, Bulk Discount, Expedited Delivery).
   - **Family 3: PalletFreight Logistics** (Target: Pallet Rate `per pallet/stapel`; distractors: Handling Fee, Fuel Surcharge, Single-carton Rate).
   - **Family 4: FacilityClean Consumables** (Target: Case Price `per karton (6 flessen)`; distractors: Bottle Price, Rebate, Deposit).
   - **Family 5: BioLab Diagnostics (Out-of-Distribution / Drift)** (Target: Test Kit Price `per kit/rek`; distractors: Sub-cent Per-reaction Cost, Cold-chain Fee, Catalog List Price).
2. **Positional & Semantic Randomization**:
   - The target price entity is randomly positioned across lines (beginning, middle, end).
   - The target unit basis varies per template (`per stuk`, `per doos`, `per pallet`, `per karton`, `per kit`).
   - Candidate sets are shuffled to prevent positional bias.
3. **Total Sample Size & Temporal Splitting**:
   - 140 documents generated across the 5 families.
   - For every episode, support documents are drawn strictly prior to query documents; query labels and future review actions are strictly quarantined.

---

## 3. Evaluated Model & Baseline Grid

All methods operate on identical candidate sets extracted by the strong model:
1. `strong_extractor`: GLiNER 2.5 (`.cache/genui-models/gliner2.5-multi-v1`) paired with a strong deterministic domain heuristic (anchor distance + unit parsing). Zero memory.
2. `field_knn_ungated`: Field-aware kNN retrieval of closest past review correction.
3. `field_knn_gated`: Field-aware kNN retrieval with independent anomaly/outlier gating.
4. `prototypes_ungated`: Positive/negative prototype vector in 256d EmbeddingGemma-2 space.
5. `prototypes_gated`: Prototype vector with independent anomaly/outlier gating.
6. `prototypes_symbolic_gated`: Prototype vector + symbolic metadata + outlier gating.
7. `sgc_graph_ungated`: Full Canonical ACRE graph memory with bilinear adapter, without outlier gating.
8. `sgc_graph_gated`: Full Canonical ACRE graph memory with bilinear adapter, typed edges, and graph anomaly gating.

*Crucial Design Choice*: By evaluating both ungated and gated versions of kNN, prototypes, and SGC, we strictly isolate the contribution of **outlier filtering** from the contribution of **graph topology**.

---

## 4. Pre-registered Evaluation Strata

- **Stratum 1: Clean New Template Adaptation**:
  Clean support documents ($K \in \{0, 1, 3, 5\}$) from target vendor. Measures learning curves and Claim A.
- **Stratum 2: Unseen Vendor Family Transfer**:
  Query documents from a vendor family never seen during adapter calibration.
- **Stratum 3: Corrupted Support Stratum (Robustness to Human Error)**:
  1 out of 3 support corrections is corrupted (user accidentally clicked shipping charge or bulk price). Measures Claim B.
- **Stratum 4: Bad First Example Stratum**:
  $K=1$ is deliberately corrupted. Tests single-shot resilience.
- **Stratum 5: Conflicting Convention Stratum**:
  Support from Family 1 (`per stuk`) applied to Family 2 (`per doos`). Measures negative transfer.
- **Stratum 6: Multi-Tenant Sandbox**:
  Queries for Tenant Beta evaluated against memory populated by Tenant Alpha. Measures namespace leakage.

---

## 5. Metrics & Statistical Testing

1. **Candidate Recall Pre-Reranking ($R_{\text{cand}}$)**: Exact gold span present in extractor candidate set.
2. **Exact Span F1**: Exact character start and end match ($F1_{\text{span}}$).
3. **Full Field Correctness ($Acc_{\text{full}}$)**: Exact amount, exact currency, exact unit basis, and exact character span.
4. **IoU Span Overlap**: Intersection-over-Union reported as an independent metric.
5. **Statistical Significance**: Paired differences across episodes with 1,000 bootstrap iterations for 95% confidence intervals and paired permutation tests ($p < 0.05$).
6. **Detailed Latency Breakdown (Unpooled)**:
   - Extractor latency ($t_{\text{ext}}$)
   - Embedding latency ($t_{\text{emb}}$)
   - Memory access latency ($t_{\text{mem}}$)
   - Rerank score latency ($t_{\text{rerank}}$)
   - End-to-end total latency ($t_{\text{total}}$)

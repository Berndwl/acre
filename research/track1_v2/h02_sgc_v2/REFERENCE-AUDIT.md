# Reference Audit: H2 — SGC-Bind / Correction Memory

**Track ID**: `h02_sgc_v2`  
**Reference File**: `research/research-track1.md`  
**Reference SHA-256**: `1cfeac307d34924252886347572869fdcc184bc58a9bc78245586925a0923f2c`  
**Audit Date**: 2026-10-25  

---

## 1. Verbatim Citations from `research/research-track1.md`

### 1.1 Specification & Hypothesis Definition (Table 1 & Section 1)
> **H2: SGC-Bind**  
> *"Span-vrije grensvoorspelling + bilineaire prototype-metric-learning over CORRECTS-edges. Karakter-offsets (start, end) + menselijke CORRECTS/SELECTS historie. Standalone GLiNER2.5 (large-v1 / 2.5) en Claude 4.5 Sonnet. Minder dan +5 procentpunt F1-winst na 5 menselijke correcties op een nieuw bron-template t.o.v. statische GLiNER2.5."*

### 1.2 Architectural Narrative (Section 4/5)
> **H2 – Span-Vrije Graph-Geconditioneerde Extractor & Bilineaire Schema-Binder (SGC-Bind)**:  
> *"Organisaties moeten gestructureerde records—inclusief lange juridische clausules, adressen en tabelrijen—extraheren uit heterogene HTML- en PDF-bronnen met behoud van exacte bronverwijzingen (SUPPORTED_BY). Omdat klassieke NER-modellen spans boven circa twaalf woorden afkappen en geen geheugen hebben voor eerdere fouten, sturen teams nu volledige documenten naar zware cloud-LLMs. De voorgestelde methode benut de span-vrije grensvoorspelling van GLiNER2.5 (tot 4.096 woorden per pass) voor het vinden van karakter-offsets, maar breidt deze uit met een Graph-Memory Augmented Prototype Adapter. Hierbij worden eerdere menselijke correcties (CORRECTS-edges) en bevestigingen (SELECTS-edges) binnen dezelfde bron-namespace via gecachte 256d EmbeddingGemma 2 vectoren geaggregeerd tot positieve en negatieve veld-prototypes die de grenslogits van GLiNER2.5 via een bilineaire matrix herwegen... Een operationeel risico is dat een foutieve menselijke correctie als vervuild prototype doorwerkt naar volgende documenten, wat een outlier-check op nieuwe CORRECTS-nodes vereist."*

### 1.3 Recommended MVP & Pareto-Frontier Criteria (Section 7)
> *"MVP 2 (SGC-Bind met CORRECTS-prototypes) uit te voeren. Richt de technische ontwikkeling op het trainen van de Bilinear Graph Pointer Head (H1) en de Bilinear Prototype Adapter (H2) bovenop bevroren 256d EmbeddingGemma 2 representaties in bfloat16 en de span-vrije grensscores van GLiNER2.5, bewaakt door een formele Inductive Conformal Prediction / Conformal Risk Control poort in de centrale ACRE-beslisengine."*
> 
> *"Kwaliteitsoverwicht op de Pareto-grens: De lokale ACRE + CNS/SGC-Bind architectuur... behaalt na hoogstens vijf menselijke CORRECTS-interacties per nieuw bron-template een statistisch significant hogere Verified Task Success Rate en Exact Span-Offset F1 (>= +3,0 procentpunt, p < 0,01) dan zowel standalone GLiNER2.5-Large als een zero-shot frontier LLM."*

---

## 2. Integration Audit Findings (`research/track1/integration/`)

The integration synthesis in `research/track1/integration/SUMMARY.md` and `evidence-matrix.json` audited the v1 experiment (`h02_sgc`) and found:
1. **Fixture Triviality & Baseline Bias**:
   - In v1, the test fixture placed the true piece price consistently as the last line, while the baseline `rules` extractor picked the first candidate. The 0% score of the baseline proved position bias of the dummy tie-breaker, not true extractor failure.
   - For $K \in \{1, 3, 5\}$, flat retrieval, raw prototypes, symbolic prototypes, and SGC-Bind all scored identical 100.0%. Thus, graph memory provided $+0.0\%$ added value over flat retrieval under clean conditions.
2. **Conflation of Outlier Gating with Graph Storage**:
   - The robustness experiment in v1 compared un-gated flat retrieval against gated SGC. This conflated the filtering mechanism (outlier gating) with the storage topology (property graph). Outlier gating must be tested independently across all memory types.
3. **Metric Precision**:
   - In v1, span matching accepted partial overlaps ($\text{IoU} \ge 0.25$) rather than strictly enforcing exact character boundaries and complete field semantic validity (amount, currency, unit basis).
4. **Latency Pooling**:
   - Latencies were pooled and reported uniformly rather than isolated per processing phase (extraction, embedding, retrieval, graph traversal, reranking).
5. **Two Separate Claims**:
   - The v2 prompt demands decoupling:
     - **Claim A ("Correcties helpen")**: Do 1–5 corrections improve over a strong baseline?
     - **Claim B ("Graph is nodig")**: Does typed graph memory provide demonstrable quality or robustness over standard correction retrieval?

---

## 3. Methodological Protocol for v2

1. **Independent Complex Dataset**:
   - Construct a benchmark of 140 realistic documents across 5 vendor/template families with varying layout conventions.
   - **Critical Realism**: Do NOT make "per stuk" or the last price always the target. In some templates, target is box price; in others, monthly rate, pallet tier, or piece price. Randomize candidate order and textual position.
2. **Strong Extractor & Deterministische Baseline**:
   - Use the real GLiNER 2.5 boundary extractor checkpoint (`.cache/genui-models/gliner2.5-multi-v1`) to generate candidates with verbatim offsets and confidence.
   - Pair it with a strong deterministic baseline that ranks by lexical anchor proximity, unit basis match, and confidence.
3. **Decoupled Ablation Grid**:
   Evaluate under identical candidate sets across $K \in \{0, 1, 3, 5\}$:
   - Strong Extractor (No Memory)
   - Field-Aware kNN Retrieval (without gating)
   - Field-Aware kNN Retrieval (with outlier gating)
   - Positive/Negative Prototypes (without gating)
   - Positive/Negative Prototypes (with outlier gating)
   - Full SGC Graph Variant (without gating)
   - Full SGC Graph Variant (with outlier gating)
4. **Independent Strata**:
   - Clean / Disjoint New Template
   - New Unseen Vendor Family
   - Corrupted Human Correction (misclick on shipping or non-target price)
   - Bad First Support Example ($K=1$ corrupted)
   - Multi-Tenant Namespace Isolation (ensuring zero cross-tenant bleeding)
5. **Exact Metrics**:
   - Exact Span F1: Character start and end exact match.
   - Full Field Correctness: Exact value, currency, unit basis, and exact span.
   - Candidate Recall: Upper-bound diagnosis.
   - True Latency Breakdown: Separate timings for extraction, embedding, retrieval, and reranking.

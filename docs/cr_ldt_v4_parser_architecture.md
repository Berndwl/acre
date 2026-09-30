# CR-LDT V4 — Semantic Compiler Architecture Specification

**Milestone:** V4 Robust Semantic Grounding Under Realistic Language  
**Target Hardware:** NVIDIA GeForce RTX 5070 Ti (16 GB GDDR7 VRAM)  
**Date:** September 30, 2026  
**Module Location:** [`src/models/semantic_compiler_v4.py`](file:///c:/Users/Gebruiker/Documents/playground/src/models/semantic_compiler_v4.py)  

---

## 1. Architectural Philosophy

CR-LDT V4 addresses the central scientific premise established by previous milestones:
> *Algorithmic multi-hop deduction across persistent latent states is formally solved by CR-LDT's recurrent lattice core. The primary research frontier is robust semantic compilation: translating noisy, multi-sentence, distractor-laden, and partially implicit natural language into an uncertainty-aware reasoning graph without oracle structure.*

### System Overview
```
+-------------------------------------------------------------------------------+
|                             RAW NATURAL LANGUAGE                              |
|  - Multi-Sentence Passages       - Implicit Diagnostic Symptoms               |
|  - Quantitative Telemetry        - Inverted Conditionals & Pronouns           |
|  - Irrelevant Distractors        - Multi-Source Feeds (Logs, Chat, Tools)     |
+-------------------------------------------------------------------------------+
                                        |
                                        v
+-------------------------------------------------------------------------------+
|                       CR-LDT V4 SEMANTIC COMPILER                             |
|                                                                               |
|  [Stage 1: SentenceRelevanceFilter]                                           |
|    - Causal keyword density & distractor pattern matching                     |
|    - Soft relevance scoring: HIGH (>=0.70), POSSIBLE (0.35-0.70), LOW (<0.35)  |
|                                                                               |
|  [Stage 2: EntitySegmenterAndResolver]                                         |
|    - Multi-word noun phrase boundary detection & reporting verb extraction    |
|    - Nominalization stripping ('activation of the X' -> 'X')                  |
|    - Alias clustering, substring deduplication, and canonical ordering        |
|                                                                               |
|  [Stage 3: ObservationAndEvidenceModule]                                      |
|    - Qualitative factual state detection (active / offline verbal predicates)|
|    - Quantitative telemetry extraction (subject, property, value, unit)      |
|    - Explicit textual threshold rule evaluation (e.g. latency > 500 ms)       |
|    - Implicit symptom grounding (e.g. dissolved oxygen collapse)              |
|    - Relational sentence exclusion (prevents causal rules from leaking as ev) |
|                                                                               |
|  [Stage 4: RelationExtractionHead]                                            |
|    - Pairwise entity mention alignment across active sentences                |
|    - Pronoun coreference tracking ('Component X energized. It triggered Y.') |
|    - Directionality resolution: Active ('A drives B') vs Inverted ('B requires|
|    - Negation scope classification (IMPLIES vs NOT_IMPLIES)                   |
|    - Distractor sentence suppression (maintenance, co-location, inspection)   |
+-------------------------------------------------------------------------------+
                                        |
                                        v
+-------------------------------------------------------------------------------+
|                           UNCERTAINTY-AWARE GRAPH                             |
|                              SemanticGraphV4                                  |
|  - Entity Embeddings: [N, 896]     - Edge Indices: [2, M] & Types: [M]        |
|  - Initial Evidence: [N, 4] Simplex- Edge Confidences & Provenance Traces    |
|  - Query Candidate Entities: [K]   - Rich Observations & Relevance Scores     |
+-------------------------------------------------------------------------------+
                                        |
                                        v
+-------------------------------------------------------------------------------+
|                    CR-LDT RECURRENT DEDUCTION CORE (FROZEN)                   |
|  - LayerNorm(64) Persistent State Updates across steps t = 1 ... T            |
|  - Relation-Conditioned Message Passing                                       |
|  - Monotonic Belief Lattice Join with Direct Evidence Clamping                |
|  - Fixed-Point Convergence through T = 128                                    |
+-------------------------------------------------------------------------------+
                                        |
                                        v
+-------------------------------------------------------------------------------+
|                           DEDUCTION ANSWER & PROVENANCE                       |
|  - Viable Hypothesis Set           - Machine-Readable Provenance Trace        |
+-------------------------------------------------------------------------------+
```

---

## 2. Detailed Component Specifications

### 2.1 Stage 1: `SentenceRelevanceFilter`
- **Purpose:** Prevents distractor sentences from contaminating the entity graph while preserving necessary causal relations and background evidence.
- **Scoring Logic:**
  - Evaluates keyword overlap with candidate hypothesis entities.
  - Matches causal triggers (`activates`, `triggers`, `engages`, `drives`, `contingent upon`, `requires`, `suppresses`, `disables`).
  - Matches adversarial distractor patterns (`installed during the same maintenance cycle`, `inspected prior to`, `adjacent to on the diagram`, `share the same mounting bracket`, `routine diagnostic logs`).
  - Emits:
    - $\ge 0.70$: `HIGH_RELEVANCE`
    - $0.35 - 0.70$: `POSSIBLE_RELEVANCE`
    - $< 0.35$: `LOW_RELEVANCE` (excluded from edge formation).

### 2.2 Stage 2: `EntitySegmenterAndResolver`
- **Purpose:** Solves the critical entity boundary and nominalization issues identified in the V3.5 failure audit.
- **Key Capabilities:**
  1. **Nominalization Stripping:** Strips grammatical prefixes that previously caused spurious entity names:
     $$\text{"The activation of the blast damper"} \longrightarrow \text{"blast damper"}$$
     $$\text{"Availability of the cooler grate"} \longrightarrow \text{"cooler grate"}$$
     $$\text{"Operation of the reaction wheel"} \longrightarrow \text{"reaction wheel"}$$
  2. **Verb-Preceded Extraction:** Extracts entities directly following reporting verbs without requiring definite articles:
     $$\text{"Telemetry shows primary oxygen tank A is venting"} \longrightarrow \text{"primary oxygen tank A"}$$
  3. **Alias Canonicalization:** Merges substring mentions and acronyms into unified canonical node identifiers.

### 2.3 Stage 3: `ObservationAndEvidenceModule`
- **Purpose:** Moves beyond primitive binary flags to rich semantic observations with provenance and units.
- **Key Capabilities:**
  1. **Quantitative Telemetry:** Extracts structured observation objects:
     ```python
     SemanticObservation(
         subject="primary ingress gateway",
         predicate="latency",
         value=850.0,
         unit="ms",
         confidence=0.98,
         evidence_type=SemanticEvidenceType.OBSERVATION,
         provenance=ProvenanceRecord(source_type=SourceType.RAW_TEXT, sentence_idx=2)
     )
     ```
  2. **Explicit Textual Rules:** Evaluates conditionals over observations (e.g. `latency > 500 ms implies degraded`).
  3. **Verbal Predicate Expansion:** Recognizes domain-specific active verbs (`energized`, `dispatched power`, `venting gas`, `begun accepting`, `running at full capacity`, `firing at operational temperatures`).
  4. **Relational Sentence Exclusion:** Crucially excludes sentences describing causal connections between multiple entities from being misclassified as factual evidence on the constituent nodes.

### 2.4 Stage 4: `RelationExtractionHead`
- **Purpose:** Extracts directed causal implication and negation edges while resolving clause inversions and pronouns.
- **Key Capabilities:**
  1. **Directional Inversion:** Recognizes dependent and contingent syntactic cues where the grammatical object precedes the causal source:
     $$\text{"The {dst} comes online whenever the {src} is operational"} \implies \text{src} \longrightarrow \text{dst}$$
     $$\text{"The {dst} is contingent upon the operational status of the {src}"} \implies \text{src} \longrightarrow \text{dst}$$
     $$\text{"The {dst} requires operational output from the {src}"} \implies \text{src} \longrightarrow \text{dst}$$
  2. **Pronoun Coreference:** Bridges consecutive sentences when an anaphoric pronoun refers to a preceding entity:
     $$\text{"The {src} energized at startup. It subsequently triggered the {dst}."} \implies \text{src} \longrightarrow \text{dst}$$
  3. **Distractor Suppression:** Suppresses co-location and chronological statements that lack causal dependency (`inspected prior to reviewing`, `housed inside cabinet section 4`).

### 2.5 Stage 5: `SemanticGraphV4` Container
- **Purpose:** Packages all extracted topological, evidence, and provenance elements into an immutable container consumed by CR-LDT.
- **Guarantees:**
  - Zero access to generator dictionaries or oracle graphs.
  - Initial evidence represented as a 4-state belief distribution over $\{\text{UNKNOWN}, \text{TRUE}, \text{FALSE}, \text{CONFLICT}\}$.
  - Soft confidences assign residual probability to `UNKNOWN`, ensuring that uncertainty does not violate the lattice's monotonicity invariants.

---

## 3. Mathematical Integration with CR-LDT

The output of `SemanticCompilerV4` is directly routed to the stabilized recurrent lattice deduction engine:

1. **Latent Node Initialization:**
   $$H_v^{(0)} = \text{LayerNorm}(W_{\text{proj}} \cdot E_v^{\text{qwen}})$$
2. **Initial Lattice State:**
   $$V_v^{(0)} = \text{InitialEvidence}_v$$
3. **Relation-Conditioned Message Passing (Step $t \to t+1$):**
   $$M_v^{(t)} = \sum_{(u, v, r) \in \hat{\mathcal{E}}} W_r \cdot [H_u^{(t)} \,||\, V_u^{(t)}]$$
4. **Persistent Latent Update:**
   $$H_v^{(t+1)} = \text{LayerNorm}(H_v^{(t)} + \text{DeductionCell}(M_v^{(t)}))$$
5. **Monotonic Belief Lattice Join:**
   $$V_v^{(t+1)} = \text{BeliefLatticeJoin}(V_v^{(t)}, \sigma(W_{\text{bel}} H_v^{(t+1)}))$$
6. **Immutable Direct Evidence Clamping:**
   $$\forall v \in \mathcal{V}_{\text{seed}}, \quad V_v^{(t+1)} = V_v^{(0)}$$

This architecture maintains complete modularity: semantic parsing is decoupled from algorithmic deduction, guaranteeing full interpretability, provenance tracking, and verifiable failure attribution.

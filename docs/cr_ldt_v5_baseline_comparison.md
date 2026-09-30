# CR-LDT V5: Baseline Comparison Analysis

This document provides a comparative analysis of three approaches to persistent reasoning in proactive Local AI Hubs:
1. **CR-LDT V5 World Engine** (Learned Recurrent Lattice Deduction + Belnap Conjunctions)
2. **Deterministic Rule Engine** (Classical Forward-Chaining Horn-Clause Engine)
3. **Qwen Prompt Baseline** (Accumulated Natural Language History prompted to an LLM)

---

## 1. Paradigm Comparison Matrix

| Evaluation Dimension | CR-LDT V5 World Engine | Deterministic Rule Engine | Qwen-Only LLM Baseline |
|---|---|---|---|
| **Underlying Representation** | Explicit 4-valued lattice ($\mathcal{FOUR}$) | Boolean / 4-valued symbolic graph | Autoregressive token sequence |
| **Epistemic States** | `UNKNOWN`, `TRUE`, `FALSE`, `CONFLICT` | `UNKNOWN`, `TRUE`, `FALSE`, `CONFLICT` | Probabilistic next-token predictions |
| **Open-World Assumption** | **Strictly enforced** (missing = UNKNOWN) | Configurable (often closed-world) | **Poor** (hallucinates plausible defaults) |
| **Contradiction Behavior** | **Preserves `CONFLICT`**, halts actions | Flags contradiction if programmed | Recency bias or hallucinated compromise |
| **State Complexity** | $O(V + E)$ persistent graph | $O(V + E)$ persistent graph | $O(T^2)$ quadratic context window growth |
| **Inference Latency** | $12\text{--}70\text{ ms}$ (GPU / CPU tensor) | $< 1\text{ ms}$ (pure Python) | $500\text{--}3000\text{ ms}$ (LLM decode) |
| **Provenance & Auditability** | **Deterministic backward proof DAG** | **Deterministic backward rule trace** | Plausible but ungrounded chain-of-thought |
| **Action Safety** | Hard policy gates on epistemic state | Hard policy gates on boolean state | Requires external guardrails |

---

## 2. Metric-by-Metric Empirical Analysis

### 2.1 Epistemic Calibration & Missing Information (Scenario F)
In Scenario F, an event states: *"A package will arrive today"*, and a rule states: *"If a package arrives today and nobody is home, delivery attention is required."* The system has received **zero** information about whether anyone is home.

- **CR-LDT V5:** Evaluates `nobody_home = UNKNOWN`. The Belnap conjunction `TRUE AND UNKNOWN` yields `UNKNOWN`. The rule gate remains closed. **Zero actions are triggered.** When absence is later confirmed at 14:00, the action surfaces with "WHY NOW?" pointing to the 14:00 event.
- **Deterministic Rule Engine:** Correctly halts forward chaining because precondition `nobody_home` is absent from the working memory.
- **Qwen-Only LLM:** Frequently exhibits **closed-world leakage** or proactive overreach—advising the user to check if anyone is home, or assuming default work hours (assuming the house is empty).

### 2.2 Contradiction Handling & Safety (Scenarios C & G)
In Scenario G, Sensor A reports the garage door is closed, while Sensor B reports it is open.

- **CR-LDT V5:** Both observations remain active in the world state. The lattice computes `has_true AND has_false` $\to$ `garage_door_open = CONFLICT`. The deterministic policy recognizes `CONFLICT` as an epistemic violation and **blocks all automated door operations**.
- **Deterministic Rule Engine:** With explicit conflict handling, flags `CONFLICT` and blocks action. Without conflict handling (typical simple rule engines), the last statement overwrites the first.
- **Qwen-Only LLM:** Struggles to maintain unresolved contradiction. It typically assumes the later sensor reading is an update that supersedes the earlier reading, or attempts to synthesize an average/plausible scenario.

### 2.3 Computational Scaling Over Time (Scenario H)
In Scenario H, 5 background events arrive before a targeted calendar+todo rule.

- **CR-LDT V5:** New events are inserted into the persistent graph. Message passing only propagates along connected edges. The 5 distractor events cause 0 rule evaluations and 0 state changes. Compute cost is $O(1)$ relative to total event history.
- **Deterministic Rule Engine:** $O(1)$ hash table lookups; skips unconnected rules instantly.
- **Qwen-Only LLM:** Must ingest all 8 events into its prompt context. As a Local AI Hub runs across days and weeks, the context grows to thousands of tokens, increasing prefill latency and quadratic memory consumption ($O(T^2)$).

---

## 3. Scenario Classification: Where is If/Else Clearly Better?

| Scenario | Classification | Rationale |
|---|:---:|---|
| **A: Waste Collection** | **If/Else is Better** | Fixed 3-condition conjunction. Simple dictionary lookup `if collection and wants and not sent:` is 100x simpler to implement. |
| **B: Appointment Conflict** | **If/Else is Better** | Simple string/datetime inequality check. |
| **C: Device Safety** | **CR-LDT is Superior** | Multi-state lattice transition (`TRUE` $\to$ `CONFLICT`) prevents unsafe autonomous action. |
| **D: Technical Incident** | **CR-LDT is Superior** | Multi-hop deduction distinguishes component degradation without binary system failure. |
| **E: Calendar + Todo** | **If/Else is Better** | Direct cross-database query; no emergent graph deduction required. |
| **F: Missing Information** | **CR-LDT is Superior** | True open-world `UNKNOWN` handling prevents nuisance notifications. |
| **G: Conflicting Sensors** | **CR-LDT is Superior** | Retains competing claims across sources with source provenance. |
| **H: Distractor Robustness** | **If/Else is Better** | Traditional rule filters ignore unrelated keys trivially. |

---

## 4. Conclusion & Deployment Recommendation

The optimal architecture for a proactive Local AI Hub is a **hybrid layered design**:

1. **Layer 1 (Shallow Rules):** Use standard Python `if/else` or simple forward chaining for fixed, shallow preferences (reminders, simple schedules).
2. **Layer 2 (Epistemic Lattice Reasoning - CR-LDT):** Use CR-LDT for multi-source, uncertain, or safety-critical domains where sensor conflicts, partial system degradation, and open-world missing information would cause simpler engines or LLMs to fail.
3. **Layer 3 (Language Interface - Qwen):** Use Qwen strictly for translating natural language into structured graph updates and rendering final proactive explanations to the user.

# ACRE-RW: Hypothesis Provider Ensemble & Candidate Fusion

## 1. Multi-Provider Architecture

ACRE-RW does not rely exclusively on an LLM for hypothesis generation. It utilizes a 5-provider ensemble:

| Provider | Origin / Mechanism | Strengths | Guardrails |
| :--- | :--- | :--- | :--- |
| **Provider A (LLM)** | Qwen / Foundation Model | Semantic interpretation, novel mechanisms | Model output != Evidence |
| **Provider B (Static)** | AST, code dependencies, imports, call graphs | Precise file & symbol localization | Static graph != Runtime truth |
| **Provider C (Runtime)** | Stack traces, test assertions, trace spans | Grounded runtime crash context | Only observes symptoms |
| **Provider D (Git)** | Commit logs, diffs, changed symbols | Identifies temporal regressions | Proximity is heuristic, not proof |
| **Provider E (Prior)** | Historical incident archive & memory | Transfers validated mechanisms | Retains full provenance back-links |

---

## 2. Candidate Fusion & Source Lineage

The `HypothesisPool` fuses overlapping hypotheses proposed by multiple providers while tracking originating lineage:
- When Provider A (LLM) and Provider B (Static) point to the same component, `source_agreement` is upgraded to `HIGH`.
- The system never counts multiple providers as independent proof if they ultimately derive from the same underlying artifact (e.g. LLM quoting a stack trace already ingested by Runtime).

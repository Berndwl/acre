# ACRE-RW: Software Investigator

## 1. Purpose & Separation of Concerns

The **ACRE Software Investigator** specializes in diagnosing software failures, reproducing issues, ranking competing explanations, and isolating root-cause files and symbols.

Crucially:
- **INVESTIGATE** is decoupled from **FIX**.
- The investigator does **not** autonomously patch production code during investigation.
- The output is a structured investigation report and machine-readable `InvestigationPackage`.

---

## 2. Investigation Session Lifecycle

An investigation progresses through discrete epistemic phases:

```text
ISSUE & TELEMETRY
  ↓
Ingest baseline observations (failing tests, error logs)
  ↓
Retrieve subsystem micro-world (Target N <= 25 items)
  ↓
Generate multi-provider hypotheses (LLM, Static, Runtime, Git, Prior)
  ↓
Predict observable differences
  ↓
Select next diagnostic experiment via VOI (Myopic or Lookahead)
  ↓
Execute safely in Sandbox (enforcing zero destructive mutations)
  ↓
Evaluate prediction vs observation
  ↓
Update beliefs & reliability ratings
  ↓
Check Unknown-Unknown monitor
  ↓
Repeat until root-cause localized (CAUSALLY_SUPPORTED) or step budget reached
  ↓
Synthesize 16-section report & export InvestigationPackage
```

---

## 3. White-Box vs. Black-Box Modes

- **White-Box Mode**: The investigator has full access to the codebase, AST-based repository graph, and git commit history.
- **Black-Box Mode**: The investigator has access only to external APIs, executable test runners, service health endpoints, and system logs.

---

## 4. Semantic vs. Anonymized Modes

To separate pretrained semantic priors (e.g. knowing that `PricingCache` handles pricing) from genuine structural causal reasoning, ACRE-RW supports identifier anonymization (e.g. `PricingCache` $\to$ `sym_10`, `tenant_id` $\to$ `sym_11`).

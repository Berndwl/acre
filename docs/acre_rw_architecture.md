# ACRE-RW v0.1: Architecture & Real-World Epistemic Core

## 1. Overview & Research Objective

**ACRE-RW v0.1** transitions ACRE from internally generated toy environments to **unfamiliar real software systems**:
- Real repositories and source code
- Real failing test executions
- Real runtime stack traces, error codes, and OpenTelemetry spans
- Real version changes and git revisions

### The Core Invariant
$$\text{model output} \neq \text{evidence}$$
An LLM saying *"The cache key is probably missing tenant_id"* creates a `HYPOTHESIZED` candidate explanation. It **never** sets truth or state without empirical verification.

---

## 2. Real-World Investigation Architecture

```text
                    REAL REPOSITORY
                          │
            ┌─────────────┼──────────────┐
            │             │              │
            ▼             ▼              ▼
          CODE           TESTS          RUNTIME
                                         │
                                         ▼
                            logs / traces / responses
                                         │
                                         ▼
                              OBSERVATION LAYER
                                         │
                                         ▼
                              PERSISTENT EVENT LOG
                                         │
                                         ▼
                               CONTEXT RETRIEVER
                                         │
                          local investigation world
                               target N <= 25
                                         │
                                         ▼
                       HYPOTHESIS PROVIDER ENSEMBLE
              ┌──────────────┬────────────┬────────────┐
              │              │            │            │
              ▼              ▼            ▼            ▼
             LLM        static analysis  runtime      history
                                         evidence
              └──────────────┬────────────┴────────────┘
                             ▼
                       HYPOTHESIS POOL
                             │
                             ▼
                       EPISTEMIC STATE
                             │
                    ┌────────┴────────┐
                    ▼                 ▼
             PREDICTIVE         SKILL MEMORY
             WORLD MODEL
                    │
                    ▼
             MULTI-STEP VOI
                    │
                    ▼
             NEXT EXPERIMENT
                    │
                    ▼
                EXECUTION (SANDBOX)
                    │
                    ▼
             ACTUAL OUTCOME
                    │
            prediction vs actual
                    │
          ┌─────────┴─────────┐
          ▼                   ▼
      update model        MODEL_MISMATCH
                              │
                              ▼
                    broaden hypotheses
```

---

## 3. Key Subsystems

1. **Software Observations (`SoftwareObservation`)**: Strictly typed empirical events (test runs, HTTP status, stack traces, config flags, trace spans) with provenance and reliability classification (`HIGH`, `MEDIUM`, `LOW`).
2. **Hypothesis Pool (`HypothesisPool`)**: Manages candidate explanations across providers, deduplicates equivalent hypotheses, and tracks source lineage to prevent double-counting.
3. **Multi-Dimensional Epistemic Assessment**: Replaces naive scalar probabilities with 7 separate dimensions: `proposal_priority`, `evidence_sufficiency`, `counterevidence_strength`, `source_agreement`, `predictive_reliability`, `causal_support`, and `reproduction_status`.
4. **Predictive World Model (`PredictiveWorldModel`)**: Emits testable conditional expectations prior to action execution and tracks predictive reliability.
5. **Unknown-Unknown Detection (`HypothesisSpaceMonitor`)**: Recognizes when the current hypothesis space is inadequate and triggers broadening.
6. **Multi-Step VOI Planner (`RealWorldVoiPlanner`)**: Balances information gain, goal progress, action cost, risk, and reversibility using bounded lookahead.
7. **Skill Contracts v2 (`SkillContract`)**: Procedural routines promoted only upon demonstrating success diversity across distinct contexts.
8. **Downstream Coding Agent Package (`InvestigationPackage`)**: Clean separation between `INVESTIGATE` and `FIX`.

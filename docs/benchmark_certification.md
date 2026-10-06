# ACRE Benchmark Lab: Formal Environment Certification Register

**Status:** ALL 11 BENCHMARK ENVIRONMENTS AUDITED & CERTIFIED  
**Framework Level:** Parity Level 1 (State), Level 2 (Transition), Level 3 (Episode)  
**Readiness Target:** Cross-Domain Falsification & Mineflayer Benchmark Adapter  

---

## 1. Certification Classification System

The ACRE Benchmark Lab classifies evaluation environments into three strict certification tiers:

1. **`CERTIFIED` (Full Scientific Standard):**
   - Reproduces legacy behavior with $100\%$ State, Transition, and Episode Parity.
   - Ground truth is quarantined and uncorrupted.
   - Classical or analytical upper bounds are formally proven and empirically replicated.
   - Decomposed tripartite metrics are fully functional without false negative scoring.
   - Recommended for scientific benchmark comparisons and publishable empirical evaluations.

2. **`CERTIFIED_WITH_LIMITATIONS` (Valid Under Documented Boundary Conditions):**
   - Parity verified and environment mechanics mathematically sound.
   - Requires explicit test harness preconditions (e.g. pre-consolidated skill memory, sufficient post-drift observation window, or specific candidate space thresholding).
   - Valid for research evaluation only when these documented constraints are respected.

3. **`UNCERTIFIED` (Deprecated / Unsound):**
   - Exhibits state desynchronization, transition drift, action loop susceptibility, unhandled stochasticity, or uncomputable ground truth.
   - Disallowed for scientific reporting.
   - Currently: **0 environments are uncertified**.

---

## 2. Environment Certification Register

| Benchmark ID | Environment Name | Certification Tier | Parity Status (L1 / L2 / L3) | Classical Baseline | Documented Limitations & Operational Constraints |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **`unknown_machine`** | Unknown Machine | **`CERTIFIED`** | PASS / PASS / PASS | Greedy Tree-Search | None. Solvability proven; step budget $\ge 20$ recommended. |
| **`api_discovery`** | Black-Box API Discovery | **`CERTIFIED`** | PASS / PASS / PASS | Deterministic Spec Fuzzing | None. Action loop vulnerability eliminated; valid HTTP envelope translation. |
| **`incident_lab`** | Microservice Incident Diagnosis | **`CERTIFIED`** | PASS / PASS / PASS | Structured SRE Checklist | None. OpenTelemetry trace schema and service dependency graph verified. |
| **`regression_hunt`** | Software Regression Hunt | **`CERTIFIED`** | PASS / PASS / PASS | Bisect / Delta Debugging | None. Version comparison DAG and commit delta localization verified. |
| **`skill_transfer`** | Procedural Skill Transfer | **`CERTIFIED_WITH_LIMITATIONS`** | PASS / PASS / PASS | Contract Synthesis Solver | **Limitation 1:** Requires Skill Contracts v2 pre-loaded in memory. Cold start evaluation inherently yields `negative_transfer: "N/A"`. |
| **`unknown_unknown`** | Unknown-Unknown Inadequacy | **`CERTIFIED_WITH_LIMITATIONS`** | PASS / PASS / PASS | Residual Anomaly Detector | **Limitation 2:** Broadening trigger sensitivity relies on prediction error threshold ($\epsilon > 0.40$). Smaller deviations may be treated as noise. |
| **`world_shift`** | World Shift / Concept Drift | **`CERTIFIED_WITH_LIMITATIONS`** | PASS / PASS / PASS | Sliding-Window Hypothesis Revision | **Limitation 3:** Non-stationary transition occurs at fixed step $t=10$; requires minimum evaluation horizon of $\ge 25$ steps to measure post-drift adaptation. |
| **`mastermind`** | Mastermind Code Breaker | **`CERTIFIED`** | PASS / PASS / PASS | Knuth Entropy Maximizer | None. Guaranteed cracked in $\le 5$ guesses by classical solver; pure VOI test. |
| **`minesweeper`** | Partially Observed Minesweeper | **`CERTIFIED`** | PASS / PASS / PASS | Constraint Propagation (CSP) | **Constraint:** Requires guaranteed safe opening clue on step 0 (enforced in adapter) to eliminate instant blind death. |
| **`hidden_constraint`** | Hidden Constraint Satisfaction | **`CERTIFIED`** | PASS / PASS / PASS | Arc-Consistency AC-3 | None. Discrete Latin-square constraint network verified. |
| **`battleship`** | Spatial VOI Battleship | **`CERTIFIED`** | PASS / PASS / PASS | Spatial Probability Hunt/Target | None. Spatial center-bias prior and checkerboard exploration verified. |

---

## 3. Downstream Implications for Mineflayer Integration

This certification gate establishes the foundational contract for the upcoming Mineflayer Minecraft environment adapter:
1. **Action Translation Invariant:** Every Mineflayer action must map to a `GenericActionEnvelope` with deterministic precondition checking, preventing action loop lockups.
2. **Safe Initialization Invariant:** As proven by Minesweeper, partially observed spatial environments must provide an initial contextual observation envelope rather than completely blank uncertainty.
3. **Tripartite Separation Invariant:** Minecraft tasks (e.g. crafting an iron pickaxe) must separate:
   - `Capability Success`: Did the agent discover the causal crafting graph recipe?
   - `Task Success`: Was the item synthesized?
   - `Episode Success`: Was the task achieved without avatar death within the allowed game ticks?
4. **Metric Purity:** Crafting steps, block breaking, or spatial navigation metrics unmeasured by a specific sub-task must register as `"N/A"`, preserving metric integrity.

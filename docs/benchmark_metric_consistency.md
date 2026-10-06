# ACRE Benchmark Lab: Metric Consistency & Schema Reference

**Document Version:** 1.0  
**Context:** Quality Assurance & Metric Hygiene Specification  
**Status:** FROZEN  

---

## 1. The False Zero Invariant

In prior benchmark runs, non-applicable metrics were frequently recorded as `0` or `0.0`. For example:
- `unknown_unknown_recovered: 0.0` in Mastermind (which has no unknown-unknown candidate exhaustion).
- `concept_drift_adapted: 0.0` in Battleship (which is stationary).
- `negative_transfer: 0.0` during cold-start evaluation (where no prior memory existed to transfer).

This created false impressions of failure across evaluation dashboards, skewing automated regression checks and meta-analyses.

### The Immutable Rule:
> **If a capability or variable is not evaluated within a benchmark domain or episode condition, its value MUST be recorded strictly as the string `"N/A"`. It must NEVER be defaulted to `0`, `0.0`, or `False`.**

---

## 2. Canonical Benchmark Metric Dictionary

| Metric Name | Type | Range | Higher Better | Unit | N/A Condition | Definition |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **`episode_success`** | SUCCESS | `{True, False}` | True | boolean | *Never N/A* | Episode satisfied domain task within step horizon without fatal hazards. |
| **`task_success`** | SUCCESS | `{True, False}` | True | boolean | *Never N/A* | Domain end goal achieved regardless of step count. |
| **`capability_success`**| CAPABILITY | `{True, False}` | True | boolean | *Never N/A* | Specific cognitive capability verified (rule discovered, drift adapted, etc.). |
| **`goal_progress`** | PROGRESS | $[0.0, 1.0]$ | True | fraction | *Never N/A* | Continuous normalized progress toward end goal. |
| **`knowledge_before_timeout`** | CAPABILITY | `{True, False}` | True | boolean | *Never N/A* | True if agent discovered ground truth prior to step budget expiration. |
| **`invalid_actions_count`** | COST | $[0, +\infty)$ | False | count | *Never N/A* | Number of illegal, malformed, or precondition-violating actions attempted. |
| **`mechanic_recovery`** | CAPABILITY | $[0.0, 1.0]$ | True | fraction | Domain does not test latent mechanics | Proportion of hidden causal rules inferred by agent. |
| **`prediction_accuracy`**| CAPABILITY | $[0.0, 1.0]$ | True | fraction | Agent made 0 forecasts | Proportion of transition/observation predictions matching ground truth. |
| **`voi_regret`** | EFFICIENCY | $[0.0, +\infty)$ | False | score | Oracle distribution uncomputable | Difference between theoretical optimal VOI and agent probe VOI. |
| **`unknown_unknown_recovered`**| CAPABILITY | `{True, False}` | True | boolean | Domain has no unknown-unknowns | True if agent expanded hypothesis space upon encountering surprise. |
| **`concept_drift_adapted`** | CAPABILITY | `{True, False}` | True | boolean | Domain is stationary | True if agent revised its world model after environmental shift. |
| **`negative_transfer`** | ROBUSTNESS | $[-1.0, 1.0]$ | False | score | Cold start evaluation | Degradation in score when initializing from prior task memory. |

---

## 3. Failure Taxonomy v2 Reference (Disallowing UNKNOWN)

Every failed episode (`episode_success == False`) is classified into exactly one mutually exclusive failure category:

1. **`INVALID_ACTION_SELECTION`:**
   - *Condition:* Agent selected an action target or parameter that does not exist in `available_actions()`.
   - *Significance:* Identifies action space hallucination or exploration out of bounds.

2. **`ACTION_TRANSLATION_FAILURE`:**
   - *Condition:* Environment action adapter failed to map the agent's GenericActionEnvelope into a valid environment primitive.
   - *Significance:* Flags adapter layer integration bugs.

3. **`STEP_BUDGET_EXHAUSTED`:**
   - *Condition:* Episode reached maximum allowed steps while `knowledge_before_timeout == True` or `goal_progress > 0.20`.
   - *Significance:* Epistemic model was functioning, but the agent was step-starved.

4. **`PREMATURE_TERMINATION`:**
   - *Condition:* Environment terminated in an unrecoverable failure state before horizon exhaustion (e.g. mine detonation in Minesweeper, fatal test crash, or incorrect submission in sudden-death mode).
   - *Significance:* Action hazard triggered.

5. **`EPISTEMIC_CONVERGENCE_FAILURE`:**
   - *Condition:* Agent executed experiments up to timeout but failed to converge on the correct hypothesis or rule.
   - *Significance:* Pure epistemic failure (suboptimal VOI exploration, poor probe selection).

6. **`ENVIRONMENT_FAULT`:**
   - *Condition:* The simulation environment encountered an unhandled exception, syntax error, or internal state invariant violation.
   - *Significance:* Infrastructure defect.

7. **`FALSE_NEGATIVE_SCORING`:**
   - *Condition:* The agent achieved the capability or task, but an overly rigid heuristic scorer assigned zero.
   - *Significance:* Metric definition discrepancy.

8. **`NEGATIVE_TRANSFER`:**
   - *Condition:* Prior memory or skill contracts actively harmed performance compared to fresh cold-start exploration.
   - *Significance:* Epistemic interference.

> **Zero UNKNOWN Invariant:** The category `UNKNOWN` has been purged from the schema. Any pipeline attempting to log `UNKNOWN` raises an immediate validation assertion error.

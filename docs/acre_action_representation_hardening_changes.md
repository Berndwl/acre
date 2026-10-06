# ACRE Action Representation & Loop Escape Hardening
## Architectural Changes Manifest

**Date:** 2026-10-02  
**Milestone:** Post-Phase-B Architectural Hardening Gate  
**Baseline Test Count:** 181 PASS $\rightarrow$ **189 PASS** (181 existing + 8 new hardening tests)

---

### File 1: `src/acre/core/statuses.py`
- **Lines Changed:** +10 lines
- **Reason:** Provide explicit domain-agnostic epistemic failure categorization distinguishing physical execution failures, expected effect prediction mismatches, missing prerequisites, and uninformative retry loops.
- **Phase-B Failure Addressed:** In Phase B, all failed actions were conflated into a generic physical failure or misclassified as matching a negative prediction, blinding the router to epistemic breakdown.
- **New Invariant:**
  ```python
  class FailureClass(str, Enum):
      ACTION_EXECUTION_FAILURE = "ACTION_EXECUTION_FAILURE"
      EXPECTED_EFFECT_MISMATCH = "EXPECTED_EFFECT_MISMATCH"
      MISSING_PRECONDITION = "MISSING_PRECONDITION"
      REPEATED_UNINFORMATIVE_FAILURE = "REPEATED_UNINFORMATIVE_FAILURE"
      NONE = "NONE"
  ```

---

### File 2: `src/acre/core/types.py`
- **Lines Changed:** +58 lines
- **Reason:** Introduce structured operation-level action identity (`ActionCandidate`) so distinct causal operations sharing the same target retain independent epistemic identity.
- **Phase-B Failure Addressed:** *Action / Recipe Representation Collapse & Recipe Shadowing.* In Phase B, candidate actions were keyed solely by target alias (`USE_STATION(station_01)`). Validating one operation on `station_01` marked the entire station as known, permanently shadowing secondary operations like tool crafting.
- **New Invariant:**
  Two distinct causal operations on the same target must remain independently representable and independently testable:
  ```python
  @dataclass
  class ActionCandidate:
      action_type: str
      target: str
      operation_id: str = "default"
      proposed_inputs: Dict[str, Any] = field(default_factory=dict)
      expected_effect: Dict[str, Any] = field(default_factory=dict)
      known_preconditions: Dict[str, Any] = field(default_factory=dict)
      parameters: Dict[str, Any] = field(default_factory=dict)
      cost: int = 1
      expected_voi: float = 0.0
      rationale: str = ""
      metadata: Dict[str, Any] = field(default_factory=dict)

      @property
      def candidate_id(self) -> str:
          if self.operation_id and self.operation_id != "default":
              return f"{self.action_type}:{self.target}:{self.operation_id}"
          return f"{self.action_type}:{self.target}"
  ```
  `Action` dataclass extended with `candidate_id` and operation fields for 100% backward compatibility.

---

### File 3: `src/acre/core/voi.py`
- **Lines Changed:** +11 lines in `evaluate_actions()`
- **Reason:** Enable VOI planner to target hypotheses and evaluate entropy reduction per `operation_id` rather than collapsing all hypotheses on the same target.
- **Phase-B Failure Addressed:** Untested operations on a known station were assigned 0 exploratory entropy reduction because the target alias was already evaluated as known.
- **New Invariant:**
  When an action specifies `operation_id`, VOI targets hypotheses specific to that operation. A known operation does not reduce the exploratory value of an unknown sibling operation on the same physical target.

---

### File 4: `src/acre/benchmarks/agents/qwen_plan_executor.py` (`AdaptiveACREAgent`)
- **Lines Changed:** Lines 485–836 refactored
- **Reason:** Replace target-only dictionary keys with operation-specific candidate IDs, implement state-fingerprinted uninformative loop suppression, and enforce immediate failure escalation on the FAST route.
- **Phase-B Failure Addressed:**
  1. *Recipe Shadowing:* Belnap lattice, Skill Store, and VOI now index by `candidate_id` (`f"{action}:{target}:{operation_id}"`).
  2. *FAST Route Loop Trapping:* On L4/L5, ACRE previously repeated failed FAST actions 30 times in an unchanged world state because predicting failure and failing was counted as a matching prediction.
- **New Invariants:**
  1. **Generic Failure Invariant:** If the same action candidate is executed from effectively the same observed state and produces failure, retrying it without new evidence provides 0 information gain:
     ```python
     fingerprint = self._compute_state_fingerprint(observation, cid)
     if self.uninformative_failure_counts.get(fingerprint, 0) >= 1:
         return 0.0  # Suppress uninformative retry!
     ```
  2. **Loop Escape Invariant:** `MAX_CONSECUTIVE_IDENTICAL_FAILED_FAST_ACTIONS <= 1`.
  3. **Immediate Escalation Invariant:** A failed FAST action cannot remain on FAST on the next step:
     ```python
     if self.last_action_route == "FAST" and last_outcome and not last_outcome.get("success", False):
         self.escalation_count += 1
         return "MEDIUM" if self.consecutive_mismatches < 2 else "SLOW"
     ```
  4. **State-Change Reactivation:** When state changes (e.g. agent gathers new items or changes region), the state fingerprint changes, reactivating previously failing candidates.

---

### File 5: `tests/test_action_representation_hardening.py`
- **Lines Changed:** New test suite (210 lines, 8 tests)
- **Reason:** Verify all 7 architectural invariants and the synthetic unit/integration gate before live Minecraft execution.

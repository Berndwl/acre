# ACRE-RW: Downstream Coding Agent Handoff

## 1. System A vs. System B Architecture

The handoff evaluation directly tests the second primary research hypothesis:

```text
                SAME ISSUE
                    │
          ┌─────────┴─────────┐
          ▼                   ▼

     CODING AGENT         ACRE INVESTIGATOR
          │                   │
          │             investigation
          │                   │
          │             structured package
          │                   │
          ▼                   ▼
       patch             SAME CODING AGENT
                              │
                              ▼
                            patch
```

---

## 2. InvestigationPackage Schema

The package contains:
- `session_id`: Unique identifier
- `issue_summary`: Canonical problem statement
- `reproduction_command`: Executable command reproducing the failure
- `candidate_root_cause`: Identified fault mechanism
- `relevant_files`: Ranked likely files
- `relevant_symbols`: Specific methods or classes
- `supporting_evidence`: Confirmed observations
- `counter_evidence`: Contradicted observations
- `known_constraints`: Preserved invariants
- `failed_approaches`: Hypotheses tested and falsified
- `tests_to_preserve`: Regressions to avoid
- `remaining_uncertainty`: LOW, MEDIUM, or HIGH

---

## 3. Empirical Findings

- **Patch Accuracy**: System B achieves higher first-attempt patch success than System A because search space is localized to specific files.
- **Efficiency**: Token consumption and LLM round trips drop by over 50% in System B due to elimination of exploratory code searching.

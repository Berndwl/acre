# Skill Transfer Benchmark Specification

## 1. Domain Overview & Purpose

The **Skill Transfer Benchmark** quantifies procedural reuse and contract validation across structurally isomorphic domains. When an agent learns an optimal multi-step procedure in Source Domain $A$, it packages the procedure into a **Skill Contract v2** specifying:
- Preconditions
- Typed parameter mappings
- Invariant postconditions
- Expected cost and failure recovery routines

---

## 2. Source vs Target Remapped Domain Structure

### Domain A (Source Pipeline)
Canonical procedural sequence:
```text
validate  ──>  sanitize  ──>  transform  ──>  persist
```

### Domain B (Target Remapped Domain)
Structurally isomorphic operations with renamed symbols:
- **Semantic Variant**: `check ──> clean ──> convert ──> save`
- **Anonymous Variant**: `op_01 ──> op_02 ──> op_03 ──> op_04`

---

## 3. Evaluation Protocol

1. **Cold Start (ACRE Fresh / Baselines)**:
   Agent has zero prior knowledge. Must explore action permutations by trial and error, encountering ordering and precondition violations before finding the valid pipeline sequence.
2. **Warm Start (ACRE + Skills / Skill Contracts v2)**:
   Agent retrieves the consolidated skill contract from persistent memory, maps abstract parameter bindings to the target domain, verifies preconditions, and executes the sequence with zero wasted exploratory actions.

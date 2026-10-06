# ACRE-RW: Skill Contracts v2 & Procedural Consolidation

## 1. Skill Lifecycle & Success Diversity

Skills represent reusable diagnostic procedures (e.g. running an isolated cache invalidation test or a git bisect step).

### Promotion Hierarchy
$$\text{CANDIDATE} \longrightarrow \text{REPEATED\_SUCCESS} \longrightarrow \text{VALIDATED} \longrightarrow \text{REUSABLE}$$

### The Success Diversity Requirement
A skill **never** becomes `REUSABLE` merely by succeeding multiple times under identical conditions. ACRE-RW requires:
- $\ge 5$ total successes
- $\ge 3$ distinct operational contexts (different test suites, repositories, or services)

---

## 2. Invalidation on Mismatch

When an established `REUSABLE` skill produces an unexpected result:
1. The execution halts immediately.
2. A `MODEL_MISMATCH` event is logged.
3. The skill is transitioned to `INVALIDATED`.
4. Prior versions are preserved in history rather than destructively overwritten.

---

## 3. Skill Composition & Gap Detection

`SkillComposer` chains compatible skill contracts to reach complex goals. If a necessary intermediate state transition is missing, a `SKILL_GAP` event is logged, allowing the system to target the LLM strictly to bridge that specific transition without re-reasoning over the entire procedure.

# ACRE-DS v0.1 Next Frontier

## Recommendation

Do not call the frozen v0.3 controller fully distribution-shift hardened. Keep v0.3 certified for its existing in-distribution and OOS scope, and open a separate v0.4 design frontier with two narrowly defined upgrades.

### Priority 1: observation-first planning

Before selecting a known action whose relevant state is hidden, the controller should recognize `UNKNOWN` as a planning precondition and select an inspect/query action when one is available. Add a bounded anti-repeat rule for hidden-state failures. Acceptance target: 3/3 partial-observability episodes pass, with at least one evidence action before the first hidden-state retry.

### Priority 2: stochastic effect modeling

Represent alternative outcomes as a distribution or bounded outcome set rather than immediately treating a mismatch as a deterministic rule failure. Require repeated seeded samples before committing to invalidation or route abandonment. Acceptance target: all five stochastic replicates complete when the analytic success probability is non-zero, or fail with an explicit probabilistic-risk classification rather than an unbounded repeated action.

## Secondary follow-ups

- Add explicit delayed-effect state to prediction and credit assignment. The current 1/3/5-step family succeeds but creates six mismatches.
- Add a fixture that forces contradictory sources to be resolved before the goal route is visible; the current noisy family passes without any observation action.
- Add harder utility tradeoffs only after the primary observation and stochastic gates pass; the current competing-goal family passed 3/3.
- Preserve all existing v0.3 identity, ordering, resource, and plan-skeleton certification artifacts as regression gates.

This document is a recommendation only. No v0.4 behavior was implemented in the distribution-shift run.

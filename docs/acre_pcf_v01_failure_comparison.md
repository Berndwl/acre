# PCF Failure Comparison

| Property | Failure 1 | Failure 2 |
|---|---|---|
| Goal | order_026 | order_118 |
| First causal failure | executed-count PlanNode satisfaction suppressed re-order_G after B was consumed | benchmark horizon ended while goal was one day old |
| Valid benchmark | Yes | No, right-censored at day 365 |
| Persistent-only | No: the defect is local to state/effect handling | No |
| Better candidate | Yes, order_G was generated but masked | No action can overcome evaluator termination |
| Reproducible | 4/4 fresh seeds | deterministic censoring condition |
| Primary class | PLAN_COMPOSITION_FAILURE | BENCHMARK_INVALID |
| Same root | No | No |

There is no shared root between the two baseline failures. Failure 1 nevertheless meets the PCF threshold through repeated fresh reproductions and a minimal state reproduction, so one narrow repair was justified.

# ACRE-GDC v0.3 — Architecture and Capability Status

## New composition layer

The v0.3 layer is intentionally a plan skeleton, not a general-purpose planner. `GoalRelevanceEngine.build_plan_skeleton()` expands the known operation graph from the goal, propagates required quantities, records predecessor edges, and recomputes node readiness from the current observation and execution counts.

Each node has:

- operation and candidate identity;
- required inputs and produced outputs;
- predecessor dependencies;
- required and completed run counts;
- `READY`, `BLOCKED`, or `SATISFIED` status;
- blocking reasons.

`AdaptiveACREAgent` uses this state as a policy gate. A blocked node receives no executable score, a satisfied node is suppressed, and a ready node is preferred. Mine actions that acquire a missing predecessor are explicitly marked as prerequisite acquisition.

## Capability matrix

| Capability | v0.3 status | Evidence |
|---|---|---|
| Canonical identity | Supported | unchanged canonical identity suite |
| Goal relevance | Supported | v0.2 baseline retained |
| Goal frontier | Supported | A–F paired traces |
| Known-chain execution | Supported | E passes |
| Operation coverage | Supported | v0.2 Gate 1 audit |
| Dynamic repair | Supported | D passes with fewer steps/calls |
| Quantity expansion | Supported in plan skeleton | C exposes repeated producer demand |
| Partial-order readiness | Supported for tested ordering gate | C has 0 ordering violations and 0 blocked selections |
| Resource conflict accounting | Partial | shared consumers are recorded, but source capacity is not yet explicit |
| Deep chain completion | Not supported | C remains unsuccessful within 60 steps |

## Deliberate boundaries

The layer does not invent unknown recipes, perform arbitrary search, or assume an infinite resource source. It makes known causal structure executable and observable. The next architectural increment is an explicit resource-availability/capacity model tied to adapter state, not a broader planner.


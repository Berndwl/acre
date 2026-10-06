# ACRE-GDC v0.3 — Out-of-Sample Hardening Protocol

## Freeze

The OOS run used frozen ACRE-GDC v0.3. No architecture, weights, scoring heuristics, candidate rules, or benchmark-specific exceptions were changed after certification.

## Pre-run validity gate

All scenarios were generated and frozen before agent outcomes were observed. An evaluator-side deterministic proof checked that the goal was reachable, the required operations existed, source resources were obtainable, adapter actions were covered, and the oracle route completed. All 21 scenarios passed this gate.

## OOS matrix

| Family | Episodes | Seeds | Main variation |
|---|---:|---|---|
| Longer depth | 3 | 601–603 | causal depth 6, 8, 10 |
| Branching prerequisites | 3 | 611–613 | two required unfinished branches |
| Multiple valid routes | 3 | 621–623 | two valid routes to one goal |
| Scarcity | 3 | 631–633 | exact, slack, and unknown-capacity finite sources |
| Deceptive branch | 3 | 641–643 | valid high-confidence irrelevant branch |
| World-shift reroute | 3 | 651–653 | route A disabled, route B remains feasible |
| Partial-knowledge cold start | 3 | 661–663 | memory withheld from ACRE |

Primary system: `ACRE-GDC-v0.3`. No old controller sweep was run across OOS families. All seeds are outside the development seed ranges.

## Required metrics

Each episode records validity, success, steps, calls, tokens, causal depth, branch and route counts, world shifts, resource margins, ordering violations, blocked selections, hoarding, goal-relevant action rate, repair actions, stale-path actions, plan recomputations, final frontier distance, and failure class.


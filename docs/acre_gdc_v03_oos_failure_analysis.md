# ACRE-GDC v0.3 — OOS Failure Analysis

## Observed failures

No valid OOS episode failed. Therefore there is no reproducible OOS failure mechanism from which to justify a new architecture version.

## Stress cases that completed

- Depth 10 completed without ordering violations.
- Two independent prerequisite branches were both completed.
- Multiple valid routes were handled without oscillation.
- Exact finite source budgets completed without overconsumption.
- Deceptive high-confidence branches were ignored.
- All three route-reroute cases recovered after route A was invalidated and completed through route B.
- Partial-knowledge cold starts completed with zero persistent memory.

The route-reroute traces do contain expected failed attempts against the invalidated route before switching. These are not classified as benchmark or architecture failures because the goal was completed, the alternative route was selected, and no blocked candidate was selected. They are evidence of recovery behavior rather than a failed episode.

## Attribution discipline

Because every scenario passed evaluator feasibility certification and every episode succeeded, no entries are present in the failure taxonomy. The absence of failure is bounded evidence: it supports the tested generalization envelope, not unrestricted general planning.


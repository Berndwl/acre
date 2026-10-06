# ACRE-GDC — Goal Frontier Analysis

## Frontier behavior

The canonical evaluator recomputes the frontier from the canonical observation
and scenario namespace. It does not alter policy selection. In the successful
L2 pairs, GDC remains in `REGIME_A_KNOWN_PATH` for all five actions and selects
the same causal chain: mine the carrier twice, transform, craft the tool, and
mine the goal block. The evaluator sees the physical goal drop, while the
agent reasons over the canonical goal alias.

For C, GDC begins with 18 `REGIME_A_KNOWN_PATH` actions, then reaches
`REGIME_C_NO_PATH` for the remaining 42 steps. For D it begins with 10 known
path actions, then reaches no-path mode for the remaining 35 steps after the
world shift. This is useful evidence: the identity repair makes the frontier
visible, but does not fabricate a route when the operation graph lacks the
required final mechanic.

## Representative frontier trace

Test A GDC has evaluator frontier-distance progression `3 → 3 → 2 → 1 → 0`:
the first two mines establish the carrier quantity, then transform, tool craft,
and final mine each advance the causal chain. The selected actions are all
`GOAL_FRONTIER_EXECUTION`; the old trace
uses `EPISTEMIC_VOI` for all 30 actions and never exposes a useful canonical
frontier.

## Identity evidence

Warm traces record identity migrations, for example:

- `brick → item_01`
- `clay_ball → item_03`
- `diamond_pickaxe → tool_01`
- `phantom_membrane → item_04`

Cold start F has no warm-memory migrations, yet still succeeds because the
scenario adapter supplies the canonical alias map to live observations and
candidate generation.

## Boundary

The frontier metric is canonical and symmetric. It counts an action as
goal-relevant only when the action or operation is on the oracle/canonical
goal path; successful but irrelevant resource collection is not reclassified
as progress. The metric therefore distinguishes “canonical identity repaired”
from “full causal chain completed.”

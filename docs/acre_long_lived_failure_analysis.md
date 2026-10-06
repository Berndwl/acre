# Long-Lived Failure Analysis

The dominant reproducible failure is `GOAL_RESIDUE_FAILURE`, with `PERSISTENCE_INTERFERENCE` as the mechanism. After the first order succeeds, the next goal inherits prior PlanSkeleton execution counts and related plan state. In the integrated run the first causally important bad decision is a `RESERVE_STOCK:reserve_B` selection while the current inventory is zero; subsequent `insufficient_stock` outcomes repeat until the goal deadline expires. Telemetry shows old plan nodes marked satisfied for the new goal.

This is not evidence that all historical causal knowledge is stale. It is evidence that goal lifecycle state and plan execution history are not cleanly scoped across a long-lived sequence of goals. No core repair was applied during the gate. See `prediction_mismatches.csv`, `dynamic_repairs.csv`, `failure_modes.csv` and the chunked traces.

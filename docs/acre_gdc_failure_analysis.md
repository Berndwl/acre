# ACRE-GDC — Failure Analysis

## Test C — L4 deep chain

GDC executes the known prefix and reaches intermediate components, including
`phantom_membrane`, but the first decisive failed operation is the assemble
operation at step 10: the live worker reports a missing `totem_of_undying`.
The frontier remains non-empty through step 18, then the controller enters
`REGIME_C_NO_PATH` for the remaining 42 steps. This is an operation-coverage /
chain-completeness failure, not an alias-namespace failure.

## Test D — world shift

The shift is injected at step 6 and increases the requirement from two to
three units. GDC detects the shift boundary operationally at step 6 and still
executes the current frontier action, but the later synthesis attempt fails at
step 8 because `flint` is missing. The trace then shows 10 known-path actions
followed by 35 no-path/global-exploration actions. The corrected
`world_shift_path_repair.csv` records `frontier_repaired=False`,
`recovery_steps=0`, and `goal_achieved_after_shift=False` for GDC. The earlier
optimistic repair values are superseded and must not be used.

## Baseline failures

The old controller is consistently driven by epistemic VOI. In A, B, and E it
repeatedly mines known blocks after the causal prefix; in F it exhibits the
explicit `SURPLUS_RESOURCE_HOARDING` classification. The old controller has
zero frontier executions across all 225 actions.

## Remaining engineering work

1. Extend operation/recipe coverage for the missing L4 assemble chain.
2. Add post-world-shift quantity invalidation and route repair that recomputes
   the missing inputs rather than continuing the pre-shift plan.
3. Keep the canonical identity tests as a guard while expanding those
   mechanics; do not relax the paired hash or live-backend checks.

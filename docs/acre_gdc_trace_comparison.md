# ACRE-GDC — Representative Trace Comparison

## Test A: canonical identity repair

| Step | Old controller | GDC |
|---:|---|---|
| 1–2 | mines carrier block | mines carrier block |
| 3 | transforms | transforms |
| 4 | repeats a depleted block; fails | crafts tool |
| 5 onward | epistemic mining/movement loop | mines goal block; goal achieved |

Old fails first at step 4 with `Block missing` and remains in
`REGIME_C_NO_PATH`. GDC reaches the physical `phantom_membrane` drop at step 5,
which is recognized as canonical `item_04`.

## Test E: distractor

The old trace attempts the irrelevant recipe at step 15 and continues mining.
GDC suppresses the distractor by staying on the known goal frontier and reaches
the goal in five steps.

## Test C: deep-chain boundary

Both agents fail the scenario, but their traces differ materially. Old remains
epistemic for all 60 steps. GDC follows the causal prefix, obtains several
intermediate components, fails the missing final assemble input at step 10,
and only then falls back to global exploration. This is progress plus an
honest remaining gap, not a false pass.

## Test D: shift boundary

Before the shift, GDC follows the known path. At the step-6 injection it keeps
the frontier visible, but the subsequent synthesis path cannot supply `flint`.
The final trace does not show recovery or goal completion; the CSV and this
document deliberately record that negative result.

## Trace integrity

Every current trace is JSONL with the same run ID and GDC version as the CSV
artifacts. The paired runner uses the same scenario object and deep-copied
warm memory for old and GDC; the resulting scenario and memory hashes match
for all six pairs.

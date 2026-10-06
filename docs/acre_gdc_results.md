# ACRE-GDC v0.1.1 — A–F Validation Results

## Run identity

- Run ID: `gdc-20261003T145910Z`
- Timestamp: `2026-10-03T14:59:10.192370+00:00`
- Version: `ACRE-GDC-v0.1.1-canonical-identity`
- Backend: live Mineflayer at `127.0.0.1:25565`; no simulator fallback
- Output: 13 canonical CSV files, 12 episode traces, and 6 paired scenarios

## Paired outcome

| Test | Old | GDC | Old steps | GDC steps | GDC verdict |
|---|---:|---:|---:|---:|---|
| A — L2 persistence family 401 | fail | pass | 30 | 5 | superior |
| B — L2 persistence family 402 | fail | pass | 30 | 5 | superior |
| C — L4 deep chain | fail | fail | 60 | 60 | unresolved chain gap |
| D — L3 world shift | fail | fail | 45 | 45 | unresolved post-shift gap |
| E — distractor suppression | fail | pass | 30 | 5 | superior |
| F — cold start | fail | pass | 30 | 5 | superior |

GDC solved 4/6 scenarios; the old controller solved 0/6. Across all pairs,
steps fell from 225 to 125 (44.4% fewer). Across the four solved pairs,
steps fell from 120 to 20 (83.3% fewer).

## Aggregate telemetry

- Canonical memory hash matched within every pair: 6/6.
- Scenario hashes were stable within every pair: 6/6.
- Old safe-action-hoarding: 61/225 actions (27.1% weighted); GDC: 0/125.
- Weighted goal-relevant action rate: old 12.4%; GDC 16.0%.
- LLM calls: old 75; GDC 11.
- GDC decision reasons: 41 goal-frontier executions, 2 path-gap experiments,
  and 77 global epistemic explorations. The latter are concentrated in the
  unresolved tails of C and D.

## Interpretation

The canonical identity repair is validated for the former L2 persistence
failure, the second L2 family, distractor suppression, and cold start. It
connects physical drops such as `phantom_membrane` to canonical targets such as
`item_04`, while retaining physical inventory for diagnostics.

The result is not a blanket claim that every causal chain is solved. C and D
expose remaining operation-coverage and post-invalidation planning gaps; see
the failure and trace documents.

## Reproducibility and stale-artifact protection

`episodes.csv`, `paired_old_vs_gdc.csv`, `scenario_hashes.csv`, frontier and
relevance telemetry, failure tables, provenance, and LLM-call records all carry
the run ID, UTC timestamp, and GDC version. The canonical output directory is
considered valid only when it contains 12 episodes, 6 pairs, matching pair
hashes, and the same provenance tuple throughout.

Focused regression tests: 14 passed. The full repository suite remains blocked
by the pre-existing Python environment mismatch (Torch DLL, NumPy ABI,
Pydantic core/FastAPI collection failures), not by this change.

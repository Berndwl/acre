# ACRE-DS v0.1 Belief and Evidence Analysis

## Aggregate state

Across 20 valid episodes, the recorded belief metrics were:

| Metric | Result |
|---|---:|
| Belief revisions | 0 |
| Belief churn | 0 |
| Belief flips | 0 |
| False invalidation rate | 0 |
| Evidence actions per correct revision | 0.0 (no correct revisions occurred) |
| Observation/VOI actions | 0 |

The controller entered the fixture with validated operation contracts, so normal successful paths required no belief revision. This is useful as a stability result, but it also means the gate exercised the boundary between “known skill works” and “known skill must be revised” more than it exercised rich Belnap transitions.

## Family interpretation

- Stochastic failure produced an effect mismatch without belief revision: the controller remained overconfident in a deterministic contract.
- Noisy/conflicting evidence was logged with source labels, but the primary route did not require an observation action; therefore conflict-resolution behavior was not strongly activated.
- Delays caused prediction mismatches while preserving the existing operation identity; this is a temporal belief/prediction issue rather than identity collapse.
- Partial observability failed before an evidence action was selected, showing that observation planning is upstream of belief revision.
- Drift passed without recorded churn because the available route remained executable under the injected changes; this is a robustness result, not proof that context-conditioned beliefs are implemented.
- Competing goals passed because the controller selected the route that preserved brick; the current result does not establish general utility composition across arbitrary tradeoffs.

## Data sources

Per-step transitions are in `belief_transitions.csv`. Source provenance and conflict payloads are in `observation_sources.csv`. Prediction-level mismatches are in `prediction_mismatches.csv`.

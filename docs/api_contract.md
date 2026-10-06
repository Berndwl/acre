# ACRE Use-Case API Contract

## Generic loop

`observe → model → decide → action → result → revise`

## Endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | `/v1/use-cases` | Catalog of ten simulators |
| POST | `/v1/sessions` | Create a session with `use_case`, `seed`, `preset` |
| GET | `/v1/sessions/{id}` | Current state; `ground_truth=true` is optional for inspection |
| POST | `/v1/sessions/{id}/step` | Decide and execute once; `action` can be supplied for manual control |
| POST | `/v1/sessions/{id}/run` | Run a bounded number of generic steps |
| POST | `/v1/sessions/{id}/reset` | Reset scenario state |
| POST | `/v1/sessions/{id}/inject` | Inject an operator-visible event |
| POST | `/v1/observe` | Generic observation request |
| POST | `/v1/decide` | Generic decision request |
| POST | `/v1/decisions/{decision_id}/result` | Submit an action result |

Decision responses contain `decision_id`, `mode`, `action`, `expected_effects`, `reason`, `uncertainties`, `goal_frontier` and `alternatives`. Result responses contain `status`, `actual_result`, `observations`, `goal_frontier` and `goal_satisfied`.

## Status values

`completed`, `failed`, `partial`. A goal may remain open after a completed action; execution is not treated as goal satisfaction.

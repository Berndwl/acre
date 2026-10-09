# Migrating the unreleased v2 alpha to Goals

Repository and release metadata contain no released/tagged `/v2` product API.
The local alpha is therefore not mounted or advertised by the canonical app.
No compatibility runtime is required.

| Alpha concept | Public v1.1 destination |
|---|---|
| `POST /v2/runs` for long-lived adaptive work | `POST /v1/goals` |
| `/v2/runs/{id}/frontier` | `/v1/goals/{id}/frontier` |
| `/v2/runs/{id}/plan` | `/v1/goals/{id}/plan` |
| `/v2/runs/{id}/hypotheses` | `/v1/goals/{id}/hypotheses` |
| `/v2/knowledge` | shared internal store plus `/v1/goals/{id}/knowledge` |
| `/v2/skills` | shared internal store plus Goal-scoped view/validation |
| `POST /v2/events` | `POST /v1/goals/events` |
| v2 action execution | existing `/v1/runs` and `/v1/actions` |

The old generic loop was deliberately split. `GoalController` owns persistent
reconciliation and scheduling; `DeveloperPlatformRuntime` remains the only
capability execution engine. Historical v2 benchmark code is retained as
research evidence but is not a public product surface.

Development databases from the alpha are not auto-migrated because the alpha
was never released. The pre-refactor inventory is in
`docs/api/v2-goals-inventory.md`; a future importer can deterministically map a
v2 snapshot to a Goal while preserving `legacy_v2_id` if a local installation
needs it.

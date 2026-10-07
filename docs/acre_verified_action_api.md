# ACRE Verified Action API

`/v1/next` still decides **what** should happen. The action API owns **prepare → execute → observe → verify → repair**. It is not a second decision engine.

## Prepare

`POST /v1/actions/prepare` validates arguments, checks registered preconditions, creates expected effects and a verification plan, and assigns an idempotency key. It never executes.

```json
{
  "decision_id": "dec_123",
  "capability": "calendar.create_event",
  "arguments": {"title": "Lunch", "start": "2026-10-08T12:30:00+02:00"},
  "observed_state": {"time_available": true},
  "dry_run": false
}
```

## Execute

`POST /v1/actions/{id}/execute` accepts only READY actions. The normal response status is `EXECUTED_UNVERIFIED`; a lost response produces `EXECUTION_OUTCOME_UNKNOWN`. Executor fields such as `success: true` or `verified: true` cannot set verified status.

## Verify

`POST /v1/actions/{id}/verify` reads only the declared goal-relevant effects. It reports `VERIFIED_SUCCESS`, `VERIFIED_PARTIAL` or `VERIFIED_FAILURE`. Observation provenance is `ENVIRONMENT_OBSERVATION`; satisfied postconditions flow to decision history as `VERIFIED_CURRENT_RESULT`.

## Repair and rollback

`POST /v1/actions/{id}/repair` targets failed effects. `PREPARE_ONLY` is the default; `EXECUTE` runs the bounded controlled repair. Repeated identical no-progress state abstains. Rollback is exposed only where reversibility was explicitly registered.

Convenience routes:

- `GET /v1/actions/{id}`
- `POST /v1/preconditions/check`
- `POST /v1/effects/verify`
- `GET /v1/verified-actions/latest`
- `/verified-action-lab`


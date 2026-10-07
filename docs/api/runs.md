# Runs

`POST /v1/runs` is the primary API. It accepts a goal, execution mode, semantic policy, capabilities, optional context, and optional policy. `Idempotency-Key` returns the original run for repeated equivalent submissions.

Use `GET /v1/runs/{run_id}` to inspect state, `POST .../cancel` to cancel, and `POST .../input` when ACRE requested a specific user choice.

For a persisted incomplete investigation, `POST /v1/runs/{run_id}/resume` restores existing evidence and continues from its frontier. It never silently creates a different run. Supply `Idempotency-Key` when a resume request may be retried.

Stable statuses are `CREATED`, `RUNNING`, `WAITING_FOR_EXECUTOR`, `WAITING_FOR_USER`, `WAITING_FOR_AUTHORIZATION`, `WAITING_FOR_OBSERVATION`, `REPAIRING`, `VERIFIED_SUCCESS`, `VERIFIED_PARTIAL`, `VERIFIED_FAILURE`, `BLOCKED`, `ABSTAINED`, and `CANCELLED`.

In `MANAGED` mode ACRE invokes the registered executor, observes the resulting state, verifies expected effects, and records every lifecycle transition in the run trace. An executor success response remains unverified until the observation matches the expected effect.

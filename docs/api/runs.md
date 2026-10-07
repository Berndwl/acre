# Runs

## Capability scope

| Mode | Meaning | Recommended use |
|---|---|---|
| `EXPLICIT` | Only supplied capability IDs | Small, tightly controlled workflows |
| `GROUPS` | Discover within supplied flat groups | Known business-domain boundaries |
| `AUTO` | Discover across the authorized registry | Broad assistants; defaults to READ |
| `HYBRID` | Policy-filtered pinned IDs plus discovery | Required primitives plus flexibility |

If `capability_mode` is omitted and `capabilities` is supplied, behavior remains EXPLICIT. AUTO and HYBRID default to READ-only discovery. State-changing operation classes must be explicitly added through `capability_policy.allowed_operations`; deny rules always win. This policy never replaces normal authorization or verification.

```json
{
  "goal": "Investigate order 381 and create a replacement if it is confirmed lost.",
  "capability_mode": "AUTO",
  "capability_policy": {
    "allowed_operations": ["READ", "CREATE"],
    "denied_operations": ["DELETE"],
    "max_auto_candidates": 8
  }
}
```

`POST /v1/runs` is the primary API. It accepts a goal, execution mode, semantic policy, capabilities, optional context, and optional policy. `Idempotency-Key` returns the original run for repeated equivalent submissions.

Use `GET /v1/runs/{run_id}` to inspect state, `POST .../cancel` to cancel, and `POST .../input` when ACRE requested a specific user choice.

For a persisted incomplete investigation, `POST /v1/runs/{run_id}/resume` restores existing evidence and continues from its frontier. It never silently creates a different run. Supply `Idempotency-Key` when a resume request may be retried.

Stable statuses are `CREATED`, `RUNNING`, `WAITING_FOR_EXECUTOR`, `WAITING_FOR_USER`, `WAITING_FOR_AUTHORIZATION`, `WAITING_FOR_OBSERVATION`, `REPAIRING`, `VERIFIED_SUCCESS`, `VERIFIED_PARTIAL`, `VERIFIED_FAILURE`, `BLOCKED`, `ABSTAINED`, and `CANCELLED`.

In `MANAGED` mode ACRE invokes the registered executor, observes the resulting state, verifies expected effects, and records every lifecycle transition in the run trace. An executor success response remains unverified until the observation matches the expected effect.

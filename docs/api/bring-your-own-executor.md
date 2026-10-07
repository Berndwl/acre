# Bring Your Own Executor

Create a run with `execution_mode: BYO_EXECUTOR`. ACRE stops at `WAITING_FOR_EXECUTOR` and returns a pending action. Your application executes it and posts the result to `/v1/actions/{action_id}/result`.

Executor success remains `EXECUTED_UNVERIFIED`. For side effects, ACRE next requests the registered verification capability. The client performs that read and returns `observed_state`. Partial or failed postconditions produce a targeted repair action when policy permits. ACRE never silently performs a BYO write.

The TypeScript and .NET clients can register local capability callbacks and automatically drive this loop. Unknown execution outcomes request verification before retrying; executor errors become explicit failures.

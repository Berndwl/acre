# ACRE action lifecycle

The lifecycle preserves the boundary between dispatch and verified state:

`PROPOSED → PREPARING → READY → EXECUTING → EXECUTED_UNVERIFIED → VERIFYING → VERIFIED_*`

Additional states cover `BLOCKED_PRECONDITION`, `BLOCKED_AUTHORIZATION`, `EXECUTION_OUTCOME_UNKNOWN`, `WAITING_FOR_EFFECT`, `REPAIR_REQUIRED`, `REPAIRING`, `ROLLED_BACK`, `ABSTAINED` and `FAILED_REPAIR_BUDGET`.

Every transition is timestamped in an action history. Actions retain decision ID, capability, arguments, side-effect class, preconditions, expected effects, verification plan, idempotency key, execution result, observations, repair history and provenance.

`dry_run` stops after preparation. HIGH_IMPACT actions remain blocked until separately authorized. Retry and repair budgets are bounded; repeated unchanged failures produce `NO_PROGRESS` and abstention.


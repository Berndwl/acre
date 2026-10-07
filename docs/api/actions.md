# Actions

Actions expose capability, arguments, expected effects, execution status, verification status, repair status, executor ID, idempotency key, and timestamps.

Public operations prepare, read, execute, report results, verify, repair, and authorize. Executor acceptance means `EXECUTED_UNVERIFIED`; it is not proof that the intended world effect occurred. `Idempotency-Key` is supported on managed execute requests.


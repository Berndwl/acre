# Idempotency and uncertain execution

`EXECUTION_OUTCOME_UNKNOWN` is neither success nor failure. The runtime observes state before deciding whether another write is warranted.

An idempotency key is derived from decision, capability and canonical arguments unless supplied by the caller. Retries of the same intent reuse the key. Targeted repair uses a derived repair key because it is a distinct mutation intent.

In the lost-response experiment, the comparable verified runtime without idempotency produced a 6.7% duplicate-side-effect rate. Adding idempotency reduced it to zero. Verify-before-retry was sufficient when the observation source was available; idempotency remained necessary when that source was temporarily unavailable.

Idempotency support must be declared. The runtime does not pretend an external system provides native deduplication when it does not.


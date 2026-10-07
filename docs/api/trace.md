# Trace and events

`GET /v1/runs/{run_id}/trace?view=summary|full` returns structured provenance. Summary contains major lifecycle events; full adds developer-safe evidence and progress details. Neither view exposes chain-of-thought or model scratchpads.

`GET /v1/runs/{run_id}/events` returns the same version-tolerant event objects as Server-Sent Events. Clients must ignore unknown future event types and optional fields.

A typical verified action trace contains `STATE_OBSERVED`, `CAPABILITY_SELECTED`, `ACTION_EXECUTION_COMPLETED`, `VERIFICATION_STARTED`, `EFFECT_VERIFIED`, and `RUN_COMPLETED`. A semantic run additionally records `SEMANTIC_RESOLUTION_REQUESTED` and `SEMANTIC_RESOLUTION_COMPLETED`. Event payloads contain concise decisions and provenance, not model reasoning transcripts.

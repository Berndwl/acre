# Traces and events

`GET /v1/runs/{id}/trace?view=summary|full` returns ordered, monotonic structured events. It includes capability selection, executor identity, prepared arguments, expected effects, observations, verification, partial detection, repair, and terminal state.

The trace is not chain-of-thought. It exposes concise decisions and provenance, never a scratchpad. Secret-like fields are redacted recursively.

`GET /v1/runs/{id}/events` streams the same safe event contract as Server-Sent Events. v0.1 streams the retained run events and is compatible with incremental clients; persistent multi-process event brokers are future work.

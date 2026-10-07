# Investigation state

`GET /v1/runs/{run_id}/state` returns the safe, persistent state of a multi-source investigation. It contains requirements, coverage, open questions, conflicts, source history, progress counters, loop counters, and completion state. It never returns hidden model reasoning.

Investigation state belongs to the run, not to a browser or model context. The same contracts can represent evidence gathered through files, retrieval, email, APIs, databases, MCP, or browser observations.

```bash
curl http://localhost:8899/v1/runs/run_123/state
```

The state is saved after every frontier-changing observation and can be reconstructed after a runtime restart.

`POST /v1/runs/{run_id}/resume` is an additive Public v1 operation. It reloads persisted evidence, frontier, source history, progress and loop state, then continues only missing requirements. An empty JSON body uses persisted run metadata; callers may submit the normal run body to change a budget. `Idempotency-Key` prevents duplicate resume work. Complete or cancelled runs return `RUN_NOT_RESUMABLE` unless the same idempotent request is being replayed.

# ACRE Public API v1

Public API v1 is frozen at 35 operations after the intentional capability-discovery extension. Browser improvements remain executor implementation details behind `POST /v1/runs`; they do not add browser-specific public routes.

The six final additions are five CRUD operations for `/v1/capability-groups` and `POST /v1/capabilities/discover`. Developers can register capabilities once and choose `EXPLICIT`, `GROUPS`, `AUTO` or `HYBRID` scope per run. Discovery narrows exposure; it does not grant authorization, dispatch actions or verify effects.

ACRE is a verified control runtime for AI applications. The primary abstraction is a run: provide a goal and capabilities, then let ACRE observe, decide, execute, verify, repair, and stop.

## Quickstart

1. Start the canonical app: `uvicorn src.acre.developer_platform.app:app --port 8000`.
2. Register custom capabilities/executors if the built-ins are insufficient.
3. Start a run with `POST /v1/runs`.
4. Read the returned run or pending action.
5. Inspect `/trace`, `/events`, and—when applicable—`/state`, `/evidence`, and `/frontier`.

```bash
curl -X POST http://localhost:8000/v1/runs \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: attach-quote-001" \
  -d '{
    "goal": "Mark order 1842 as shipped.",
    "execution_mode": "MANAGED",
    "semantic_policy": "AUTO",
    "capabilities": ["orders.get", "orders.mark_shipped"]
  }'
```

`AUTO` is deterministic-first and uses a local semantic model only when required. Supported policies are `AUTO`, `NO_MODEL`, and `LOCAL_ONLY`. Execution is either `MANAGED` or `BYO_EXECUTOR`.

The canonical OpenAPI 3.1 document is `/openapi.json`; Swagger is `/docs` and ReDoc is `/redoc`.

## Executable examples

Open `/examples` for 25 executable use cases backed by the same frozen Public v1 API. The SDK-first gallery executes through `@acre/sdk/browser` and includes Managed and BYO execution, read-only investigations, verified writes, false-success detection, targeted partial repair, ASK_USER, zero-model paths, live SSE, and trace/state/evidence views. Each modal shows the actual TypeScript and browser SDK invocation while preserving copyable cURL, Fetch API, and .NET equivalents. Gallery, SDK asset, and deep-link routes are internal UI routes and do not add Public v1 operations.

For customer-owned execution, the TypeScript SDK can register process-local handlers with `acre.local.register` and automatically drive the existing BYO lifecycle. This remains client-side sugar over the public run, capability, event and action-result contracts; after the intentional discovery extension, Public v1 is frozen at 35 operations.

## Investigation quickstart

Start a normal Managed browser run, then poll its public frontier while it is running:

```bash
curl http://localhost:8000/v1/runs/run_123/frontier
curl http://localhost:8000/v1/runs/run_123/evidence
curl http://localhost:8000/v1/runs/run_123/state
curl 'http://localhost:8000/v1/runs/run_123/trace?view=full'
```

After a restart, resume missing work without repeating satisfied requirements:

```bash
curl -X POST http://localhost:8000/v1/runs/run_123/resume \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: resume-run-123-1' \
  -d '{}'
```

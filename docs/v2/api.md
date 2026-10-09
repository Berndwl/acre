# ACRE v2 API (historical unreleased alpha)

> This surface is not mounted by Public API v1.1. Use `/v1/runs` for bounded
> execution and `/v1/goals` for persistent objectives. See
> `docs/api/migrating-v2-to-goals.md`.

The historical development sub-application contained 25 operations. Its code
is retained for research reproducibility, but it has no route in the canonical
application or OpenAPI document.

## Route inventory

| Area | Routes | Why public |
|---|---|---|
| Runs | `POST /v2/runs`, `GET /v2/runs/{id}`, `POST /v2/runs/{id}/cancel`, `/resume`, `/input`, `/authorize`, `POST /v2/runs/{id}/actions/{action_id}/result` | Start and safely continue long-lived managed/BYO work |
| Introspection | `GET /v2/runs/{id}/state`, `/trace`, `/events`, `/frontier`, `/evidence`, `/hypotheses`, `/plan` | Let developers audit decisions without exposing hidden reasoning |
| Skills | `POST/GET /v2/skills`, `GET/PUT/DELETE /v2/skills/{id}`, `POST /v2/skills/{id}/validate` | Transparent reusable plan administration |
| Knowledge | `GET /v2/knowledge`, `POST /v2/knowledge/query`, `GET /v2/knowledge/{id}` | Inspect scoped cross-run knowledge; no public arbitrary truth-write route |
| Events | `POST /v2/events` | Feed controlled external changes to attention policies |
| System | `GET /v2/health` | Liveness and release-stage discovery |

Micro-decision research routes are not duplicated under v2.

## Example

```bash
curl -X POST http://127.0.0.1:8000/v2/runs \
  -H "Content-Type: application/json" \
  -d '{"goal":"Read order 1842","execution_mode":"MANAGED","capabilities":["orders.get"],"requirements":[{"id":"known","type":"OBSERVATION_REQUIRED","description":"Read order","target":{"path":"order.status","operator":"exists"},"capability_id":"orders.get","arguments":{"order_id":1842}}]}'
```

TypeScript uses the explicit `client.v2` namespace:

```ts
const run = await acre.v2.runs.run({
  goal: "Read order 1842",
  executionMode: "BYO_EXECUTOR",
  capabilities: ["orders.get"],
  requirements: [{ id: "known", type: "OBSERVATION_REQUIRED", description: "Read order", target: { path: "order.status", operator: "exists" }, capability_id: "orders.get", arguments: { order_id: 1842 } }]
});
const frontier = await run.frontier();
```

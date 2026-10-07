# ACRE runtime API

`POST /v1/runs` is the high-level entrypoint. Supply `goal`, `capabilities`, and an explicit `execution_mode` (`MANAGED` or `BYO_EXECUTOR`). Optional controls include `semantic_policy`, context, maximum steps, repair budget, and user-question policy.

```bash
curl -X POST http://127.0.0.1:8000/v1/runs -H "Content-Type: application/json" -d '{"goal":"Mark order 1842 as shipped.","execution_mode":"MANAGED","capabilities":["orders.get","orders.mark_shipped"]}'
```

The returned `run_id` links to current state, structured trace, and SSE events. Dispatch never implies success. Terminal success is `VERIFIED_SUCCESS` after independent postcondition observation. All responses carry a request ID and applicable run/action IDs.

Start the standalone local service with:

```powershell
python -m uvicorn src.acre.developer_platform.app:app --host 127.0.0.1 --port 8000
```

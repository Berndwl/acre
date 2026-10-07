# ACRE NEXT

`POST /v1/next` is stateless unless `session_id` is supplied. Candidate metadata can declare `requires`, `resolves`, `authoritative`, `reliability`, `tier`, and `expected_effect`; cost, latency, energy, and risk are optional.

```bash
curl -X POST http://localhost:8000/v1/next -H "Content-Type: application/json" -d '{
  "goal":"Fulfill order 1842",
  "state":[
    {"key":"payment","value":"paid","status":"VERIFIED","source":"payments_api"},
    {"key":"inventory","value":null,"status":"UNKNOWN"}
  ],
  "options":[
    {"id":"ship_order","type":"ACTION","metadata":{"requires":["payment","inventory"]}},
    {"id":"check_inventory","type":"OBSERVE","metadata":{"resolves":["inventory"],"authoritative":true}},
    {"id":"ask_model","type":"MODEL"}
  ]
}'
```

The response selects `check_inventory`, reports `OBSERVE`, and explains that inventory needs checking. Plain state values are also accepted by convenience routes.

For stateful use, first call `/v1/next` with `session_id`, then send new facts to `/v1/sessions/{session_id}/next`. New facts replace older facts with the same key; previously verified facts remain available.

Report outcomes through `POST /v1/decisions/{decision_id}/result`:

```json
{"status":"SUCCESS","observed_effect":{"inventory":12}}
```

Dispatch and reported success are not proof of effect. Reported effects remain observations until independently verified.

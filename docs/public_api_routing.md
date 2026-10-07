# ACRE routing

`POST /v1/route` asks which source should handle the situation—not merely which model. Routes may be tools, observations, retrieval, skills, models, user input, or no action.

```bash
curl -X POST http://localhost:8000/v1/route -H "Content-Type: application/json" -d '{
  "goal":"Determine current delivery status",
  "state":[{"key":"delivery_status","value":null,"status":"UNKNOWN"}],
  "routes":[
    {"id":"local_12b","type":"MODEL"},
    {"id":"carrier_api","type":"TOOL","metadata":{"resolves":["delivery_status"],"authoritative":true}}
  ]
}'
```

Related thin wrappers are `/model`, `/tool`, `/escalate`, and `/ask`. A model candidate may declare a provider-independent tier: `NONE`, `SMALL_LOCAL`, `MEDIUM_LOCAL`, `LARGE_LOCAL`, or `REMOTE`. ACRE prefers the cheapest reliable sufficient route and never sacrifices a required verification merely to reduce cost.

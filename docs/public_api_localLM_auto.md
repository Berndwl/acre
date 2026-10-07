# LocalLM Auto with ACRE

LocalLM Auto consumes ACRE routing; it is not the ACRE engine itself.

```text
LocalLM Auto -> ACRE /route -> NONE | 4B | 12B | 27B | TOOL | VISION | RETRIEVAL | ASK_USER
```

Provider names stay outside the engine. A deployment maps its models to generic candidate tiers and capabilities:

```json
{
  "id":"local-fast",
  "type":"MODEL",
  "metadata":{"tier":"SMALL_LOCAL","capabilities":["language","tools"],"estimated_cost":0,"estimated_latency_ms":900}
}
```

Auto first asks whether generative inference is the correct source. Verified state can produce `ANSWER` or `NO_ACTION`; external facts favor an authoritative tool or observation; missing private preferences may require `ASK_USER`; only semantic work routes to a model. When a model is needed, the smallest sufficient tier wins.

Product metrics are available at `GET /v1/decision-metrics`, including decisions, no-action decisions, model calls avoided, model tiers, tool/observation/user routes, retries prevented, verification requests, average latency, and successful goals per model call when defined.

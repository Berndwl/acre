# Investigation evidence

`GET /v1/runs/{run_id}/evidence` returns structured evidence records.

Each item identifies its subject and predicate, raw value and unit, canonical value, status, observation provenance, and any narrow semantic extraction operation. Model output is recorded as interpretation; the observed source remains the evidence authority. A model proposal never becomes `VERIFIED` merely because a model emitted it.

The response includes `run_id`. Each item exposes the simplified `provenance` label as well as the backwards-compatible `source` field.

```bash
curl http://localhost:8899/v1/runs/run_123/evidence
```

Supported statuses are `PROPOSED`, `OBSERVED`, `CORROBORATED`, `VERIFIED`, `CONFLICT`, `STALE`, and `REJECTED`. Equivalent evidence is deduplicated, and incompatible comparable values create a conflict.

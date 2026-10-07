# Evidence frontier

`GET /v1/runs/{run_id}/frontier` answers which required evidence is still missing.

```json
{
  "run_id": "run_123",
  "requirements": {"total": 4, "satisfied": 2},
  "required": 4,
  "satisfied": 2,
  "missing": [
    "Earth.sidereal_rotation_period",
    "Mars.sidereal_rotation_period"
  ],
  "recommended_next_requirement": "Earth.sidereal_rotation_period",
  "complete": false
}
```

`missing_requirements` also provides the same missing keys as structured `{subject, predicate}` objects. Existing string fields remain unchanged for v1 compatibility.

The runtime selects from this frontier before considering nearby links. Duplicate evidence, the wrong predicate, and unresolved conflicts cannot complete a requirement.

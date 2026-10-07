# ACRE Public Decision API v0.1

> Give ACRE a goal, state and options. It chooses the next justified step.

ACRE is the runtime decision engine. DRIG is a separate evaluation harness. LocalLM Auto is a consumer of ACRE routing.

The canonical contract is `POST /v1/next`:

```text
goal + known state + available options -> next justified decision
```

All convenience routes adapt their input into the same `DecisionContext` and call `AcreDecisionEngine.decide`. Responses contain a concise reason, not hidden reasoning traces.

Public modes are `NO_ACTION`, `ANSWER`, `OBSERVE`, `TOOL`, `SKILL`, `MODEL`, `ASK_USER`, `RETRIEVE`, `WAIT`, and `WORLD_MODEL`. Facts use `UNKNOWN`, `PROPOSED`, `OBSERVED`, `VERIFIED`, `CONFLICT`, or `STALE`.

Start the app and open `/docs` for OpenAPI or `/acre/api-playground` for the compact demo.

The intentionally small Python client follows the repository's `src` layout:

```python
from src.acre.public_api import ACREClient

acre = ACREClient("http://localhost:8000")
decision = acre.next(
    goal="Ship order",
    state=[{"key": "inventory", "value": None, "status": "UNKNOWN"}],
    options=[{"id": "check_inventory", "type": "OBSERVE",
              "metadata": {"resolves": ["inventory"]}}],
)
print(decision["next"])
```

Positioning:

- **ACRE NEXT** — “Choose what should happen next.”
- **ACRE ROUTE** — “Use the right intelligence source for the situation.”
- **ACRE VERIFY** — “Don't let model output silently become system truth.”
- **ACRE ATTENTION** — “Decide which changes in the world actually deserve action.”
- “Use intelligence only when intelligence is actually needed.”

Errors use stable codes including `INVALID_REQUEST`, `INVALID_STATE`, `INVALID_CANDIDATE`, `UNKNOWN_SESSION`, `UNKNOWN_DECISION`, `UNSUPPORTED_MODE`, `INSUFFICIENT_CONTEXT`, and `INTERNAL_DECISION_ERROR`. Stack traces are never returned.

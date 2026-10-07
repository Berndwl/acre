# ACRE tool-control API

The capability API extends the existing public decision service; it does not fork the decision engine.

## Flow

1. Register a provider-neutral capability with `POST /v1/capabilities/register`.
2. Ask ACRE to select a capability and control mode with `POST /v1/capabilities/prepare` or the existing `/v1/next` contract.
3. Bind without executing with `POST /v1/capabilities/bind`.
4. Execute validated arguments with `POST /v1/capabilities/execute`.
5. Report actual effects through the existing decision-result API.

Example registration:

```json
{
  "id": "crm.get_order",
  "domain": "database",
  "description": "Retrieve current order state",
  "arguments": {"order_id": {"type": "integer", "required": true}},
  "authoritative_for": ["order_status"],
  "side_effect": "READ_ONLY"
}
```

Example preparation:

```json
{
  "goal": "What is the status of order 1842?",
  "capabilities": ["db.lookup_order", "email.search_messages"],
  "known_state": {},
  "model": "google/gemma-4-12b",
  "risk": "READ_ONLY"
}
```

The response includes `decision_id`, `capability`, `control_mode`, `model_required`, required and already-bound arguments, and a concise reason. Binding never executes. HIGH_IMPACT operations require explicit authorization. Tool text and returned content remain untrusted and cannot redefine goals, provenance or authorization.

The compact developer dashboard is available at `/capability-lab` with overview, models, domains, tool-selection, arguments, control-modes, escalation and results pages.


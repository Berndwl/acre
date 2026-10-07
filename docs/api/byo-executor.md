# Bring Your Own Executor

Start a normal run with `execution_mode: "BYO_EXECUTOR"`. ACRE returns `WAITING_FOR_EXECUTOR` and a `pending_action`. Execute that action in your application and submit the outcome to `POST /v1/actions/{action_id}/result`.

Dispatch or a success claim does not prove the effect. ACRE may request an independent verification observation, a repair, authorization, or additional information before returning `VERIFIED_SUCCESS`.

```json
{
  "goal": "Mark order 1842 as shipped.",
  "execution_mode": "BYO_EXECUTOR",
  "semantic_policy": "NO_MODEL",
  "capabilities": ["orders.get", "orders.mark_shipped"]
}
```

When the response is `WAITING_FOR_EXECUTOR`, execute `pending_action` and report only what was actually observed:

```json
{
  "executor_result": {"status": "SUCCESS"},
  "observed_state": {"order.status": "SHIPPED"}
}
```

Send that body to `POST /v1/actions/{action_id}/result`. Continue until ACRE reaches a terminal status; the result may produce a separate verification action first.

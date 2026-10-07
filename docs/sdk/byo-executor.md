# Bring Your Own Executor

Use `MANAGED` when ACRE owns the configured executor. Use `BYO_EXECUTOR` when the customer application must retain credentials, private-network access, or final execution control. “Local” is an SDK convenience, not a third server execution mode.

The high-level TypeScript flow is:

```text
acre.runs.run
→ POST /v1/runs
→ WAITING_FOR_EXECUTOR
→ validate pending arguments
→ invoke the registered local callback
→ POST /v1/actions/{action_id}/result
→ ACRE chooses observation, repair or continuation
→ terminal or explicit user/authorization wait state
```

Low-level BYO remains supported: call `runs.create`, inspect `pending_action`, execute it yourself and call `actions.result`. `runWithLocalExecutors` remains as a backwards-compatible alias; new integrations should register with `acre.local` and use `runs.run`.

A write callback returning success produces `EXECUTED_UNVERIFIED`, never proof of effect. Configure an independent read capability such as `orders.get` as the verification capability for `orders.mark_ready`. ACRE requests the read, evaluates the expected effect, and only then returns verified success.

Thrown errors, timeouts, argument failures and output failures are reported as executor failures through the existing result contract. A missing handler raises `LOCAL_HANDLER_NOT_REGISTERED` and leaves the server run inspectable and recoverable.

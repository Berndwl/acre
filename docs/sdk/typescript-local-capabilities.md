# TypeScript local capabilities

Local registration accepts the same discovery metadata as Public v1: `operationClass`, `domain`, `entities`, `tags`, `semanticRoles`, `discoveryEnabled` and `discoveryExamples`. Optional `groups` assigns the capability to existing groups during metadata synchronization; unknown groups are rejected rather than silently created.

For AUTO local execution, call `acre.runs.run()` with `executionMode: "BYO_EXECUTOR"` and `capabilityMode: "auto"`. The SDK synchronizes all local metadata before the run, then dispatches only the callback selected through normal discovery and ACRE decision logic.

Local capabilities let an application expose existing TypeScript functions to ACRE without handing ACRE its credentials or network clients. Register the functions with `acre.local.register(...)`, then use the normal `acre.runs.run(...)`. A BYO run automatically dispatches every `WAITING_FOR_EXECUTOR` action to the matching handler and reports its result through the existing action-result API.

## Registration

```ts
acre.local.register<GetOrderArgs, Order>({
  capability:{
    id:"orders.get",
    description:"Retrieve current order state",
    sideEffect:"READ_ONLY",
    arguments:{type:"object",properties:{orderId:{type:"string"}},required:["orderId"]},
    output:{type:"object",properties:{id:{type:"string"},status:{type:"string"}},required:["id","status"]}
  },
  timeoutMs:30_000,
  handler:async ({orderId},context) => orderService.get(orderId,{signal:context.abortSignal})
});
```

`register`, `has`, `list`, and `unregister` affect process-local callback references. `sync()` checks metadata through the existing Capability API. `runs.run()` automatically synchronizes registered capabilities used by a BYO request. Identical startup registration is safe; a materially different existing definition raises `CAPABILITY_DEFINITION_CONFLICT` with a field diff.

Handlers receive `runId`, `actionId`, `capabilityId`, `attempt`, `abortSignal`, `idempotencyKey`, declared metadata, and the current Run's typed `localContext`. Arguments and outputs are checked against the registered JSON Schema subset before entering customer code or ACRE state. `sanitizeResult` can project a sensitive service response to the fields ACRE may receive.

```ts
type Local = { authorizedDossier: Dossier };
const acre = new AcreClient<Local>({ baseUrl });
acre.local.register({
  capability: { id: "dossier.read_summary", sideEffect: "READ_ONLY" },
  handler: async (_args, execution) => execution.localContext.authorizedDossier.summary()
});
await acre.runs.run({
  goal: "Hoe hoog is de huidige hypotheek?",
  executionMode: "BYO_EXECUTOR",
  capabilities: ["dossier.read_summary"],
  response: { mode: "ANSWER" }
}, { localContext: { authorizedDossier } });
```

Local context is kept in an SDK-side map keyed by Run ID and removed in a
`finally` block. It is never included in JSON requests, result reports, traces,
evidence, or semantic prompts.

## Execution guarantees

The live client deduplicates by action ID. It distinguishes callback execution from result reporting, caches an executed outcome, and retries a failed result POST without rerunning the handler. This is at-most-once local dispatch within one live SDK process, not an exactly-once guarantee. State-changing handlers should pass `context.idempotencyKey` to their own service.

If the process crashes after a write but before result reporting, the outcome can be unknown. Re-register callbacks after restart, inspect the server run, and prefer independent observation over blind replay. Callback functions are never persisted server-side.

`acre.dispose()` aborts active SDK handler/event waits where supported. It does not cancel server runs.

## Trust boundary

The server owns goals, decisions, pending actions, evidence, verification, repair and stopping. The client owns callback references, credentials, private connectivity and local concurrency. The SDK never auto-answers `WAITING_FOR_USER` and never auto-approves `WAITING_FOR_AUTHORIZATION`.

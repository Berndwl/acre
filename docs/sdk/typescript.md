# TypeScript SDK

Capability scope is available directly on `acre.runs.run(...)` through `capabilityMode`, `capabilityGroups` and `capabilityPolicy`. Use `acre.capabilityGroups` for group CRUD and `acre.capabilities.discover(...)` to inspect the same bounded retrieval engine used by AUTO runs. See [Capability discovery](capability-discovery.md).

The package source is under `sdk/typescript`. `acre.runs`, `acre.goals`, `acre.actions`, `acre.capabilities`, and `acre.executors` mirror the public resources. Runs include bounded trace/evidence helpers. Goal handles include state, frontier, plan, hypotheses, Goal-scoped knowledge/skills, child Runs, events, patch, pause, resume and cancel.

Browser applications can import the dependency-free `@acre/sdk/browser` entrypoint. The local ACRE app serves that same module at `/sdk/acre-browser.js`; the executable `/examples` gallery imports it directly and uses it for its live runs rather than maintaining a separate demo HTTP client.

For Bring Your Own Executor workflows, `acre.local.register` stores a typed callback in the client process and `acre.runs.run` automatically drives pending actions. See [TypeScript local capabilities](typescript-local-capabilities.md) and [BYO executor](byo-executor.md).

```ts
const acre = new AcreClient({ baseUrl: "http://127.0.0.1:8000" });
acre.executors.register("orders.get", async () => ({ "order.status": "PROCESSING" }));
const result = await acre.runs.runWithLocalExecutors({
  goal: "Mark order 1842 as shipped.",
  capabilities: ["orders.get", "orders.mark_shipped"]
});

const trace = await acre.runs.trace(result.run_id);
const capabilities = await acre.capabilities.list();
const sameTrace = await result.trace();
const frontier = await result.frontier();
const evidence = await result.evidence();
const resumed = await result.resume(undefined, "resume-once");

const goal = await acre.goals.create({
  objective: "Keep shipment SH-381 progressing until delivered.",
  capabilityMode: "auto",
  attentionPolicy: { event_types: ["shipment.updated"] }
});
const childRuns = await goal.runs();
await goal.publishEvent({ type: "shipment.updated", source: "carrier", payload: { status: "EXCEPTION" } });
```

Run its dependency-free Node tests with `node --test sdk/typescript/test/sdk.test.ts`.

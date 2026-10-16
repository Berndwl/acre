# TypeScript SDK

Capability scope is available directly on `acre.runs.run(...)` through `capabilityMode`, `capabilityGroups` and `capabilityPolicy`. Use `acre.capabilityGroups` for group CRUD and `acre.capabilities.discover(...)` to inspect the same bounded retrieval engine used by AUTO runs. See [Capability discovery](capability-discovery.md).

The package source is under `sdk/typescript`. `acre.runs`, `acre.goals`, `acre.actions`, `acre.capabilities`, and `acre.executors` mirror the public resources. Runs include bounded trace/evidence helpers. Goal handles include state, frontier, plan, hypotheses, Goal-scoped knowledge/skills, child Runs, events, patch, pause, resume and cancel.

Browser applications can import the dependency-free `@acre/sdk/browser` entrypoint. The local ACRE app serves that same module at `/sdk/acre-browser.js`; the executable `/examples` gallery imports it directly and uses it for its live runs rather than maintaining a separate demo HTTP client.

For Bring Your Own Executor workflows, `acre.local.register` stores a typed callback in the client process and `acre.runs.run` automatically drives pending actions. See [TypeScript local capabilities](typescript-local-capabilities.md) and [BYO executor](byo-executor.md).

The generic client type also scopes application-owned context to one Run. This
context is supplied directly to local callbacks and is never serialized:

```ts
type Local = { authorizedCase: { id: string; readSummary(): Promise<object> } };
const acre = new AcreClient<Local>({ baseUrl: "http://127.0.0.1:8000" });
acre.local.register({
  capability: { id: "case.read_summary", sideEffect: "READ_ONLY" },
  handler: (_args, execution) => execution.localContext.authorizedCase.readSummary()
});
const result = await acre.runs.run({
  goal: "What is the current balance?",
  executionMode: "BYO_EXECUTOR",
  capabilities: ["case.read_summary"],
  response: { mode: "ANSWER" }
}, { localContext: { authorizedCase } });
console.log(result.answer?.text);
```

One Run can request a bounded decision and grounded answer over the same
evidence:

```ts
const result = await acre.runs.run({
  goal: "Check dossier readiness and determine the next step.",
  executionMode: "BYO_EXECUTOR",
  capabilities: ["dossier.read_summary", "dossier.validate", "hdn.get_statuses"],
  outputs: {
    answer: { locale: "nl-NL", style: "CONCISE" },
    decision: {
      question: "Which next step is appropriate?",
      options: [
        { id: "REQUEST_DOCUMENT", description: "Request a missing document." },
        { id: "MANUAL_REVIEW", description: "Review conflicting data." },
        { id: "NO_ACTION", description: "No follow-up action is needed." }
      ]
    }
  }
});

console.log(result.outputs?.decision?.selected_option_id);
console.log(result.outputs?.answer?.text);
```

`acre.runs.answer(...)` and `acre.runs.decide(...)` are convenience wrappers
over the same Run API. Decisions are bounded proposals and do not execute the
selected option.

See [scoped local execution context](local-context.md) and
[grounded Run answers](../runs/answers.md).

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

Build and test with `npm run build` and `npm test` from `sdk/typescript`.
`npm pack` invokes the build automatically and includes JavaScript plus `.d.ts`
declarations; consumers do not execute TypeScript from `node_modules`.

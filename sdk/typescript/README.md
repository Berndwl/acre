# @acre/sdk

Official TypeScript SDK for ACRE Public API v1.1.

```ts
import { AcreClient } from "@acre/sdk";

const acre = new AcreClient<{ authorizedCase: { id: string } }>({
  baseUrl: "http://127.0.0.1:8000"
});

acre.local.register({
  capability: { id: "cases.read", sideEffect: "READ_ONLY" },
  handler: async (_arguments, execution) => ({
    case_id: execution.localContext.authorizedCase.id
  })
});

const run = await acre.runs.run({
  goal: "What is the current case balance?",
  executionMode: "BYO_EXECUTOR",
  capabilities: ["cases.read"],
  response: { mode: "ANSWER" }
}, {
  localContext: { authorizedCase: { id: "CASE-42" } }
});

console.log(run.answer?.text);
```

Use `outputs.answer`, `outputs.decision`, or both when the same Run should
produce a grounded presentation and a bounded choice. The corresponding
results are available under `run.outputs`; a decision does not execute its
selected option.

`localContext` exists only inside the SDK process. It is not serialized into
the Run request, capability result, trace, or semantic-model input.

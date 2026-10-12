# Scoped local execution context

Local execution context carries application-owned objects into a local SDK
callback for one Run. Typical values include an already-authorized dossier,
database transaction, tenant-scoped repository, or authenticated principal.

The context is deliberately not part of the ACRE HTTP contract. It is never
serialized into the Run request, capability arguments, result report, trace,
evidence, or model prompt. ACRE may choose the capability; the host application
continues to decide which resource the caller is allowed to access.

TypeScript:

```ts
type LocalContext = { authorizedDossier: DossierRepository };
const acre = new AcreClient<LocalContext>({ baseUrl });

acre.local.register({
  capability: { id: "dossier.read_summary", sideEffect: "READ_ONLY" },
  handler: async (_arguments, execution) =>
    execution.localContext.authorizedDossier.readSummary()
});

const run = await acre.runs.run({
  goal: question,
  executionMode: "BYO_EXECUTOR",
  capabilities: ["dossier.read_summary"],
  response: { mode: "ANSWER" }
}, { localContext: { authorizedDossier } });
```

.NET:

```csharp
var local = new AcreLocalContext();
local.Set(authorizedDossier);

acre.Local.Register(new AcreLocalCapabilityRegistration(
    new AcreCapabilityDefinition("dossier.read_summary", "Read authorized dossier", OperationClass.Read),
    async (_, execution, cancellationToken) =>
        await execution.LocalContext.GetRequired<AuthorizedDossier>()
            .ReadSummaryAsync(cancellationToken)));

var run = await acre.Runs.RunAsync(request, new AcreRunExecutionOptions(local));
```

Contexts are indexed by Run and removed when the SDK loop terminates. Parallel
Runs cannot read one another's contexts. Do not put a resource ID in model
arguments when the application has already resolved and authorized the resource;
capture or inject the authorized object through local context instead.


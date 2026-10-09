# .NET SDK

The experimental contract now includes `CapabilityMode`, `CapabilityPolicy`, `CapabilityGroup`, `CapabilityDiscoveryRequest`, `client.CapabilityGroups`, `client.Capabilities.DiscoverAsync(...)`, and a `GoalsClient` for create/get/control/frontier/plan/history/event operations. Run serialization supports EXPLICIT, GROUPS, AUTO and HYBRID scope.

Status remains **EXPERIMENTAL_UNCOMPILED**: no .NET toolchain was available in this environment, so these additions were not promoted to BETA.

`sdk/dotnet/Acre.Client` targets .NET 8. `Runs`, `Actions`, `Capabilities`, and `Executors` mirror the public resources. `LocalExecutors` holds BYO callbacks. Run trace, events, state, evidence, frontier, input, and cancellation helpers support cancellation tokens.

An eventual parity API should combine capability metadata and a typed callback under `client.Local.Register<TArgs,TResult>(...)`, then let `Runs.RunAsync` drive BYO actions with argument validation, deduplication and independent verification. The current .NET client only has the earlier minimal `LocalExecutors` callback loop. It remains `EXPERIMENTAL_UNCOMPILED`; no working parity claim is made without a .NET toolchain and tests.

```csharp
var acre = new AcreClient(new(new Uri("http://127.0.0.1:8000")));
acre.LocalExecutors.Register("orders.get", async (_, ct) => await orders.GetAsync(ct));
var result = await acre.Runs.RunWithLocalExecutorsAsync(
    new("Mark order 1842 as shipped.", ["orders.get", "orders.mark_shipped"]));

var frontier = await acre.Runs.FrontierAsync(result.RunId);
var evidence = await acre.Runs.EvidenceAsync(result.RunId);
var resumed = await acre.Runs.ResumeAsync(result.RunId, "resume-once");

var goal = await acre.Goals.CreateAsync(new GoalRequest(
    "Keep shipment SH-381 progressing until delivered."));
var childRuns = await acre.Goals.RunsAsync(goal.GoalId);
```

The project could not be compiled in the milestone host because no .NET runtime or compiler is installed. The API surface was aligned by inspection but remains Experimental until built and tested on a .NET 8 host.

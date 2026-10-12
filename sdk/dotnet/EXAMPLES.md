# Acre.Sdk 0.2.0-beta.1 — complete examples

This file contains examples for the complete public surface of the current
`.NET` SDK. The same `netstandard2.0` package is used by .NET Framework 4.8 and
modern .NET, including .NET 10.

## 1. Install the package

SDK-style project (`net48` or `net10.0`):

```xml
<ItemGroup>
  <PackageReference Include="Acre.Sdk" Version="0.2.0-beta.1" />
</ItemGroup>
```

Classic .NET Framework 4.8 project, from the Visual Studio Package Manager
Console:

```powershell
Install-Package Acre.Sdk -Version 0.2.0-beta.1
```

For a local package feed, copy `sdk/dotnet/NuGet.config.example` to the
consumer repository as `NuGet.config` and replace its local path.

## 2. Common imports

```csharp
using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Acre.Client;
```

## 3. Create a client

The client owns and disposes its internal `HttpClient`:

```csharp
using (var acre = new AcreClient(new AcreClientOptions(
    new Uri("http://127.0.0.1:8000"))))
{
    // Use acre.Runs, acre.Goals, acre.Actions, ...
}
```

With an API key:

```csharp
using (var acre = new AcreClient(new AcreClientOptions(
    new Uri("https://acre.example.com"),
    ApiKey: Environment.GetEnvironmentVariable("ACRE_API_KEY"))))
{
    // Calls contain the X-ACRE-API-Key header.
}
```

With a shared or dependency-injected `HttpClient`:

```csharp
var sharedHttpClient = new HttpClient();

using (var acre = new AcreClient(new AcreClientOptions(
    new Uri("http://127.0.0.1:8000"),
    ApiKey: null,
    HttpClient: sharedHttpClient)))
{
    // AcreClient does not dispose an injected HttpClient.
}
```

## 4. Run a goal and wait for completion

`RunAsync` creates the Run and polls until it reaches a terminal state:

```csharp
var result = await acre.Runs.RunAsync(new RunRequest(
    "Find the current status of order 1842.",
    new[] { "orders.get" }));

Console.WriteLine(result.RunId);
Console.WriteLine(result.Status);
Console.WriteLine(JsonSerializer.Serialize(result.Result));
```

Managed browser example:

```csharp
var result = await acre.Runs.RunAsync(new RunRequest(
    "Using Wikipedia, find which Dutch province Deventer is in.",
    new[]
    {
        "browser.read_page",
        "browser.click",
        "browser.navigate"
    },
    ExecutionMode.Managed,
    new Dictionary<string, object?>
    {
        ["start_url"] = "https://www.wikipedia.org/"
    },
    SemanticPolicy: "AUTO"));
```

## 5. Create and inspect a Run manually

Use `CreateAsync` when the application wants to control polling itself:

```csharp
var run = await acre.Runs.CreateAsync(new RunRequest(
    "Check invoice INV-2044.",
    new[] { "invoices.get" }));

while (run.Status == "CREATED" ||
       run.Status == "RUNNING" ||
       run.Status == "REPAIRING")
{
    await Task.Delay(250);
    run = await acre.Runs.GetAsync(run.RunId);
}

Console.WriteLine(run.Status);
```

## 6. Automatic capability scoping

Let ACRE discover a bounded capability set:

```csharp
var run = await acre.Runs.RunAsync(new RunRequest(
    "Where did shipment SH-381 get stuck?",
    Capabilities: null,
    ExecutionMode: ExecutionMode.Managed,
    CapabilityMode: CapabilityMode.Auto,
    CapabilityPolicy: new CapabilityPolicy(
        AllowedOperations: new[] { OperationClass.Read },
        DeniedOperations: new[] { OperationClass.Delete },
        MaxAutoCandidates: 8,
        AllowHighImpact: false,
        RetrievalStrategy: "HYBRID")));
```

Use one or more predefined groups:

```csharp
var run = await acre.Runs.RunAsync(new RunRequest(
    "Find the latest tracking status.",
    Capabilities: null,
    CapabilityMode: CapabilityMode.Groups,
    CapabilityGroups: new[] { "logistics.shipping" }));
```

Combine explicitly named capabilities with discovery:

```csharp
var run = await acre.Runs.RunAsync(new RunRequest(
    "Investigate order 1842.",
    Capabilities: new[] { "orders.get" },
    CapabilityMode: CapabilityMode.Hybrid,
    CapabilityGroups: new[] { "logistics.shipping" }));
```

## 7. Ask-user disambiguation

When a Run reports that input is required, submit the selected value:

```csharp
var run = await acre.Runs.CreateAsync(new RunRequest(
    "Schedule a meeting with Alex tomorrow afternoon.",
    new[] { "contacts.search", "calendar.create_event" }));

if (run.Status == "WAITING_FOR_INPUT")
{
    run = await acre.Runs.InputAsync(run.RunId, "Alex Johnson");
}
```

## 8. Run state, evidence, frontier and trace

The caller owns each returned `JsonDocument` and should dispose it:

```csharp
using (var state = await acre.Runs.StateAsync(run.RunId))
using (var evidence = await acre.Runs.EvidenceAsync(run.RunId))
using (var frontier = await acre.Runs.FrontierAsync(run.RunId))
using (var trace = await acre.Runs.TraceAsync(run.RunId, "summary"))
{
    Console.WriteLine(state.RootElement);
    Console.WriteLine(evidence.RootElement);
    Console.WriteLine(frontier.RootElement);
    Console.WriteLine(trace.RootElement);
}
```

## 9. Stream live Run events

```csharp
using (var stop = new CancellationTokenSource(TimeSpan.FromMinutes(2)))
{
    await foreach (var item in acre.Runs.EventsAsync(run.RunId, stop.Token))
    {
        Console.WriteLine($"{item.Sequence}: {item.Type}");
    }
}
```

## 10. Resume or cancel a Run

Resume using the existing Run context:

```csharp
var resumed = await acre.Runs.ResumeAsync(
    run.RunId,
    idempotencyKey: "resume-order-1842-once");
```

Resume with a revised request:

```csharp
var resumed = await acre.Runs.ResumeAsync(
    run.RunId,
    new RunRequest(
        "Continue the investigation using the carrier source.",
        new[] { "carrier.get_tracking" }),
    idempotencyKey: "resume-with-carrier-once");
```

Cancel:

```csharp
var cancelled = await acre.Runs.CancelAsync(run.RunId);
```

## 11. Local/BYO executor callback

The SDK can execute a registered callback inside the application process.
Credentials and implementation details do not need to leave the application:

```csharp
acre.LocalExecutors.Register(
    "orders.get",
    async (arguments, cancellationToken) =>
    {
        var orderId = arguments["order_id"].ToString();
        var order = await orderService.GetAsync(orderId, cancellationToken);

        return new Dictionary<string, object?>
        {
            ["order.id"] = order.Id,
            ["order.status"] = order.Status
        };
    });

var result = await acre.Runs.RunWithLocalExecutorsAsync(new RunRequest(
    "Find the current status of order 1842.",
    new[] { "orders.get" },
    ExecutionMode.ByoExecutor));
```

Reporting callback output does not automatically make that output verified.
ACRE still applies the capability's configured verification policy.

## 12. Manual BYO executor flow

Use this when the host wants full control over dispatch:

```csharp
var run = await acre.Runs.CreateAsync(new RunRequest(
    "Find the current status of order 1842.",
    new[] { "orders.get" },
    ExecutionMode.ByoExecutor));

if (run.Status == "WAITING_FOR_EXECUTOR" && run.PendingAction != null)
{
    var action = run.PendingAction;
    var externalResult = await ExecuteInApplicationAsync(
        action.Capability,
        action.Arguments);

    using (var report = await acre.Actions.ResultAsync(
        action.ActionId,
        new
        {
            executor_result = new
            {
                status = "SUCCESS"
            },
            observed_output = externalResult.Output,
            observed_state = externalResult.State
        }))
    {
        Console.WriteLine(report.RootElement);
    }
}
```

## 13. Create and control a persistent Goal

```csharp
var goal = await acre.Goals.CreateAsync(new GoalRequest(
    "Keep shipment SH-381 progressing until delivered.",
    Capabilities: new[]
    {
        "carrier.get_tracking",
        "messages.create_draft"
    },
    Kind: "ACHIEVEMENT",
    ExecutionMode: ExecutionMode.Managed,
    SemanticPolicy: "AUTO",
    WorkspaceId: "local"));

Console.WriteLine(goal.GoalId);
Console.WriteLine(goal.Status);
```

Read and control the Goal:

```csharp
goal = await acre.Goals.GetAsync(goal.GoalId);
goal = await acre.Goals.PauseAsync(goal.GoalId);
goal = await acre.Goals.ResumeAsync(goal.GoalId);

// Only call this when cancellation is intended.
goal = await acre.Goals.CancelAsync(goal.GoalId);
```

Inspect Goal resources:

```csharp
using (var state = await acre.Goals.StateAsync(goal.GoalId))
using (var frontier = await acre.Goals.FrontierAsync(goal.GoalId))
using (var plan = await acre.Goals.PlanAsync(goal.GoalId))
using (var childRuns = await acre.Goals.RunsAsync(goal.GoalId))
{
    Console.WriteLine(state.RootElement);
    Console.WriteLine(frontier.RootElement);
    Console.WriteLine(plan.RootElement);
    Console.WriteLine(childRuns.RootElement);
}
```

## 14. Publish an external event to a Goal

External events are treated as untrusted input until independently verified:

```csharp
using (var response = await acre.Goals.PublishEventAsync(
    goal.GoalId,
    new
    {
        event_id = "evt-carrier-381-1",
        workspace_id = "local",
        source = "carrier-webhook",
        type = "SHIPMENT_STATUS_CHANGED",
        entity = "SH-381",
        payload = new
        {
            claimed_status = "DELIVERED"
        },
        timestamp = DateTimeOffset.UtcNow.ToString("O")
    }))
{
    Console.WriteLine(response.RootElement);
}
```

## 15. List and discover capabilities

```csharp
using (var capabilities = await acre.Capabilities.ListAsync())
{
    Console.WriteLine(capabilities.RootElement);
}

using (var capability = await acre.Capabilities.GetAsync("carrier.get_tracking"))
{
    Console.WriteLine(capability.RootElement);
}

using (var candidates = await acre.Capabilities.DiscoverAsync(
    new CapabilityDiscoveryRequest(
        "Where did shipment SH-381 get stuck?",
        Groups: new[] { "logistics.shipping" },
        AllowedOperations: new[] { OperationClass.Read },
        DeniedOperations: new[] { OperationClass.Delete },
        TopK: 8,
        Strategy: "HYBRID",
        AllowHighImpact: false,
        WorkspaceId: "local")))
{
    Console.WriteLine(candidates.RootElement);
}
```

## 16. Capability CRUD

Register a read-only authoritative capability:

```csharp
using (var created = await acre.Capabilities.CreateAsync(new
{
    id = "orders.get",
    name = "Get order",
    description = "Retrieve the current authoritative order state.",
    domain = "orders",
    operation_class = "READ",
    entities = new[] { "order" },
    tags = new[] { "orders", "status" },
    semantic_roles = new[] { "AUTHORITATIVE_LOOKUP" },
    discovery_enabled = true,
    discovery_examples = new[]
    {
        "What is the status of order 1842?",
        "Has this order shipped?"
    },
    argument_schema = new
    {
        type = "object",
        properties = new
        {
            order_id = new { type = "string" }
        },
        required = new[] { "order_id" }
    },
    output_schema = new
    {
        type = "object"
    },
    side_effect = "READ_ONLY",
    authoritative_for = new[] { "order.status" },
    risk = "LOW",
    workspace_id = "local"
}))
{
    Console.WriteLine(created.RootElement);
}
```

Update and delete:

```csharp
using (var updated = await acre.Capabilities.UpdateAsync(
    "orders.get",
    new
    {
        id = "orders.get",
        description = "Retrieve current order state from the order system.",
        operation_class = "READ",
        side_effect = "READ_ONLY",
        authoritative_for = new[] { "order.status" }
    }))
{
    Console.WriteLine(updated.RootElement);
}

using (var deleted = await acre.Capabilities.DeleteAsync("orders.get"))
{
    Console.WriteLine(deleted.RootElement);
}
```

## 17. Capability-group CRUD

```csharp
using (var created = await acre.CapabilityGroups.CreateAsync(new
{
    id = "logistics.shipping",
    name = "Shipping",
    description = "Shipment and carrier capabilities.",
    capability_ids = new[]
    {
        "orders.get",
        "carrier.get_tracking"
    },
    tags = new[] { "logistics" },
    workspace_id = "local"
}))
{
    Console.WriteLine(created.RootElement);
}

using (var groups = await acre.CapabilityGroups.ListAsync())
using (var group = await acre.CapabilityGroups.GetAsync("logistics.shipping"))
{
    Console.WriteLine(groups.RootElement);
    Console.WriteLine(group.RootElement);
}

using (var updated = await acre.CapabilityGroups.UpdateAsync(
    "logistics.shipping",
    new
    {
        id = "logistics.shipping",
        name = "Shipping and tracking",
        description = "Authoritative shipment capabilities.",
        capability_ids = new[] { "carrier.get_tracking" },
        workspace_id = "local"
    }))
{
    Console.WriteLine(updated.RootElement);
}

using (var deleted = await acre.CapabilityGroups.DeleteAsync(
    "logistics.shipping"))
{
    Console.WriteLine(deleted.RootElement);
}
```

## 18. Executor CRUD

Register secret references, never raw credentials:

```csharp
using (var created = await acre.Executors.CreateAsync(new
{
    id = "orders-http",
    type = "HTTP",
    configuration = new
    {
        base_url = "https://orders.internal.example"
    },
    credential_ref = "secret://acre/orders-api",
    workspace_id = "local"
}))
{
    Console.WriteLine(created.RootElement);
}

using (var executors = await acre.Executors.ListAsync())
using (var executor = await acre.Executors.GetAsync("orders-http"))
{
    Console.WriteLine(executors.RootElement);
    Console.WriteLine(executor.RootElement);
}

using (var updated = await acre.Executors.UpdateAsync(
    "orders-http",
    new
    {
        id = "orders-http",
        type = "HTTP",
        configuration = new
        {
            base_url = "https://orders-v2.internal.example"
        },
        credential_ref = "secret://acre/orders-api",
        workspace_id = "local"
    }))
{
    Console.WriteLine(updated.RootElement);
}

using (var deleted = await acre.Executors.DeleteAsync("orders-http"))
{
    Console.WriteLine(deleted.RootElement);
}
```

## 19. Prepare, execute and verify an action

Prepare without executing:

```csharp
using (var prepared = await acre.Actions.PrepareAsync(new
{
    run_id = run.RunId,
    capability = "orders.mark_shipped",
    arguments = new
    {
        order_id = "1842"
    },
    execution_mode = "MANAGED"
}))
{
    var actionId = prepared.RootElement
        .GetProperty("action_id")
        .GetString();
    if (String.IsNullOrWhiteSpace(actionId))
    {
        throw new InvalidOperationException("ACRE returned no action_id.");
    }

    using (var action = await acre.Actions.GetAsync(actionId))
    {
        Console.WriteLine(action.RootElement);
    }

    using (var executed = await acre.Actions.ExecuteAsync(actionId))
    {
        Console.WriteLine(executed.RootElement);
    }

    using (var verified = await acre.Actions.VerifyAsync(
        actionId,
        new
        {
            observed_state = new
            {
                order_status = "SHIPPED"
            }
        }))
    {
        Console.WriteLine(verified.RootElement);
    }
}
```

## 20. Authorize or repair an action

Authorization is separate from semantic confidence:

```csharp
var actionId = "act_123"; // From PrepareAsync or PendingAction.

using (var authorized = await acre.Actions.AuthorizeAsync(actionId))
{
    Console.WriteLine(authorized.RootElement);
}
```

Request a repair after a failed execution or postcondition:

```csharp
using (var repaired = await acre.Actions.RepairAsync(actionId))
{
    Console.WriteLine(repaired.RootElement);
}
```

## 21. Cancellation and timeouts

```csharp
using (var timeout = new CancellationTokenSource(TimeSpan.FromSeconds(30)))
{
    try
    {
        var result = await acre.Runs.RunAsync(
            new RunRequest(
                "Find the latest invoice status.",
                new[] { "invoices.get" }),
            timeout.Token);

        Console.WriteLine(result.Status);
    }
    catch (OperationCanceledException)
    {
        Console.WriteLine("The local wait was cancelled or timed out.");
    }
}
```

Cancelling the local token does not automatically cancel the server-side Run.
Call `acre.Runs.CancelAsync(runId)` when the Run itself must be cancelled.

## 22. HTTP and API errors

```csharp
try
{
    var run = await acre.Runs.GetAsync("run_does_not_exist");
}
catch (AcreException error)
{
    Console.WriteLine(error.StatusCode);
    Console.WriteLine(error.ResponseBody);
}
```

## 23. Minimal .NET Framework 4.8 console program

This form does not require top-level statements:

```csharp
using System;
using System.Threading.Tasks;
using Acre.Client;

internal static class Program
{
    private static void Main()
    {
        MainAsync().GetAwaiter().GetResult();
    }

    private static async Task MainAsync()
    {
        using (var acre = new AcreClient(new AcreClientOptions(
            new Uri("http://127.0.0.1:8000"))))
        {
            var result = await acre.Runs.RunAsync(new RunRequest(
                "Find the current status of order 1842.",
                new[] { "orders.get" }));

            Console.WriteLine(result.Status);
        }
    }
}
```

For older executable projects, enable automatic binding redirects:

```xml
<PropertyGroup>
  <AutoGenerateBindingRedirects>true</AutoGenerateBindingRedirects>
  <GenerateBindingRedirectsOutputType>true</GenerateBindingRedirectsOutputType>
</PropertyGroup>
```

## 24. Minimal .NET 10 console program

```csharp
using Acre.Client;

using var acre = new AcreClient(new AcreClientOptions(
    new Uri("http://127.0.0.1:8000")));

var result = await acre.Runs.RunAsync(new RunRequest(
    "Find the current status of order 1842.",
    new[] { "orders.get" }));

Console.WriteLine(result.Status);
```

## 25. Grounded answer with application-scoped local context

```csharp
var localContext = new AcreLocalContext();
localContext.Set(authorizedDossier); // object already authorized by the host

acre.Local.Register(new AcreLocalCapabilityRegistration(
    new AcreCapabilityDefinition(
        "dossier.read_summary",
        "Read the already-authorized dossier",
        OperationClass.Read),
    async (arguments, execution, cancellationToken) =>
        await execution.LocalContext
            .GetRequired<AuthorizedDossier>()
            .ReadSummaryAsync(cancellationToken)));

var run = await acre.Runs.RunAsync(
    new RunRequest(
        "Hoe hoog is de huidige hypotheek?",
        new[] { "dossier.read_summary" },
        ExecutionMode.ByoExecutor,
        CapabilityMode: CapabilityMode.Explicit,
        Response: new AcreResponseOptions(AcreResponseMode.Answer)),
    new AcreRunExecutionOptions(localContext));

Console.WriteLine(run.Answer?.Status);
Console.WriteLine(run.Answer?.Text);
foreach (var evidenceId in run.Answer?.EvidenceRefs ?? Array.Empty<string>())
    Console.WriteLine(evidenceId);
```

The dossier object and its authorization data are never serialized. Only the
callback's sanitized observed result is reported to ACRE.

## Notes

- Dispose `AcreClient` when it creates its own `HttpClient`.
- Do not dispose a shared injected `HttpClient` through `AcreClient`; the SDK
  deliberately leaves injected clients alive.
- Dispose every returned `JsonDocument` after use.
- Do not treat executor output, model output or external events as verified
  facts. Verification remains an explicit ACRE responsibility.
- Use idempotency keys for operations that may be retried.
- Keep secrets in the host application's secret store and register only a
  `credential_ref` with ACRE.
- Install package `Acre.Sdk`; the source-compatible namespace is `Acre.Client`.

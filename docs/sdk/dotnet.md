# .NET SDK

`Acre.Sdk` is the official .NET client package for ACRE Public API v1.1. Version `0.3.0-beta.1`
targets `netstandard2.0` so one package works in both:

| Consumer | Supported |
|---|---|
| .NET Framework 4.8 | Yes |
| .NET 8/9/10+ | Yes |

All SDK examples are collected in
[`sdk/dotnet/EXAMPLES.md`](../../sdk/dotnet/EXAMPLES.md).

A separate `net10.0` build is not currently necessary. Modern .NET continues
to consume .NET Standard 2.0 libraries. A second target should only be added if
the SDK later needs a genuinely modern runtime feature, not merely because the
consumer application moves to .NET 10.

## Create a client

The same code works from .NET Framework 4.8 and modern .NET:

```csharp
using Acre.Client;

var acre = new AcreClient(new AcreClientOptions(
    new Uri("http://127.0.0.1:8000")));

var result = await acre.Runs.RunAsync(new RunRequest(
    "Check invoice INV-2044.",
    new[] { "invoices.get" }));

Console.WriteLine(result.Status);
```

For applications with dependency injection or a centrally managed
`HttpClient`, inject it instead of letting the SDK create one:

```csharp
var acre = new AcreClient(new AcreClientOptions(
    new Uri("http://127.0.0.1:8000"),
    ApiKey: null,
    HttpClient: sharedHttpClient));
```

## Runs, Goals and verified actions

```csharp
var run = await acre.Runs.RunAsync(new RunRequest(
    "Mark order 1842 as shipped.",
    new[] { "orders.get", "orders.mark_shipped" }));

var frontier = await acre.Runs.FrontierAsync(run.RunId);
var evidence = await acre.Runs.EvidenceAsync(run.RunId);

var goal = await acre.Goals.CreateAsync(new GoalRequest(
    "Keep shipment SH-381 progressing until delivered."));

var childRuns = await acre.Goals.RunsAsync(goal.GoalId);
```

The client exposes Runs, Goals, actions, capabilities, capability groups and
executors. Raw introspection responses use `JsonDocument` so new additive API
fields do not require an SDK release.

## Local/BYO executors

Callbacks and credentials remain inside the application process:

```csharp
acre.LocalExecutors.Register(
    "orders.get",
    (arguments, cancellationToken) =>
    {
        var orderId = arguments["order_id"].ToString();
        var observed = new Dictionary<string, object?>
        {
            ["order.id"] = orderId,
            ["order.status"] = "PROCESSING"
        };
        return Task.FromResult(observed);
    });

var result = await acre.Runs.RunWithLocalExecutorsAsync(new RunRequest(
    "Read order 1842.",
    new[] { "orders.get" },
    ExecutionMode.ByoExecutor));
```

Execution result reporting does not grant verified provenance by itself. ACRE
still requires the independent read-back configured by the capability.

For an application-authorized object, use per-Run local context instead of
making a model select its private identifier:

```csharp
var local = new AcreLocalContext();
local.Set(authorizedCase);

acre.Local.Register(new AcreLocalCapabilityRegistration(
    new AcreCapabilityDefinition("case.read_summary", "Read authorized case", OperationClass.Read),
    async (_, execution, cancellationToken) =>
        await execution.LocalContext.GetRequired<AuthorizedCase>()
            .ReadSummaryAsync(cancellationToken)));

var request = new RunRequest(
    "What is the current balance?",
    new[] { "case.read_summary" },
    ExecutionMode.ByoExecutor,
    CapabilityMode: CapabilityMode.Explicit,
    Response: new AcreResponseOptions(AcreResponseMode.Answer));

var result = await acre.Runs.RunAsync(
    request,
    new AcreRunExecutionOptions(local));

Console.WriteLine(result.Answer?.Text);
```

## Grounded answer and bounded decision

One Run can return both outputs over the same evidence:

```csharp
var result = await acre.Runs.RunAsync(new RunRequest(
    "Check dossier readiness and determine the next step.",
    new[] { "dossier.read_summary", "dossier.validate", "hdn.get_statuses" },
    ExecutionMode.ByoExecutor,
    CapabilityMode: CapabilityMode.Explicit,
    Outputs: new AcreOutputOptions(
        Answer: new AcreAnswerOutputOptions(Locale: "nl-NL", Style: "CONCISE"),
        Decision: new AcreDecisionOutputOptions(
            "Which next step is appropriate?",
            new[]
            {
                new AcreDecisionOption("REQUEST_DOCUMENT", "Request a missing document."),
                new AcreDecisionOption("MANUAL_REVIEW", "Review conflicting data."),
                new AcreDecisionOption("NO_ACTION", "No follow-up action is needed.")
            }))));

Console.WriteLine(result.Outputs?.Decision?.SelectedOptionId);
Console.WriteLine(result.Outputs?.Answer?.Text);
```

`Runs.AnswerAsync` and `Runs.DecideAsync` are convenience wrappers over the
same `/v1/runs` lifecycle. A decision selects but never executes an option.
The older `Response: new AcreResponseOptions(AcreResponseMode.Answer)` and
`result.Answer` remain supported.

`AcreLocalContext` stays in the consuming process and is not sent to the ACRE
server or semantic model. See [local context](local-context.md) and
[grounded Run answers](../runs/answers.md).

## Build and pack

Install a current .NET SDK, then run from the ACRE repository:

```powershell
dotnet restore sdk/dotnet/Acre.Client/Acre.Client.csproj
dotnet pack sdk/dotnet/Acre.Client/Acre.Client.csproj `
  --configuration Release `
  --output sdk/dotnet/artifacts
```

Or use:

```powershell
sdk/dotnet/pack.ps1
```

The output is `sdk/dotnet/artifacts/Acre.Sdk.0.3.0-beta.1.nupkg`.

## Use it from another repository

### Option 1: local NuGet feed — recommended during development

Build the package in the ACRE repository. In the consuming repository, add a
`NuGet.config` pointing to the artifact directory:

```xml
<?xml version="1.0" encoding="utf-8"?>
<configuration>
  <packageSources>
    <add key="nuget.org" value="https://api.nuget.org/v3/index.json" />
    <add key="acre-local" value="C:\src\acre\sdk\dotnet\artifacts" />
  </packageSources>
</configuration>
```

Then add the package.

For an SDK-style project:

```powershell
dotnet add package Acre.Sdk --version 0.3.0-beta.1
```

For a classic .NET Framework 4.8 project, use Visual Studio's Package Manager
Console:

```powershell
Install-Package Acre.Sdk -Version 0.3.0-beta.1
```

Or place this in an SDK-style `.csproj` targeting `net48`:

```xml
<ItemGroup>
  <PackageReference Include="Acre.Sdk" Version="0.3.0-beta.1" />
</ItemGroup>
```

NuGet installs the required `System.Text.Json` and async-interface packages.

### Option 2: Git submodule and ProjectReference

Use this when both repositories are developed together and every consumer may
build the SDK from source:

```powershell
git submodule add https://github.com/Berndwl/acre.git vendor/acre
```

```xml
<ItemGroup>
  <ProjectReference Include="vendor\acre\sdk\dotnet\Acre.Client\Acre.Client.csproj" />
</ItemGroup>
```

Local NuGet packages are generally more predictable for older, non-SDK-style
.NET Framework projects.

### Option 3: GitHub Packages

For team-wide versioned consumption, publish the `.nupkg`:

```powershell
dotnet nuget push sdk/dotnet/artifacts/Acre.Sdk.0.3.0-beta.1.nupkg `
  --source https://nuget.pkg.github.com/Berndwl/index.json `
  --api-key $env:GITHUB_TOKEN
```

The consuming repository then adds that source to `NuGet.config` and uses the
same `PackageReference`. Keep credentials outside the checked-in file.

## .NET Framework 4.8 notes

- Prefer `PackageReference` where possible so transitive dependencies are
  restored automatically.
- For older executable projects, enable automatic assembly binding redirects:

```xml
<PropertyGroup>
  <AutoGenerateBindingRedirects>true</AutoGenerateBindingRedirects>
  <GenerateBindingRedirectsOutputType>true</GenerateBindingRedirectsOutputType>
</PropertyGroup>
```

- Reuse an injected `HttpClient` in long-running desktop or service processes.
- The SSE event API returns `IAsyncEnumerable<T>`. Normal Run/Goal calls only
  require `Task` and work with ordinary async/await in .NET Framework 4.8.

## Compatibility verification

`sdk/dotnet/Acre.Client.CompatibilitySmoke` serializes a real Run request and
deserializes a stubbed API response on both `net48` and `net10.0`. Run it on a
host with the .NET 10 SDK:

```powershell
dotnet run --project sdk/dotnet/Acre.Client.CompatibilitySmoke/Acre.Client.CompatibilitySmoke.csproj --framework net48
dotnet run --project sdk/dotnet/Acre.Client.CompatibilitySmoke/Acre.Client.CompatibilitySmoke.csproj --framework net10.0
```

The compatibility project has passed successfully for both `net48` and
`net10.0` with .NET SDK 10.0.401. Keep normal API integration tests in the
release pipeline as well; this test deliberately performs no network request
unless `ACRE_RUN_SMOKE=true` is set.

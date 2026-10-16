# Acre.Sdk

`Acre.Sdk` is the official provider-neutral .NET SDK for ACRE Public API v1.1.

The package targets `netstandard2.0`, so the same package can be consumed by
.NET Framework 4.8 and modern .NET applications, including .NET 10.

```powershell
Install-Package Acre.Sdk -Version 0.3.0-beta.1
```

```csharp
var acre = new AcreClient(new AcreClientOptions(
    new Uri("http://127.0.0.1:8000")));

var result = await acre.Runs.RunAsync(new RunRequest(
    "Check invoice INV-2044.",
    new[] { "invoices.get" }));
```

Runs may request a grounded answer, a bounded decision, or both through
`AcreOutputOptions`. Read them from `result.Outputs.Answer` and
`result.Outputs.Decision`; a decision never executes the selected option.

See the [.NET SDK guide](https://github.com/Berndwl/acre/blob/master/docs/sdk/dotnet.md)
for packaging, local feeds, project references, .NET Framework 4.8 notes, and
BYO executor examples. The repository also contains the
[complete examples file](https://github.com/Berndwl/acre/blob/master/sdk/dotnet/EXAMPLES.md).

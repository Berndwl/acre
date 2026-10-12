# Acre.Sdk NuGet package

The official package ID is `Acre.Sdk`; the C# namespace remains `Acre.Client`
for source compatibility. Release `0.2.0-beta.1` targets `netstandard2.0` and
has been compiled and executed from consumers targeting both `net48` and
`net10.0`.

```xml
<PackageReference Include="Acre.Sdk" Version="0.2.0-beta.1" />
```

Build a local package with:

```powershell
dotnet pack sdk/dotnet/Acre.Client/Acre.Client.csproj `
  -c Release -o sdk/dotnet/artifacts
```

Add `sdk/dotnet/artifacts` as a local NuGet source in the consuming repository.
The package includes XML documentation, symbols in the companion `.snupkg`, and
the package README. The repository currently declares Apache-2.0 as its package
license expression; release publication should also ensure the repository's
root license file and release policy are present and approved.

The SDK is provider-neutral and exposes Runs, Goals, actions, discovery,
capability groups, local capabilities, scoped local context, and grounded answer
DTOs. It does not package benchmark or model-provider internals.


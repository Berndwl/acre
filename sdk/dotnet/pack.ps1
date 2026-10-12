param(
    [string]$Configuration = "Release",
    [string]$Output = (Join-Path $PSScriptRoot "artifacts")
)

$ErrorActionPreference = "Stop"
$project = Join-Path $PSScriptRoot "Acre.Client\Acre.Client.csproj"

if (-not (Get-Command dotnet -ErrorAction SilentlyContinue)) {
    throw "A current .NET SDK is required to pack Acre.Sdk."
}

New-Item -ItemType Directory -Force -Path $Output | Out-Null
dotnet restore $project
dotnet pack $project --configuration $Configuration --no-restore --output $Output

param(
    [string]$Binary = $env:ACRE_LLAMA_SERVER,
    [string]$ModelPath = $env:ACRE_GENUI_GGUF,
    [int]$Port = 1237,
    [int]$ContextSize = 4096,
    [int]$GpuLayers = 99
)
$ErrorActionPreference = 'Stop'
$workspacePath = Split-Path -Parent $PSScriptRoot
$chatLogs = Join-Path $workspacePath '.cache'
New-Item -ItemType Directory -Force -Path $chatLogs | Out-Null
if (-not $Binary) {
    $binaryCommand = Get-Command llama-server -ErrorAction SilentlyContinue
    if ($binaryCommand) { $Binary = $binaryCommand.Source }
    elseif (Test-Path -LiteralPath 'C:/llamacpp/bin/llama-server.exe') { $Binary = 'C:/llamacpp/bin/llama-server.exe' }
}
if (-not $Binary -or -not (Test-Path -LiteralPath $Binary)) { throw 'Geef het pad naar llama-server.exe op met -Binary of ACRE_LLAMA_SERVER.' }
if (-not $ModelPath) {
    $cacheRoots = @('C:/llamacpp/unsloth', (Join-Path $env:USERPROFILE '.cache/huggingface/hub'))
    if ($env:HF_HUB_CACHE) { $cacheRoots = @($env:HF_HUB_CACHE) + $cacheRoots }
    elseif ($env:HF_HOME) { $cacheRoots = @((Join-Path $env:HF_HOME 'hub')) + $cacheRoots }
    foreach ($cacheRoot in $cacheRoots) {
        $snapshotRoot = Join-Path $cacheRoot 'models--unsloth--gemma-4-E4B-it-qat-GGUF/snapshots'
        if (Test-Path -LiteralPath $snapshotRoot) {
            $cachedModel = Get-ChildItem -LiteralPath $snapshotRoot -Recurse -Filter 'gemma-4-E4B-it-qat-UD-Q4_K_XL.gguf' |
                Where-Object { Test-Path -LiteralPath $_.FullName } | Sort-Object LastWriteTime -Descending | Select-Object -First 1
            if ($cachedModel) { $ModelPath = $cachedModel.FullName; break }
        }
    }
}
if (-not $ModelPath -or -not (Test-Path -LiteralPath $ModelPath)) { throw 'Het E4B UD-Q4_K_XL-model is niet lokaal gevonden. Geef -ModelPath op. Dit script downloadt geen model.' }
$existing = $null
try { $existing = Invoke-RestMethod -Uri "http://127.0.0.1:$Port/v1/models" -TimeoutSec 2 } catch {}
if ($existing) {
    if ($existing.data.id -contains 'genui-gemma-e4b') { Write-Output "GenUI Gemma-server is beschikbaar op http://127.0.0.1:$Port/v1"; return }
    throw "Poort $Port heeft al een andere modelserver. Kies -Port en stel ACRE_GENUI_CHAT_URL in op de ACRE-server."
}
$chatArguments = @('-m', ('"' + $ModelPath + '"'), '--host', '127.0.0.1', '--port', "$Port", '--alias', 'genui-gemma-e4b',
    '-c', "$ContextSize", '-ngl', "$GpuLayers", '-np', '1', '-fa', 'on', '-ctk', 'q8_0', '-ctv', 'q8_0',
    '--reasoning', 'off', '--offline', '--cache-ram', '0')
$chatProcess = Start-Process -FilePath $Binary -ArgumentList $chatArguments -WindowStyle Hidden -PassThru `
    -RedirectStandardOutput (Join-Path $chatLogs 'genui-chat-llama.log') -RedirectStandardError (Join-Path $chatLogs 'genui-chat-llama-error.log')
Write-Output "GenUI Gemma-server gestart: PID $($chatProcess.Id), http://127.0.0.1:$Port/v1"
Write-Output "Model: $ModelPath"
Write-Output "Logs: $chatLogs/genui-chat-llama-error.log"

#requires -Version 5.1
param(
    [Parameter(Mandatory = $true)]
    [string]$ModelKey,

    [Parameter(Mandatory = $true)]
    [string]$Identifier,

    [Parameter(Mandatory = $true)]
    [int]$ContextLength,

    [Parameter(Mandatory = $true)]
    [string]$EvidenceOut,

    [Parameter(Mandatory = $true, ValueFromRemainingArguments = $true)]
    [string[]]$Command
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Get-LoadedModels {
    $raw = (& lms ps --json 2>&1 | Out-String).Trim()
    if ($LASTEXITCODE -ne 0) { throw "lms ps failed: $raw" }
    if ([string]::IsNullOrWhiteSpace($raw)) { return @() }
    foreach ($model in ($raw | ConvertFrom-Json)) { Write-Output $model }
}

function Get-VramUsedMb {
    $raw = (& nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits 2>$null |
        Select-Object -First 1)
    if ([string]::IsNullOrWhiteSpace($raw)) { return $null }
    return [int]$raw.Trim()
}

function Wait-ForModelCount {
    param([int]$Count, [int]$TimeoutSeconds = 180)
    $deadline = [DateTimeOffset]::UtcNow.AddSeconds($TimeoutSeconds)
    do {
        $models = @(Get-LoadedModels)
        if ($models.Count -eq $Count) { return $models }
        Start-Sleep -Milliseconds 250
    } while ([DateTimeOffset]::UtcNow -lt $deadline)
    throw "Timed out waiting for $Count loaded model(s)."
}

$evidencePath = [IO.Path]::GetFullPath($EvidenceOut)
$evidenceDirectory = Split-Path -Parent $evidencePath
if (-not [string]::IsNullOrWhiteSpace($evidenceDirectory)) {
    New-Item -ItemType Directory -Path $evidenceDirectory -Force | Out-Null
}

$before = @(Get-LoadedModels)
$beforeVram = Get-VramUsedMb
foreach ($model in $before) {
    if ([string]::IsNullOrWhiteSpace([string]$model.identifier)) {
        throw 'Refusing to unload a model with no explicit identifier.'
    }
    & lms unload ([string]$model.identifier) | Out-Host
    if ($LASTEXITCODE -ne 0) { throw "Failed to unload $($model.identifier)." }
}
$empty = @(Wait-ForModelCount 0)
if ($empty.Count -ne 0) { throw 'Model memory did not reach an empty state.' }
$freedVram = Get-VramUsedMb

$loadStarted = [Diagnostics.Stopwatch]::StartNew()
& lms load $ModelKey `
    --identifier $Identifier `
    --context-length $ContextLength `
    --gpu max `
    --parallel 1 `
    --yes | Out-Host
if ($LASTEXITCODE -ne 0) { throw "Failed to load $ModelKey." }
$loaded = @(Wait-ForModelCount 1)
$loadStarted.Stop()
if ($loaded[0].identifier -ne $Identifier) {
    throw "Loaded identifier '$($loaded[0].identifier)' does not match '$Identifier'."
}
if ([int]$loaded[0].contextLength -ne $ContextLength) {
    throw "Loaded context '$($loaded[0].contextLength)' does not match '$ContextLength'."
}

$env:BENCHRUN_MODEL_LOAD_MS = [string][math]::Round($loadStarted.Elapsed.TotalMilliseconds, 3)
$env:BENCHRUN_MODEL_ISOLATION_VERIFIED = 'true'
$env:BENCHRUN_OTHER_MODELS_LOADED_JSON = '[]'
$exitCode = 1
try {
    if ($Command.Count -eq 1) {
        & $Command[0]
    }
    else {
        & $Command[0] $Command[1..($Command.Count - 1)]
    }
    $exitCode = $LASTEXITCODE
}
finally {
    & lms unload $Identifier | Out-Host
    if ($LASTEXITCODE -ne 0) { throw "Failed to unload $Identifier after the run." }
    $after = @(Wait-ForModelCount 0)
    $afterVram = Get-VramUsedMb
    [ordered]@{
        schema_version = 1
        model_key = $ModelKey
        identifier = $Identifier
        context_length = $ContextLength
        models_before = $before
        vram_before_mb = $beforeVram
        vram_after_initial_unload_mb = $freedVram
        model_load_ms = [math]::Round($loadStarted.Elapsed.TotalMilliseconds, 3)
        sole_model_verified = $true
        other_models_loaded = @()
        command = $Command
        command_exit_code = $exitCode
        models_after = $after
        vram_after_final_unload_mb = $afterVram
        recorded_at_utc = [DateTimeOffset]::UtcNow.ToString('O')
    } | ConvertTo-Json -Depth 20 | Set-Content -LiteralPath $evidencePath -Encoding utf8
}

exit $exitCode

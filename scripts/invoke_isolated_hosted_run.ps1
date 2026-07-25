#requires -Version 5.1
param(
    [Parameter(Mandatory = $true)]
    [string]$Provider,

    [Parameter(Mandatory = $true)]
    [string]$Model,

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
    foreach ($row in ($raw | ConvertFrom-Json)) { Write-Output $row }
}

function Wait-ForEmptyModelMemory {
    $deadline = [DateTimeOffset]::UtcNow.AddSeconds(180)
    do {
        $loaded = @(Get-LoadedModels)
        if ($loaded.Count -eq 0) { return }
        Start-Sleep -Milliseconds 250
    } while ([DateTimeOffset]::UtcNow -lt $deadline)
    throw 'Timed out waiting for local model memory to become empty.'
}

$before = @(Get-LoadedModels)
foreach ($loadedModel in $before) {
    if ([string]::IsNullOrWhiteSpace([string]$loadedModel.identifier)) {
        throw 'Refusing to unload a local model with no explicit identifier.'
    }
    & lms unload ([string]$loadedModel.identifier) | Out-Host
    if ($LASTEXITCODE -ne 0) { throw "Failed to unload $($loadedModel.identifier)." }
}
Wait-ForEmptyModelMemory

$env:BENCHRUN_MODEL_LOAD_APPLICABLE = 'false'
$env:BENCHRUN_MODEL_ISOLATION_VERIFIED = 'true'
$env:BENCHRUN_OTHER_MODELS_LOADED_JSON = '[]'
$exitCode = 1
try {
    if ($Command.Count -eq 1) { & $Command[0] }
    else { & $Command[0] $Command[1..($Command.Count - 1)] }
    $exitCode = $LASTEXITCODE
}
finally {
    $after = @(Get-LoadedModels)
    if ($after.Count -ne 0) { throw 'A local model was loaded during the hosted run.' }
    $evidencePath = [IO.Path]::GetFullPath($EvidenceOut)
    $evidenceDirectory = Split-Path -Parent $evidencePath
    if (-not [string]::IsNullOrWhiteSpace($evidenceDirectory)) {
        New-Item -ItemType Directory -Path $evidenceDirectory -Force | Out-Null
    }
    [ordered]@{
        schema_version = 1
        provider = $Provider
        model = $Model
        model_load_applicable = $false
        local_models_before = $before
        sole_model_verified = $true
        other_models_loaded = @()
        command = $Command
        command_exit_code = $exitCode
        local_models_after = $after
        recorded_at_utc = [DateTimeOffset]::UtcNow.ToString('O')
    } | ConvertTo-Json -Depth 20 | Set-Content -LiteralPath $evidencePath -Encoding utf8
}

exit $exitCode

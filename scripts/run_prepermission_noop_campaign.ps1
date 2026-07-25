#requires -Version 5.1
param(
    [Parameter(Mandatory = $true)]
    [string]$BaselineProductRoot,

    [Parameter(Mandatory = $true)]
    [string]$CandidateProductRoot,

    [Parameter(Mandatory = $true)]
    [string]$BaselineProductSha,

    [Parameter(Mandatory = $true)]
    [string]$CandidateProductSha,

    [Parameter(Mandatory = $true)]
    [ValidateSet('development', 'repeat', 'validation')]
    [string]$Phase,

    [ValidatePattern('^[a-z0-9][a-z0-9-]*$')]
    [string]$CampaignId = 'prepermission-noop-validation-v1',

    [ValidateSet('development', 'read-only-memory-development', 'explicit-memory-empty-development', 'memory-tool-budget-v3-development')]
    [string]$DevelopmentCaseSet = 'development',

    [ValidateSet('validation', 'read-only-memory-validation', 'explicit-memory-empty-validation', 'memory-tool-budget-v3-validation')]
    [string]$ValidationCaseSet = 'validation'
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$modelId = 'liquid/lfm2.5-1.2b'
$evaluator = [IO.Path]::GetFullPath((Resolve-Path (Join-Path $PSScriptRoot '..')))
$probeScript = Join-Path $PSScriptRoot 'run_context_autoload_probe.ps1'
$phaseRoot = Join-Path $evaluator "runs\$CampaignId\$Phase"

function Write-JsonFile {
    param([string]$Path, [object]$Value)
    $Value | ConvertTo-Json -Depth 20 | Set-Content -LiteralPath $Path -Encoding utf8
}

function Get-LoadedModels {
    $raw = (& lms ps --json 2>&1 | Out-String).Trim()
    if ($LASTEXITCODE -ne 0) { throw "lms ps failed: $raw" }
    if ([string]::IsNullOrWhiteSpace($raw)) { return @() }
    $parsed = $raw | ConvertFrom-Json
    foreach ($model in $parsed) { Write-Output $model }
}

function Get-NativeTargetInstances {
    $listing = Invoke-RestMethod -Uri 'http://127.0.0.1:1234/api/v1/models'
    $matches = @($listing.models | Where-Object { $_.key -eq $modelId })
    if ($matches.Count -ne 1) { throw 'Native listing did not contain exactly one target catalog entry.' }
    foreach ($instance in @($matches[0].loaded_instances)) { Write-Output $instance }
}

function Assert-SoleTarget {
    param([int]$Context, [string]$Stage)
    $models = @(Get-LoadedModels)
    if ($models.Count -ne 1 -or $models[0].identifier -ne $modelId) {
        throw "$Stage requires exactly the target model and no unrelated loaded instance."
    }
    if ([int]$models[0].contextLength -ne $Context) {
        throw "$Stage expected CLI context $Context, found $($models[0].contextLength)."
    }
    $native = @(Get-NativeTargetInstances)
    if ($native.Count -ne 1 -or [string]$native[0].id -ne $modelId) {
        throw "$Stage requires exactly one native target instance."
    }
    if ([int]$native[0].config.context_length -ne $Context) {
        throw "$Stage expected native context $Context, found $($native[0].config.context_length)."
    }
    return [pscustomobject]@{ lms = $models[0]; native = $native[0] }
}

function Wait-ForLoadedCount {
    param([int]$Count, [int]$TimeoutSeconds = 120)
    $deadline = [DateTimeOffset]::UtcNow.AddSeconds($TimeoutSeconds)
    do {
        $models = @(Get-LoadedModels)
        if ($models.Count -eq $Count) { return $models }
        Start-Sleep -Milliseconds 250
    } while ([DateTimeOffset]::UtcNow -lt $deadline)
    throw "Timed out waiting for $Count loaded model(s)."
}

function Unload-VerifiedTarget {
    $models = @(Get-LoadedModels)
    if ($models.Count -eq 0) { return }
    if ($models.Count -ne 1 -or $models[0].identifier -ne $modelId) {
        throw 'Refusing to unload because an unexpected model is present.'
    }
    & lms unload $modelId | Out-Host
    if ($LASTEXITCODE -ne 0) { throw 'LM Studio unload failed.' }
    $remaining = @(Wait-ForLoadedCount 0)
    if ($remaining.Count -ne 0) { throw 'LM Studio did not reach an empty state.' }
}

function Invoke-NativeLoad {
    param([object]$Config)
    $body = [ordered]@{
        model = $modelId
        context_length = [int]$Config.context_length
        flash_attention = [bool]$Config.flash_attention
        offload_kv_cache_to_gpu = [bool]$Config.offload_kv_cache_to_gpu
        echo_load_config = $true
    }
    if ($null -ne $Config.eval_batch_size) {
        $body['eval_batch_size'] = [int]$Config.eval_batch_size
    }
    $response = Invoke-RestMethod `
        -Method Post `
        -Uri 'http://127.0.0.1:1234/api/v1/models/load' `
        -ContentType 'application/json' `
        -Body ($body | ConvertTo-Json) `
        -TimeoutSec 180
    if ($response.status -ne 'loaded' -or [string]$response.instance_id -ne $modelId) {
        throw 'Native load response did not identify the expected loaded target.'
    }
    @(Wait-ForLoadedCount 1) | Out-Null
    Assert-SoleTarget ([int]$Config.context_length) 'native load' | Out-Null
}

function Assert-NativeConfigEqual {
    param([object]$Expected, [object]$Actual)
    $expectedFields = @($Expected.PSObject.Properties.Name | Sort-Object)
    $actualFields = @($Actual.PSObject.Properties.Name | Sort-Object)
    if (($expectedFields -join "`n") -ne ($actualFields -join "`n")) {
        throw 'Restored native configuration fields differ from the original.'
    }
    foreach ($property in $Expected.PSObject.Properties) {
        if ($property.Value -ne $Actual.($property.Name)) {
            throw "Restored native field '$($property.Name)' differs from the original."
        }
    }
}

function Invoke-ProbeArm {
    param([string]$Name, [string]$ProductRoot, [string]$ProductSha, [string]$CaseSet)
    & $probeScript `
        -ProductRoot $ProductRoot `
        -OutputRoot (Join-Path $phaseRoot $Name) `
        -ExpectedProductSha $ProductSha `
        -CaseSet $CaseSet `
        -ContextWindowTokens 16384 `
        -ExpectedInitialLoadedContextTokens 16384 `
        -ExpectedFinalLoadedContextTokens 16384
    if ($LASTEXITCODE -ne 0) { throw "Probe arm '$Name' failed." }
}

$dirty = (git -C $evaluator status --porcelain | Out-String).Trim()
if (-not [string]::IsNullOrWhiteSpace($dirty)) { throw "Evaluator worktree is dirty:`n$dirty" }
if (Test-Path -LiteralPath $phaseRoot) {
    $existing = @(Get-ChildItem -LiteralPath $phaseRoot -Force -ErrorAction SilentlyContinue)
    if ($existing.Count -gt 0) { throw "Phase output already exists: $phaseRoot" }
}
New-Item -ItemType Directory -Force -Path $phaseRoot | Out-Null

$original = Assert-SoleTarget 8192 'campaign start'
Write-JsonFile (Join-Path $phaseRoot 'provider-original.json') $original
$campaignFailure = $null
$restoreFailure = $null
try {
    Unload-VerifiedTarget
    $campaignConfig = [pscustomobject]@{
        context_length = 16384
        eval_batch_size = $original.native.config.eval_batch_size
        flash_attention = $original.native.config.flash_attention
        offload_kv_cache_to_gpu = $original.native.config.offload_kv_cache_to_gpu
    }
    Invoke-NativeLoad $campaignConfig

    switch ($Phase) {
        'development' {
            Invoke-ProbeArm 'baseline' $BaselineProductRoot $BaselineProductSha $DevelopmentCaseSet
            Invoke-ProbeArm 'candidate' $CandidateProductRoot $CandidateProductSha $DevelopmentCaseSet
        }
        'repeat' {
            Invoke-ProbeArm 'candidate' $CandidateProductRoot $CandidateProductSha $DevelopmentCaseSet
            Invoke-ProbeArm 'baseline' $BaselineProductRoot $BaselineProductSha $DevelopmentCaseSet
        }
        'validation' {
            Invoke-ProbeArm 'baseline' $BaselineProductRoot $BaselineProductSha $ValidationCaseSet
            Invoke-ProbeArm 'candidate' $CandidateProductRoot $CandidateProductSha $ValidationCaseSet
        }
    }
}
catch {
    $campaignFailure = $_.Exception.ToString()
}
finally {
    try {
        Unload-VerifiedTarget
        Invoke-NativeLoad $original.native.config
        $restored = Assert-SoleTarget 8192 'campaign restoration'
        Assert-NativeConfigEqual $original.native.config $restored.native.config
        Write-JsonFile (Join-Path $phaseRoot 'provider-restored.json') ([ordered]@{
            exact = $true
            lms = $restored.lms
            native = $restored.native
            error = $null
        })
    }
    catch {
        $restoreFailure = $_.Exception.ToString()
        Write-JsonFile (Join-Path $phaseRoot 'provider-restored.json') ([ordered]@{
            exact = $false
            error = $restoreFailure
        })
    }
}

if ($null -ne $restoreFailure) {
    throw "Provider restoration failed: $restoreFailure`nCampaign failure: $campaignFailure"
}
if ($null -ne $campaignFailure) { throw $campaignFailure }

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
    [ValidateSet('development', 'repeat', 'validation', 'existing-loaded')]
    [string]$Phase,

    [ValidatePattern('^[a-z0-9][a-z0-9-]*$')]
    [string]$CampaignId = 'context-autoload-alignment-v1'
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

function Get-NativeLoadedConfig {
    $listing = Invoke-RestMethod -Uri 'http://127.0.0.1:1234/api/v1/models'
    $matches = @($listing.models | Where-Object { $_.key -eq $modelId })
    if ($matches.Count -ne 1) { throw 'Native LM Studio listing did not contain exactly one target model.' }
    foreach ($instance in $matches[0].loaded_instances) { Write-Output $instance }
}

function Assert-SoleTarget {
    param([object[]]$Models, [int]$Context, [string]$Stage)
    if ($Models.Count -ne 1 -or $Models[0].identifier -ne $modelId) {
        throw "$Stage requires exactly the target model and no other loaded instance."
    }
    if ([int]$Models[0].contextLength -ne $Context) {
        throw "$Stage expected context $Context, found $($Models[0].contextLength)."
    }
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
    & lms unload $modelId
    if ($LASTEXITCODE -ne 0) { throw 'LM Studio unload failed.' }
    $remaining = @(Wait-ForLoadedCount 0)
    if ($remaining.Count -ne 0) { throw 'LM Studio did not reach an empty state.' }
}

function Assert-OriginalState {
    param([object]$Original, [object]$NativeOriginal)
    $models = @(Get-LoadedModels)
    $matches = $models.Count -eq 1 `
        -and $models[0].modelKey -eq $Original.modelKey `
        -and $models[0].identifier -eq $Original.identifier `
        -and [int]$models[0].contextLength -eq [int]$Original.contextLength `
        -and [int]$models[0].parallel -eq [int]$Original.parallel `
        -and [int64]$models[0].ttlMs -eq [int64]$Original.ttlMs `
        -and $models[0].selectedVariant -eq $Original.selectedVariant
    if (-not $matches) { throw 'Restored lms state differs from the original state.' }

    Assert-SoleTarget $models ([int]$Original.contextLength) 'restoration'
    $native = @(Get-NativeLoadedConfig)
    if ($native.Count -ne 1) { throw 'Native LM Studio state did not expose one restored instance.' }
    if ([string]$native[0].id -ne [string]$NativeOriginal.id) {
        throw 'Restored native provider instance ID differs from the original state.'
    }
    $before = $NativeOriginal.config
    $after = $native[0].config
    $beforeFields = @($before.PSObject.Properties.Name | Sort-Object)
    $afterFields = @($after.PSObject.Properties.Name | Sort-Object)
    if (($beforeFields -join "`n") -ne ($afterFields -join "`n")) {
        throw 'Restored native provider configuration fields differ from the original state.'
    }
    foreach ($property in $before.PSObject.Properties) {
        $field = $property.Name
        if ($property.Value -ne $after.$field) {
            throw "Restored native provider field '$field' differs from the original state."
        }
    }
}

function Invoke-CliOriginalLoad {
    param([object]$Original)
    $ttlSeconds = [math]::Max(1, [int]([int64]$Original.ttlMs / 1000))
    & lms load $Original.modelKey `
        --gpu max `
        --context-length ([int]$Original.contextLength) `
        --parallel ([int]$Original.parallel) `
        --ttl $ttlSeconds `
        --identifier $Original.identifier `
        --yes | Out-Host
    if ($LASTEXITCODE -ne 0) { throw 'LM Studio CLI restoration load failed.' }
    $loaded = @(Wait-ForLoadedCount 1)
    Assert-SoleTarget $loaded ([int]$Original.contextLength) 'CLI restoration load'
}

function Invoke-NativeOriginalLoad {
    param([object]$NativeOriginal)
    $config = $NativeOriginal.config
    $body = [ordered]@{
        model = $modelId
        context_length = [int]$config.context_length
        flash_attention = [bool]$config.flash_attention
        offload_kv_cache_to_gpu = [bool]$config.offload_kv_cache_to_gpu
        echo_load_config = $true
    }
    if ($null -ne $config.eval_batch_size) {
        $body['eval_batch_size'] = [int]$config.eval_batch_size
    }
    Invoke-RestMethod `
        -Method Post `
        -Uri 'http://127.0.0.1:1234/api/v1/models/load' `
        -ContentType 'application/json' `
        -Body ($body | ConvertTo-Json) | Out-Null
    $loaded = @(Wait-ForLoadedCount 1)
    Assert-SoleTarget $loaded ([int]$config.context_length) 'native restoration load'
}

function Restore-OriginalModel {
    param([object]$Original, [object]$NativeOriginal)
    $models = @(Get-LoadedModels)
    if ($models.Count -gt 0 -and ($models.Count -ne 1 -or $models[0].identifier -ne $modelId)) {
        throw 'Refusing provider restoration because an unexpected model is present.'
    }

    try {
        Assert-OriginalState $Original $NativeOriginal
        $script:restoreMode = 'already-exact'
        return
    }
    catch {
        # Continue into the bounded recovery sequence.
    }

    $errors = [Collections.Generic.List[string]]::new()
    for ($attempt = 1; $attempt -le 2; $attempt++) {
        try {
            Unload-VerifiedTarget
            Invoke-CliOriginalLoad $Original
            Assert-OriginalState $Original $NativeOriginal
            $script:restoreMode = "cli-exact-attempt-$attempt"
            return
        }
        catch {
            $errors.Add("CLI attempt ${attempt}: $($_.Exception.Message)")
        }
    }

    try {
        Unload-VerifiedTarget
        Invoke-NativeOriginalLoad $NativeOriginal
        try {
            Assert-OriginalState $Original $NativeOriginal
            $script:restoreMode = 'native-exact-fallback'
            return
        }
        catch {
            $script:restoreMode = 'native-8k-best-effort'
            $errors.Add("Native load restored the 8K target but not every original field: $($_.Exception.Message)")
        }
    }
    catch {
        $errors.Add("Native fallback: $($_.Exception.Message)")
        try {
            Unload-VerifiedTarget
            Invoke-CliOriginalLoad $Original
            Assert-OriginalState $Original $NativeOriginal
            $script:restoreMode = 'cli-exact-final-fallback'
            return
        }
        catch {
            $errors.Add("Final CLI fallback: $($_.Exception.Message)")
        }
    }

    $settled = @(Get-LoadedModels)
    if ($settled.Count -ne 1 -or $settled[0].identifier -ne $modelId -or [int]$settled[0].contextLength -ne 8192) {
        throw "Provider restoration failed and no safe 8K target remains. $($errors -join ' | ')"
    }
    throw "Provider reached a safe 8K fallback but exact restoration failed. $($errors -join ' | ')"
}

function Invoke-ProbeArm {
    param(
        [string]$Name,
        [string]$ProductRoot,
        [string]$ProductSha,
        [string]$CaseSet,
        [int]$ContextWindow,
        [int]$InitialContext,
        [int]$FinalContext,
        [switch]$RequireModelAutoloadReady,
        [switch]$AllowWarmupDegraded
    )
    $armRoot = Join-Path $phaseRoot $Name
    & $probeScript `
        -ProductRoot $ProductRoot `
        -OutputRoot $armRoot `
        -ExpectedProductSha $ProductSha `
        -CaseSet $CaseSet `
        -ContextWindowTokens $ContextWindow `
        -ExpectedInitialLoadedContextTokens $InitialContext `
        -ExpectedFinalLoadedContextTokens $FinalContext `
        -RequireModelAutoloadReady:$RequireModelAutoloadReady `
        -AllowWarmupDegraded:$AllowWarmupDegraded
    if ($LASTEXITCODE -ne 0) { throw "Probe arm '$Name' failed." }
}

$dirty = (git -C $evaluator status --porcelain | Out-String).Trim()
if (-not [string]::IsNullOrWhiteSpace($dirty)) {
    throw "Evaluator worktree is dirty:`n$dirty"
}
if (Test-Path -LiteralPath $phaseRoot) {
    $existing = @(Get-ChildItem -LiteralPath $phaseRoot -Force -ErrorAction SilentlyContinue)
    if ($existing.Count -gt 0) { throw "Phase output already exists: $phaseRoot" }
}
New-Item -ItemType Directory -Force -Path $phaseRoot | Out-Null

$originalModels = @(Get-LoadedModels)
Assert-SoleTarget $originalModels 8192 'campaign start'
$original = $originalModels[0]
$nativeOriginalInstances = @(Get-NativeLoadedConfig)
if ($nativeOriginalInstances.Count -ne 1) { throw 'Could not capture one native original instance.' }
$nativeOriginal = $nativeOriginalInstances[0]
Write-JsonFile (Join-Path $phaseRoot 'provider-original.json') ([ordered]@{
    lms = $original
    native = $nativeOriginal
})

$campaignFailure = $null
$restoreFailure = $null
$restoreMode = 'not-attempted'
try {
    switch ($Phase) {
        'development' {
            Unload-VerifiedTarget
            Invoke-ProbeArm 'baseline' $BaselineProductRoot $BaselineProductSha 'development' 16384 0 8000
            Unload-VerifiedTarget
            Invoke-ProbeArm 'candidate' $CandidateProductRoot $CandidateProductSha 'development' 16384 0 16384 `
                -RequireModelAutoloadReady
        }
        'repeat' {
            Unload-VerifiedTarget
            Invoke-ProbeArm 'candidate' $CandidateProductRoot $CandidateProductSha 'development' 16384 0 16384 `
                -RequireModelAutoloadReady
            Unload-VerifiedTarget
            Invoke-ProbeArm 'baseline' $BaselineProductRoot $BaselineProductSha 'development' 16384 0 8000
        }
        'validation' {
            Unload-VerifiedTarget
            Invoke-ProbeArm 'baseline' $BaselineProductRoot $BaselineProductSha 'validation' 12288 0 8000
            Unload-VerifiedTarget
            Invoke-ProbeArm 'candidate' $CandidateProductRoot $CandidateProductSha 'validation' 12288 0 12288 `
                -RequireModelAutoloadReady
        }
        'existing-loaded' {
            Invoke-ProbeArm 'candidate' $CandidateProductRoot $CandidateProductSha 'development' 16384 8192 8192 `
                -AllowWarmupDegraded
        }
    }
}
catch {
    $campaignFailure = $_.Exception.ToString()
}
finally {
    try {
        Restore-OriginalModel $original $nativeOriginal
    }
    catch {
        $restoreFailure = $_.Exception.ToString()
    }
    try {
        Write-JsonFile (Join-Path $phaseRoot 'provider-restored.json') ([ordered]@{
            mode = $restoreMode
            exact = $null -eq $restoreFailure
            lms = @(Get-LoadedModels)
            native = @(Get-NativeLoadedConfig)
            error = $restoreFailure
        })
    }
    catch {
        $writeFailure = $_.Exception.ToString()
        $restoreFailure = if ($null -eq $restoreFailure) {
            "Could not record restored provider state: $writeFailure"
        }
        else {
            "$restoreFailure`nCould not record restored provider state: $writeFailure"
        }
    }
}

if ($null -ne $restoreFailure) {
    throw "Provider restoration failed: $restoreFailure`nCampaign failure: $campaignFailure"
}
if ($null -ne $campaignFailure) { throw $campaignFailure }

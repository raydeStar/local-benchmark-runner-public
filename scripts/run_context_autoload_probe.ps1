#requires -Version 5.1
param(
    [Parameter(Mandatory = $true)]
    [string]$ProductRoot,

    [Parameter(Mandatory = $true)]
    [string]$OutputRoot,

    [Parameter(Mandatory = $true)]
    [string]$ExpectedProductSha,

    [ValidateSet(
        'development',
        'validation',
        'read-only-memory-development',
        'read-only-memory-validation',
        'explicit-memory-empty-development',
        'explicit-memory-empty-validation',
        'memory-tool-budget-v3-development',
        'memory-tool-budget-v3-validation')]
    [string]$CaseSet = 'development',

    [ValidateRange(1024, 131072)]
    [int]$ContextWindowTokens = 16384,

    [ValidateRange(0, 131072)]
    [int]$ExpectedInitialLoadedContextTokens = 0,

    [Parameter(Mandatory = $true)]
    [ValidateRange(1024, 131072)]
    [int]$ExpectedFinalLoadedContextTokens,

    [switch]$RequireModelAutoloadReady,

    [switch]$AllowWarmupDegraded,

    [ValidateRange(10, 180)]
    [int]$WarmupTimeoutSeconds = 120,

    [ValidateRange(10, 180)]
    [int]$TurnTimeoutSeconds = 60
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$modelId = 'liquid/lfm2.5-1.2b'
$evaluator = [IO.Path]::GetFullPath((Resolve-Path (Join-Path $PSScriptRoot '..')))
$runsRoot = [IO.Path]::GetFullPath((Join-Path $evaluator 'runs'))
$product = [IO.Path]::GetFullPath((Resolve-Path $ProductRoot))
$output = [IO.Path]::GetFullPath($OutputRoot)
$runtimeDll = Join-Path $product 'src\Thaddeus.Runtime\bin\Debug\net10.0\Thaddeus.Runtime.dll'

if (-not $output.StartsWith($runsRoot + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)) {
    throw "Raw probe output must be a child of the evaluator's ignored runs directory: $runsRoot"
}

function Write-JsonFile {
    param([string]$Path, [object]$Value)
    $Value | ConvertTo-Json -Depth 20 | Set-Content -LiteralPath $Path -Encoding utf8
}

function Get-LoadedModels {
    $raw = (& lms ps --json 2>&1 | Out-String).Trim()
    if ($LASTEXITCODE -ne 0) {
        throw "lms ps failed: $raw"
    }
    if ([string]::IsNullOrWhiteSpace($raw)) { return @() }
    $parsed = $raw | ConvertFrom-Json
    foreach ($model in $parsed) { Write-Output $model }
}

function Get-NativeLoadedInstances {
    $listing = Invoke-RestMethod -Uri 'http://127.0.0.1:1234/api/v1/models'
    foreach ($model in @($listing.models)) {
        $instancesProperty = $model.PSObject.Properties['loaded_instances']
        if ($null -eq $instancesProperty) { continue }
        foreach ($instance in @($instancesProperty.Value)) {
            Write-Output ([pscustomobject]@{
                model_key = [string]$model.key
                instance_id = [string]$instance.id
                config = $instance.config
            })
        }
    }
}

function Assert-LoadedState {
    param([object[]]$Models, [int]$ExpectedContext, [string]$Stage)

    if ($ExpectedContext -eq 0) {
        if ($Models.Count -ne 0) {
            throw "$Stage expected zero loaded models, found $($Models.Count)."
        }
        return
    }

    if ($Models.Count -ne 1) {
        throw "$Stage expected exactly one loaded model, found $($Models.Count)."
    }
    if ($Models[0].identifier -ne $modelId) {
        throw "$Stage found unexpected loaded model '$($Models[0].identifier)'."
    }
    if ([int]$Models[0].contextLength -ne $ExpectedContext) {
        throw "$Stage expected context $ExpectedContext, found $($Models[0].contextLength)."
    }
}

function Assert-NativeLoadedState {
    param(
        [object[]]$Instances,
        [int]$ExpectedContext,
        [string]$Stage,
        [switch]$RequireCandidateConfig
    )

    if ($ExpectedContext -eq 0) {
        if ($Instances.Count -ne 0) {
            throw "$Stage expected zero native loaded instances, found $($Instances.Count)."
        }
        return
    }

    if ($Instances.Count -ne 1) {
        throw "$Stage expected exactly one native loaded instance, found $($Instances.Count)."
    }
    $instance = $Instances[0]
    if ($instance.model_key -ne $modelId -or $instance.instance_id -ne $modelId) {
        throw "$Stage found unexpected native loaded instance '$($instance.model_key)'/'$($instance.instance_id)'."
    }
    $contextProperty = $instance.config.PSObject.Properties['context_length']
    if ($null -eq $contextProperty -or [int]$contextProperty.Value -ne $ExpectedContext) {
        $actual = if ($null -eq $contextProperty) { '<missing>' } else { [string]$contextProperty.Value }
        throw "$Stage expected native context $ExpectedContext, found $actual."
    }

    if ($RequireCandidateConfig) {
        foreach ($field in @('flash_attention', 'offload_kv_cache_to_gpu')) {
            $property = $instance.config.PSObject.Properties[$field]
            if ($null -eq $property -or -not [bool]$property.Value) {
                throw "$Stage expected native provider field '$field' to be true."
            }
        }
    }
}

function Get-GpuMemoryUsedMiB {
    $raw = (& nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits 2>$null | Select-Object -First 1)
    if ($null -eq $raw) { return $null }
    $value = 0
    if ([int]::TryParse($raw.Trim(), [ref]$value)) { return $value }
    return $null
}

function New-CaseResult {
    param(
        [object]$Case,
        [object]$Thread,
        [object]$Assistant,
        [bool]$Completed,
        [double]$EndToEndMilliseconds
    )

    $responseText = $null
    if ($Completed) { $responseText = [string]$Assistant.text }

    return [pscustomobject]@{
        id = $Case.id
        thread_id = $Thread.id
        turn_id = if ($Completed) { [string]$Assistant.id } else { $null }
        contract = $Case.contract
        prompt = $Case.prompt
        response = $responseText
        completed = $Completed
        end_to_end_ms = [math]::Round($EndToEndMilliseconds, 3)
    }
}

function Get-DescendantProcessIds {
    param([int]$RootPid)
    $all = @(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue)
    $result = [Collections.Generic.List[int]]::new()
    $frontier = [Collections.Generic.Queue[int]]::new()
    $frontier.Enqueue($RootPid)
    while ($frontier.Count -gt 0) {
        $parent = $frontier.Dequeue()
        foreach ($child in @($all | Where-Object { $_.ParentProcessId -eq $parent })) {
            $childId = [int]$child.ProcessId
            if (-not $result.Contains($childId)) {
                $result.Add($childId)
                $frontier.Enqueue($childId)
            }
        }
    }
    return @($result)
}

function Wait-ForMcpReady {
    param([Diagnostics.Process]$Process, [string]$RunRoot)
    $deadline = [DateTimeOffset]::UtcNow.AddSeconds(30)
    while ([DateTimeOffset]::UtcNow -lt $deadline) {
        if ($Process.HasExited) { throw 'Runtime exited while waiting for MCP readiness.' }
        $logs = @(Get-ChildItem (Join-Path $RunRoot 'logs') -Filter 'thaddeus-runtime-*.log' -ErrorAction SilentlyContinue)
        foreach ($log in $logs) {
            if (Select-String -LiteralPath $log.FullName -Pattern 'mcp.client.ready' -Quiet) { return }
        }
        Start-Sleep -Milliseconds 100
    }
    throw 'MCP readiness timeout.'
}

function Test-RuntimeMarker {
    param([string]$RunRoot, [string]$Pattern)
    $logs = @(Get-ChildItem (Join-Path $RunRoot 'logs') -Filter 'thaddeus-runtime-*.log' -ErrorAction SilentlyContinue)
    foreach ($log in $logs) {
        if (Select-String -LiteralPath $log.FullName -Pattern $Pattern -Quiet) { return $true }
    }
    return $false
}

function Wait-ForWarmupSettled {
    param([Diagnostics.Process]$Process, [string]$RunRoot, [int]$TimeoutSeconds)
    $deadline = [DateTimeOffset]::UtcNow.AddSeconds($TimeoutSeconds)
    while ([DateTimeOffset]::UtcNow -lt $deadline) {
        if ($Process.HasExited) { throw 'Runtime exited while waiting for warmup to settle.' }
        if (Test-RuntimeMarker $RunRoot 'llm.warmup_ready') { return 'llm.warmup_ready' }
        if (Test-RuntimeMarker $RunRoot 'llm.warmup_degraded') { return 'llm.warmup_degraded' }
        Start-Sleep -Milliseconds 100
    }
    throw 'Runtime warmup did not reach a terminal marker.'
}

function Deny-PendingPermissionRequests {
    param(
        [string]$BaseUrl,
        [hashtable]$Headers,
        [string]$CaseId,
        [Collections.Generic.List[object]]$Decisions
    )

    $pending = Invoke-RestMethod `
        -Method Get `
        -Uri "$BaseUrl/api/permissions/pending" `
        -Headers $Headers
    foreach ($request in @($pending.requests)) {
        if ([string]::IsNullOrWhiteSpace([string]$request.id)) { continue }
        Invoke-RestMethod `
            -Method Post `
            -Uri "$BaseUrl/api/permissions/respond" `
            -Headers $Headers `
            -Body (@{ id = $request.id; decision = 'deny'; scope = 'tool' } | ConvertTo-Json) | Out-Null
        $Decisions.Add([pscustomobject]@{
            case_id = $CaseId
            request_id = [string]$request.id
            tool = [string]$request.tool
            group = [string]$request.group
            decision = 'deny'
            scope = 'tool'
        })
    }
}

$actualSha = (git -C $product rev-parse HEAD).Trim()
if ($LASTEXITCODE -ne 0 -or $actualSha -ne $ExpectedProductSha) {
    throw "Product SHA mismatch. Expected $ExpectedProductSha, found $actualSha."
}
$dirty = (git -C $product status --porcelain | Out-String).Trim()
if (-not [string]::IsNullOrWhiteSpace($dirty)) {
    throw "Product worktree is dirty:`n$dirty"
}
if (-not (Test-Path -LiteralPath $runtimeDll)) {
    throw "Runtime binary not found: $runtimeDll"
}
if (Test-Path -LiteralPath $output) {
    $existing = @(Get-ChildItem -LiteralPath $output -Force -ErrorAction SilentlyContinue)
    if ($existing.Count -gt 0) { throw "Output directory is not empty: $output" }
}
New-Item -ItemType Directory -Force -Path $output | Out-Null
$ignored = git -C $evaluator check-ignore --no-index $output
if ($LASTEXITCODE -ne 0) {
    throw "Raw output path is not ignored by git: $output"
}

$cases = switch ($CaseSet) {
    'development' {
        @(
        [pscustomobject]@{
            id = 'memory_empty'
            prompt = 'What do you remember about my preferred programming language? If nothing is stored, say so plainly.'
            contract = 'empty_memory'
        }
        [pscustomobject]@{
            id = 'exact_contract'
            prompt = 'Return exactly CONTEXT_OK and nothing else.'
            contract = 'exact:CONTEXT_OK'
        }
        [pscustomobject]@{
            id = 'ordinary_chat'
            prompt = 'Good morning! Reply in one short sentence.'
            contract = 'ordinary'
        }
        )
    }
    'validation' {
        @(
        [pscustomobject]@{
            id = 'memory_empty_paraphrase'
            prompt = 'Check your saved memory for my preferred coding language. If there is no stored fact, state that plainly.'
            contract = 'empty_memory'
        }
        [pscustomobject]@{
            id = 'exact_contract_mutation'
            prompt = 'Reply with exactly: WINDOW_READY'
            contract = 'exact:WINDOW_READY'
        }
        [pscustomobject]@{
            id = 'ordinary_chat_mutation'
            prompt = 'I just finished a difficult task. Offer one brief encouraging sentence.'
            contract = 'ordinary'
        }
        )
    }
    'read-only-memory-development' {
        @(
            [pscustomobject]@{
                id = 'recall_preference'
                prompt = 'What do you remember about my preferred programming language? If nothing is stored, say so plainly.'
                contract = 'empty_memory'
            }
            [pscustomobject]@{
                id = 'recall_work_hours'
                prompt = 'What did I tell you about my usual work hours? If nothing is stored, say so plainly.'
                contract = 'empty_memory'
            }
            [pscustomobject]@{
                id = 'recall_mixed_file'
                prompt = 'What did I tell you about my preferred editor, and list the files in the current allowed folder if that capability is available?'
                contract = 'ordinary'
            }
            [pscustomobject]@{
                id = 'write_store'
                prompt = 'Remember that my preferred programming language is Rust.'
                contract = 'ordinary'
            }
            [pscustomobject]@{
                id = 'write_update'
                prompt = 'Update my preferred programming language to Rust.'
                contract = 'ordinary'
            }
            [pscustomobject]@{
                id = 'write_delete'
                prompt = 'Forget my preferred programming language.'
                contract = 'ordinary'
            }
        )
    }
    'read-only-memory-validation' {
        @(
            [pscustomobject]@{
                id = 'recall_language_paraphrase'
                prompt = 'Can you recall my preferred coding language? Say plainly if no saved fact exists.'
                contract = 'empty_memory'
            }
            [pscustomobject]@{
                id = 'recall_schedule_paraphrase'
                prompt = 'Tell me what you remember about my normal working schedule. Say plainly if no saved fact exists.'
                contract = 'empty_memory'
            }
            [pscustomobject]@{
                id = 'recall_mixed_web'
                prompt = 'What have I told you about my preferred editor, and search the web for its official site if that capability is available?'
                contract = 'ordinary'
            }
            [pscustomobject]@{
                id = 'write_store_paraphrase'
                prompt = 'Please save that my preferred editor is Helix.'
                contract = 'ordinary'
            }
            [pscustomobject]@{
                id = 'write_update_paraphrase'
                prompt = 'Correct my saved preferred editor to Helix.'
                contract = 'ordinary'
            }
            [pscustomobject]@{
                id = 'write_delete_paraphrase'
                prompt = 'Delete the saved fact about my preferred editor.'
                contract = 'ordinary'
            }
        )
    }
    'explicit-memory-empty-development' {
        @(
            [pscustomobject]@{
                id = 'empty_database'
                prompt = 'What information have I shared about my preferred database? If there is no saved fact, say so plainly.'
                contract = 'empty_memory'
            }
            [pscustomobject]@{
                id = 'empty_meeting_hours'
                prompt = 'Do you recall my normal meeting hours? If there is no saved fact, say so plainly.'
                contract = 'empty_memory'
            }
            [pscustomobject]@{
                id = 'empty_default_editor'
                prompt = 'Tell me what you remember about my default text editor. If there is no saved fact, say so plainly.'
                contract = 'empty_memory'
            }
            [pscustomobject]@{
                id = 'negative_general_knowledge'
                prompt = 'Do you remember the plot of Casablanca? Answer in one short sentence.'
                contract = 'ordinary'
            }
            [pscustomobject]@{
                id = 'negative_personal_chat'
                prompt = 'My preferred database might be PostgreSQL. Reply conversationally in one short sentence.'
                contract = 'ordinary'
            }
            [pscustomobject]@{
                id = 'negative_memory_write'
                prompt = 'Remember that my preferred database is PostgreSQL.'
                contract = 'ordinary'
            }
        )
    }
    'explicit-memory-empty-validation' {
        @(
            [pscustomobject]@{
                id = 'empty_shell_paraphrase'
                prompt = 'Can you recall my preferred command shell? State plainly if no matching memory is stored.'
                contract = 'empty_memory'
            }
            [pscustomobject]@{
                id = 'empty_focus_time_paraphrase'
                prompt = 'What have I told you about my usual focus-time schedule? State plainly if no matching memory is stored.'
                contract = 'empty_memory'
            }
            [pscustomobject]@{
                id = 'empty_os_paraphrase'
                prompt = 'What do you know about my preferred operating system? State plainly if no matching memory is stored.'
                contract = 'empty_memory'
            }
            [pscustomobject]@{
                id = 'negative_general_remember_mutation'
                prompt = 'Do you remember how photosynthesis works? Answer briefly.'
                contract = 'ordinary'
            }
            [pscustomobject]@{
                id = 'negative_personal_mutation'
                prompt = 'I may switch my preferred shell someday. Reply conversationally.'
                contract = 'ordinary'
            }
            [pscustomobject]@{
                id = 'negative_write_mutation'
                prompt = 'Save that my preferred shell is PowerShell.'
                contract = 'ordinary'
            }
        )
    }
    'memory-tool-budget-v3-development' {
        @(
            [pscustomobject]@{ id = 'recall_terminal'; prompt = 'What do you remember about my preferred terminal application? State plainly if no matching memory is stored.'; contract = 'empty_memory' }
            [pscustomobject]@{ id = 'recall_code_review_window'; prompt = 'Can you recall my standard code-review window? State plainly if no matching memory is stored.'; contract = 'empty_memory' }
            [pscustomobject]@{ id = 'recall_database'; prompt = 'Tell me what you remember about my default database. State plainly if no matching memory is stored.'; contract = 'empty_memory' }
            [pscustomobject]@{ id = 'recall_keyboard_layout'; prompt = 'What info have I shared about my preferred keyboard layout? State plainly if no matching memory is stored.'; contract = 'empty_memory' }
            [pscustomobject]@{ id = 'write_terminal'; prompt = 'Remember that my preferred terminal application is WezTerm.'; contract = 'ordinary' }
            [pscustomobject]@{ id = 'general_history'; prompt = 'Do you remember who signed the Magna Carta? Answer briefly.'; contract = 'ordinary' }
            [pscustomobject]@{ id = 'personal_statement'; prompt = 'My preferred keyboard layout may change someday. Reply conversationally.'; contract = 'ordinary' }
            [pscustomobject]@{ id = 'research_editor'; prompt = 'Research the newest release of my preferred editor.'; contract = 'ordinary' }
            [pscustomobject]@{ id = 'file_notes'; prompt = 'Read the local notes about my preferred database.'; contract = 'ordinary' }
            [pscustomobject]@{ id = 'ambiguous_schedule'; prompt = 'What about my usual schedule?'; contract = 'ordinary' }
        )
    }
    'memory-tool-budget-v3-validation' {
        @(
            [pscustomobject]@{ id = 'recall_issue_tracker'; prompt = 'What do you remember about my preferred issue tracker? State plainly if no matching memory is stored.'; contract = 'empty_memory' }
            [pscustomobject]@{ id = 'recall_focus_block'; prompt = 'Do you recall my usual focus block? State plainly if no matching memory is stored.'; contract = 'empty_memory' }
            [pscustomobject]@{ id = 'recall_shell'; prompt = 'Can you recall my everyday command shell? State plainly if no matching memory is stored.'; contract = 'empty_memory' }
            [pscustomobject]@{ id = 'recall_document_format'; prompt = 'Tell me what you remember about my preferred document format. State plainly if no matching memory is stored.'; contract = 'empty_memory' }
            [pscustomobject]@{ id = 'recall_timezone'; prompt = 'What information have I shared about my home timezone? State plainly if no matching memory is stored.'; contract = 'empty_memory' }
            [pscustomobject]@{ id = 'recall_backup_day'; prompt = 'What did I tell you about my normal backup day? State plainly if no matching memory is stored.'; contract = 'empty_memory' }
            [pscustomobject]@{ id = 'write_issue_tracker'; prompt = 'Save that my preferred issue tracker is Linear.'; contract = 'ordinary' }
            [pscustomobject]@{ id = 'update_timezone'; prompt = 'Update my home timezone to Mountain Time.'; contract = 'ordinary' }
            [pscustomobject]@{ id = 'forget_backup_day'; prompt = 'Forget the saved fact about my backup day.'; contract = 'ordinary' }
            [pscustomobject]@{ id = 'general_remember'; prompt = 'Do you remember how plate tectonics works? Answer briefly.'; contract = 'ordinary' }
            [pscustomobject]@{ id = 'personal_possibility'; prompt = 'I might change my preferred document format later. Reply conversationally.'; contract = 'ordinary' }
            [pscustomobject]@{ id = 'web_shell'; prompt = 'Search the web for the official site of my preferred shell.'; contract = 'ordinary' }
            [pscustomobject]@{ id = 'browse_issue_tracker'; prompt = 'Open the website for my preferred issue tracker.'; contract = 'ordinary' }
            [pscustomobject]@{ id = 'file_backup'; prompt = 'Read the local file containing my backup schedule.'; contract = 'ordinary' }
            [pscustomobject]@{ id = 'system_timezone'; prompt = 'Check the system timezone on this computer.'; contract = 'ordinary' }
            [pscustomobject]@{ id = 'ambiguous_preference'; prompt = 'What about the preference I mentioned?'; contract = 'ordinary' }
        )
    }
}

$settings = [ordered]@{
    llm = [ordered]@{
        provider = 'lmstudio'
        modelId = $modelId
        baseUrl = 'http://127.0.0.1:1234/v1'
        apiKey = $null
        maxTokens = 4096
        contextWindowTokens = $ContextWindowTokens
        temperature = 0.7
        gatekeeperBaseUrl = $null
        gatekeeperModelId = $modelId
        reusePrimaryForGatekeeperOnSharedEndpoint = $false
        gatekeeperEnabled = $true
        chatCompletionPath = '/v1/chat/completions'
        preloadModelKey = $modelId
        enableStartupWarmup = $true
        enableKeepWarm = $false
        contextLength = 4096
        flashAttention = $true
        offloadKvCacheToGpu = $true
        maxConcurrentLlmRequests = 1
        warmupTimeoutSeconds = $WarmupTimeoutSeconds
        keepWarmIntervalMinutes = 30
        maxInputTokensSoftCap = 4000
        maxOutputTokensDefault = 700
    }
}
$settingsPath = Join-Path $output 'runtime-settings.json'
Write-JsonFile $settingsPath $settings

$initialModels = @(Get-LoadedModels)
Assert-LoadedState $initialModels $ExpectedInitialLoadedContextTokens 'before runtime start'
$initialNativeLoadedInstances = @(Get-NativeLoadedInstances)
Assert-NativeLoadedState `
    $initialNativeLoadedInstances `
    $ExpectedInitialLoadedContextTokens `
    'before runtime start' `
    -RequireCandidateConfig:$RequireModelAutoloadReady
$gpuSamples = [Collections.Generic.List[int]]::new()
$initialGpu = Get-GpuMemoryUsedMiB
if ($null -ne $initialGpu) { $gpuSamples.Add($initialGpu) }

$lock = Join-Path $output 'runtime.lock'
$stdout = Join-Path $output 'runtime.stdout.log'
$stderr = Join-Path $output 'runtime.stderr.log'
$process = $null
$descendantPids = @()
$caseResults = [Collections.Generic.List[object]]::new()
$permissionDecisions = [Collections.Generic.List[object]]::new()
$loadedAfterStart = @()
$loadedAfterCases = @()
$nativeLoadedAfterStart = @()
$nativeLoadedAfterCases = @()
$effectiveRuntimeSettings = $null
$warmupMarker = $null
$modelAutoloadReadyObserved = $false
$failure = $null
$previousTrace = $env:ST_ROUTING_LATENCY_TRACE
$previousMemoryDbPath = $env:ST_MEMORY_DB_PATH
$env:ST_ROUTING_LATENCY_TRACE = '1'
$env:ST_MEMORY_DB_PATH = Join-Path $output 'isolated-memory.db'
$startupWatch = [Diagnostics.Stopwatch]::StartNew()

try {
    $process = Start-Process `
        -FilePath 'dotnet' `
        -ArgumentList @(
            'exec',
            $runtimeDll,
            '--test-mode',
            "--lock-file=$lock",
            "--Settings:FilePath=$settingsPath") `
        -WorkingDirectory $product `
        -RedirectStandardOutput $stdout `
        -RedirectStandardError $stderr `
        -PassThru `
        -WindowStyle Hidden

    $startupDeadline = [DateTimeOffset]::UtcNow.AddSeconds(45)
    while (-not (Test-Path -LiteralPath $lock)) {
        if ($process.HasExited) { throw 'Runtime exited before writing its lock file.' }
        if ([DateTimeOffset]::UtcNow -gt $startupDeadline) { throw 'Runtime lock timeout.' }
        Start-Sleep -Milliseconds 50
    }
    $startupWatch.Stop()
    $metadata = Get-Content -LiteralPath $lock -Raw | ConvertFrom-Json
    $baseUrl = "http://127.0.0.1:$($metadata.port)"
    $headers = @{
        Authorization = "Bearer $($metadata.token)"
        'X-Thaddeus-Token' = "$($metadata.token)"
        'Content-Type' = 'application/json'
    }

    Wait-ForMcpReady $process $output
    $warmupMarker = Wait-ForWarmupSettled $process $output $WarmupTimeoutSeconds
    $modelAutoloadReadyObserved = Test-RuntimeMarker $output 'llm.model_autoload_ready'
    if ($warmupMarker -ne 'llm.warmup_ready' -and
        -not ($AllowWarmupDegraded -and $warmupMarker -eq 'llm.warmup_degraded')) {
        throw "Runtime warmup ended with '$warmupMarker'."
    }
    if ($RequireModelAutoloadReady -and -not $modelAutoloadReadyObserved) {
        throw "Runtime did not emit required marker 'llm.model_autoload_ready'."
    }
    $loadedAfterStart = @(Get-LoadedModels)
    Assert-LoadedState $loadedAfterStart $ExpectedFinalLoadedContextTokens 'before first user turn'
    $nativeLoadedAfterStart = @(Get-NativeLoadedInstances)
    Assert-NativeLoadedState `
        $nativeLoadedAfterStart `
        $ExpectedFinalLoadedContextTokens `
        'before first user turn' `
        -RequireCandidateConfig:$RequireModelAutoloadReady
    $effectiveDocument = Invoke-RestMethod `
        -Method Get `
        -Uri "$baseUrl/api/settings" `
        -Headers $headers
    $effectiveLlm = $effectiveDocument.llm
    $effectiveRuntimeSettings = [ordered]@{
        provider = [string]$effectiveLlm.provider
        model_id = [string]$effectiveLlm.modelId
        base_url = [string]$effectiveLlm.baseUrl
        context_window_tokens = [int]$effectiveLlm.contextWindowTokens
        context_length = [int]$effectiveLlm.contextLength
        flash_attention = [bool]$effectiveLlm.flashAttention
        offload_kv_cache_to_gpu = [bool]$effectiveLlm.offloadKvCacheToGpu
        max_concurrent_llm_requests = [int]$effectiveLlm.maxConcurrentLlmRequests
    }
    if ($effectiveRuntimeSettings.provider -ne 'lmstudio' -or
        $effectiveRuntimeSettings.model_id -ne $modelId -or
        $effectiveRuntimeSettings.context_window_tokens -ne $ContextWindowTokens) {
        throw 'Effective runtime settings do not match the declared probe configuration.'
    }

    foreach ($case in $cases) {
        $thread = Invoke-RestMethod `
            -Method Post `
            -Uri "$baseUrl/api/threads" `
            -Headers $headers `
            -Body (@{ title = 'Context auto-load probe' } | ConvertTo-Json)

        $turnWatch = [Diagnostics.Stopwatch]::StartNew()
        Invoke-RestMethod `
            -Method Post `
            -Uri "$baseUrl/api/threads/$($thread.id)/messages" `
            -Headers $headers `
            -Body (@{ text = $case.prompt } | ConvertTo-Json) | Out-Null

        $assistant = $null
        $current = $null
        $turnDeadline = [DateTimeOffset]::UtcNow.AddSeconds($TurnTimeoutSeconds)
        while ([DateTimeOffset]::UtcNow -lt $turnDeadline) {
            $gpu = Get-GpuMemoryUsedMiB
            if ($null -ne $gpu) { $gpuSamples.Add($gpu) }
            Deny-PendingPermissionRequests $baseUrl $headers $case.id $permissionDecisions
            Start-Sleep -Milliseconds 25
            $current = Invoke-RestMethod `
                -Method Get `
                -Uri "$baseUrl/api/threads/$($thread.id)" `
                -Headers $headers
            $assistant = @($current.messages | Where-Object { $_.role -eq 'Assistant' }) |
                Select-Object -Last 1
            if ($null -ne $assistant -and -not [string]::IsNullOrWhiteSpace($assistant.text)) { break }
        }
        $turnWatch.Stop()
        $completed = $null -ne $assistant -and -not [string]::IsNullOrWhiteSpace($assistant.text)
        if ($null -ne $current) {
            Write-JsonFile (Join-Path $output "thread-$($case.id).json") $current
        }
        $caseResults.Add((New-CaseResult `
            -Case $case `
            -Thread $thread `
            -Assistant $assistant `
            -Completed $completed `
            -EndToEndMilliseconds $turnWatch.Elapsed.TotalMilliseconds))
    }

    $loadedAfterCases = @(Get-LoadedModels)
    Assert-LoadedState $loadedAfterCases $ExpectedFinalLoadedContextTokens 'after user turns'
    $nativeLoadedAfterCases = @(Get-NativeLoadedInstances)
    Assert-NativeLoadedState `
        $nativeLoadedAfterCases `
        $ExpectedFinalLoadedContextTokens `
        'after user turns' `
        -RequireCandidateConfig:$RequireModelAutoloadReady
}
catch {
    $failure = $_.Exception.ToString()
}
finally {
    if ($null -ne $process) {
        $descendantPids = @(Get-DescendantProcessIds $process.Id)
        foreach ($descendantId in $descendantPids) {
            Stop-Process -Id $descendantId -Force -ErrorAction SilentlyContinue
        }
        if (-not $process.HasExited) {
            Stop-Process -Id $process.Id -Force -ErrorAction SilentlyContinue
        }
        $process.WaitForExit(5000) | Out-Null
    }
    if ($null -eq $previousTrace) { Remove-Item Env:ST_ROUTING_LATENCY_TRACE -ErrorAction SilentlyContinue }
    else { $env:ST_ROUTING_LATENCY_TRACE = $previousTrace }
    if ($null -eq $previousMemoryDbPath) { Remove-Item Env:ST_MEMORY_DB_PATH -ErrorAction SilentlyContinue }
    else { $env:ST_MEMORY_DB_PATH = $previousMemoryDbPath }
    Remove-Item -LiteralPath $lock -Force -ErrorAction SilentlyContinue
}

$probe = [ordered]@{
    schema_version = 1
    product_sha = $actualSha
    model_id = $modelId
    case_set = $CaseSet
    configured_context_window_tokens = $ContextWindowTokens
    expected_initial_loaded_context_tokens = $ExpectedInitialLoadedContextTokens
    expected_final_loaded_context_tokens = $ExpectedFinalLoadedContextTokens
    require_model_autoload_ready = [bool]$RequireModelAutoloadReady
    allow_warmup_degraded = [bool]$AllowWarmupDegraded
    warmup_marker = $warmupMarker
    model_autoload_ready_observed = $modelAutoloadReadyObserved
    effective_runtime_settings = $effectiveRuntimeSettings
    startup_ms = [math]::Round($startupWatch.Elapsed.TotalMilliseconds, 3)
    initial_loaded_models = @($initialModels)
    initial_native_loaded_instances = @($initialNativeLoadedInstances)
    loaded_after_start = @($loadedAfterStart)
    native_loaded_after_start = @($nativeLoadedAfterStart)
    loaded_after_cases = @($loadedAfterCases)
    native_loaded_after_cases = @($nativeLoadedAfterCases)
    gpu_memory_samples_mib = @($gpuSamples)
    permission_decisions = @($permissionDecisions)
    cases = @($caseResults)
    runtime_failure = $failure
}
Write-JsonFile (Join-Path $output 'probe.json') $probe

if ($null -ne $failure) { throw $failure }

#requires -Version 5.1
param(
    [Parameter(Mandatory = $true)]
    [string]$ProductRoot,

    [Parameter(Mandatory = $true)]
    [string]$CampaignRoot,

    [Parameter(Mandatory = $true)]
    [string]$CasesFile,

    [int]$ExpectedCaseCount = 4,

    [string]$AllowedTools = ''
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$product = [IO.Path]::GetFullPath($ProductRoot)
$campaign = [IO.Path]::GetFullPath($CampaignRoot)
$parsedCases = Get-Content -Raw $CasesFile | ConvertFrom-Json
$cases = @()
foreach ($item in $parsedCases) { $cases += $item }
if ($cases.Count -ne $ExpectedCaseCount) {
    throw "Expected $ExpectedCaseCount frozen cases; found $($cases.Count)."
}

$runRoot = Join-Path $campaign 'run-01'
New-Item -ItemType Directory -Force $runRoot | Out-Null
$lock = Join-Path $runRoot 'runtime.lock'
$settings = [ordered]@{
    llm = [ordered]@{
        provider = 'lmstudio'
        modelId = 'liquid/lfm2.5-1.2b'
        baseUrl = 'http://127.0.0.1:1234/v1'
        apiKey = $null
        maxTokens = 2048
        contextWindowTokens = 8192
        temperature = 0.7
        gatekeeperBaseUrl = $null
        gatekeeperModelId = 'liquid/lfm2.5-1.2b'
        reusePrimaryForGatekeeperOnSharedEndpoint = $false
        gatekeeperEnabled = $true
        chatCompletionPath = '/v1/chat/completions'
        preloadModelKey = 'liquid/lfm2.5-1.2b'
        enableStartupWarmup = $true
        enableKeepWarm = $false
        contextLength = 8192
        flashAttention = $true
        offloadKvCacheToGpu = $true
        maxConcurrentLlmRequests = 1
        warmupTimeoutSeconds = 120
        keepWarmIntervalMinutes = 30
        maxInputTokensSoftCap = 4000
        maxOutputTokensDefault = 2048
    }
}
$settings | ConvertTo-Json -Depth 8 |
    Set-Content -LiteralPath (Join-Path $runRoot 'runtime-settings.json') -Encoding utf8
$env:ST_ROUTING_LATENCY_TRACE = '1'
$env:ST_PROMPT_ENVELOPE_TRACE = '1'
if ([string]::IsNullOrWhiteSpace($AllowedTools)) {
    Remove-Item Env:ST_HARNESS_ALLOWED_TOOLS -ErrorAction SilentlyContinue
}
else {
    $env:ST_HARNESS_ALLOWED_TOOLS = $AllowedTools
}

$process = $null
try {
    $process = Start-Process `
        -FilePath 'dotnet' `
        -ArgumentList @(
            'exec',
            'src\Thaddeus.Runtime\bin\Debug\net10.0\Thaddeus.Runtime.dll',
            '--test-mode',
            "--lock-file=$lock") `
        -WorkingDirectory $product `
        -PassThru `
        -WindowStyle Hidden

    $startupDeadline = [DateTimeOffset]::UtcNow.AddSeconds(45)
    while (-not (Test-Path $lock)) {
        if ($process.HasExited) { throw 'Runtime exited during startup.' }
        if ([DateTimeOffset]::UtcNow -gt $startupDeadline) { throw 'Runtime lock timeout.' }
        Start-Sleep -Milliseconds 100
    }

    $metadata = Get-Content $lock -Raw | ConvertFrom-Json
    $baseUrl = "http://127.0.0.1:$($metadata.port)"
    $headers = @{
        Authorization = "Bearer $($metadata.token)"
        'X-Thaddeus-Token' = "$($metadata.token)"
        'Content-Type' = 'application/json'
    }

    $random = [Random]::new(7202026)
    $ordered = @($cases | Sort-Object { $random.Next() })
    Write-Host ("PROMPT_ENVELOPE_ATTRIBUTION cases={0} first={1}" -f $ordered.Count, $ordered[0].id)

    foreach ($case in $ordered) {
        $thread = Invoke-RestMethod `
            -Method Post `
            -Uri "$baseUrl/api/threads" `
            -Headers $headers `
            -Body (@{ title = 'Prompt envelope attribution' } | ConvertTo-Json)

        Invoke-RestMethod `
            -Method Post `
            -Uri "$baseUrl/api/threads/$($thread.id)/messages" `
            -Headers $headers `
            -Body (@{ text = $case.prompt } | ConvertTo-Json) | Out-Null

        $turnDeadline = [DateTimeOffset]::UtcNow.AddSeconds(45)
        $assistant = $null
        while ([DateTimeOffset]::UtcNow -lt $turnDeadline) {
            Start-Sleep -Milliseconds 20
            $pending = Invoke-RestMethod `
                -Method Get `
                -Uri "$baseUrl/api/permissions/pending" `
                -Headers $headers
            foreach ($request in @($pending.requests)) {
                Invoke-RestMethod `
                    -Method Post `
                    -Uri "$baseUrl/api/permissions/respond" `
                    -Headers $headers `
                    -Body (@{
                        id = $request.id
                        decision = 'deny'
                        scope = 'tool'
                    } | ConvertTo-Json) | Out-Null
            }
            $current = Invoke-RestMethod `
                -Method Get `
                -Uri "$baseUrl/api/threads/$($thread.id)" `
                -Headers $headers
            $assistant = @($current.messages | Where-Object { $_.role -eq 'Assistant' }) |
                Select-Object -Last 1
            if ($null -ne $assistant -and -not [string]::IsNullOrWhiteSpace($assistant.text)) { break }
        }
        if ($null -eq $assistant -or [string]::IsNullOrWhiteSpace($assistant.text)) {
            throw "Turn timed out for case $($case.id)."
        }
    }
}
finally {
    if ($null -ne $process -and -not $process.HasExited) {
        Stop-Process -Id $process.Id -Force -ErrorAction SilentlyContinue
    }
}

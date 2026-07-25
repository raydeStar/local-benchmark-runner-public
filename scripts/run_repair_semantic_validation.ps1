#requires -Version 5.1
param(
    [Parameter(Mandatory = $true)]
    [string]$ProductRoot,

    [Parameter(Mandatory = $true)]
    [string]$CampaignRoot,

    [Parameter(Mandatory = $true)]
    [string]$CasesFile
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$product = [IO.Path]::GetFullPath($ProductRoot)
$campaign = [IO.Path]::GetFullPath($CampaignRoot)
$parsedCases = Get-Content -Raw $CasesFile | ConvertFrom-Json
$cases = @()
foreach ($item in $parsedCases) { $cases += $item }
if ($cases.Count -ne 12) { throw "Expected 12 frozen cases; found $($cases.Count)." }

$runRoot = Join-Path $campaign 'run-01'
New-Item -ItemType Directory -Force $runRoot | Out-Null
$lock = Join-Path $runRoot 'runtime.lock'
$env:ST_ROUTING_LATENCY_TRACE = '1'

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
    Write-Host ("REPAIR_VALIDATION cases={0} first={1}" -f $ordered.Count, $ordered[0].id)

    foreach ($case in $ordered) {
        $thread = Invoke-RestMethod `
            -Method Post `
            -Uri "$baseUrl/api/threads" `
            -Headers $headers `
            -Body (@{ title = 'Repair semantic validation' } | ConvertTo-Json)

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
                Write-Host ("REPAIR_VALIDATION denied_permission case={0} tool={1}" -f
                    $case.id, $request.tool)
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

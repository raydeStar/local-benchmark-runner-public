param(
    [string]$Reviewer = "Ayric",
    [int]$Port = 8765
)

$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
$parentRoot = Split-Path -Parent $repoRoot
$pythonCandidates = @(
    (Join-Path $repoRoot ".venv\Scripts\python.exe"),
    (Join-Path $parentRoot "local-benchmark-runner\.venv\Scripts\python.exe")
)
$pythonPath = $pythonCandidates | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
if (-not $pythonPath) {
    throw "No benchmark-runner virtual environment found. Create .venv and install the project first."
}

$previousPythonPath = $env:PYTHONPATH
$env:PYTHONPATH = Join-Path $repoRoot "src"
try {
    Push-Location $repoRoot
    try {
        & $pythonPath -c "from benchrun.cli import app; app()" bank review-ui `
            eval/banks/sealed-2026s3 `
            --reviewer $Reviewer `
            --port $Port
        exit $LASTEXITCODE
    }
    finally {
        Pop-Location
    }
}
finally {
    $env:PYTHONPATH = $previousPythonPath
}

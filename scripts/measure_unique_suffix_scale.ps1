param(
    [Parameter(Mandatory = $true)]
    [string]$ProductRepo,

    [string]$OutputPath = "runs/unique-file-suffix-qualified-validation-v3/scale-10000.json"
)

$ErrorActionPreference = "Stop"
$productRoot = [IO.Path]::GetFullPath($ProductRepo)
$project = Join-Path $productRoot "packages/mcp-tools-core/SirThaddeus.McpTools.Core/SirThaddeus.McpTools.Core.csproj"

& dotnet build $project --no-restore --verbosity quiet
if ($LASTEXITCODE -ne 0) { throw "MCP tools build failed." }

$tempBase = [IO.Path]::GetFullPath([IO.Path]::GetTempPath())
$root = [IO.Path]::GetFullPath(
    (Join-Path $tempBase ("sir-thaddeus-scale-" + [Guid]::NewGuid().ToString("N"))))
$leaf = [IO.Path]::GetFileName($root)
if (-not $root.StartsWith($tempBase, [StringComparison]::OrdinalIgnoreCase) -or
    -not $leaf.StartsWith("sir-thaddeus-scale-", [StringComparison]::Ordinal)) {
    throw "Refusing unsafe scale root: $root"
}
$probeRoot = [IO.Path]::GetFullPath(
    (Join-Path $tempBase ("sir-thaddeus-scale-probe-" + [Guid]::NewGuid().ToString("N"))))

try {
    [IO.Directory]::CreateDirectory($root) | Out-Null
    for ($directoryIndex = 0; $directoryIndex -lt 100; $directoryIndex++) {
        [IO.Directory]::CreateDirectory(
            (Join-Path $root ("bucket-" + $directoryIndex.ToString("D3")))) | Out-Null
    }
    for ($index = 0; $index -lt 9997; $index++) {
        $directory = Join-Path $root ("bucket-" + ($index % 100).ToString("D3"))
        [IO.File]::WriteAllText(
            (Join-Path $directory ("filler-" + $index.ToString("D5") + ".txt")),
            "x")
    }
    [IO.File]::WriteAllText((Join-Path $root "bucket-010/unique-target.txt"), "unique")
    [IO.File]::WriteAllText((Join-Path $root "bucket-020/duplicate-target.txt"), "a")
    [IO.File]::WriteAllText((Join-Path $root "bucket-080/duplicate-target.txt"), "b")

    $fileCount = @([IO.Directory]::EnumerateFiles(
        $root, "*", [IO.SearchOption]::AllDirectories)).Count
    if ($fileCount -ne 10000) { throw "Expected 10000 files, found $fileCount." }

    [IO.Directory]::CreateDirectory($probeRoot) | Out-Null
    $escapedProject = [Security.SecurityElement]::Escape($project)
    $probeProject = Join-Path $probeRoot "ScaleProbe.csproj"
    $probeProgram = Join-Path $probeRoot "Program.cs"
    @"
<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup>
    <OutputType>Exe</OutputType>
    <TargetFramework>net10.0</TargetFramework>
    <ImplicitUsings>enable</ImplicitUsings>
    <Nullable>enable</Nullable>
  </PropertyGroup>
  <ItemGroup>
    <ProjectReference Include="$escapedProject" />
  </ItemGroup>
</Project>
"@ | Set-Content -LiteralPath $probeProject -Encoding utf8
    @'
using System.Diagnostics;
using System.Reflection;
using System.Text.Json;
using SirThaddeus.McpServer.Tools;

var root = args.Single();
var resolver = typeof(FileTools).Assembly.GetType(
    "SirThaddeus.McpServer.Tools.AllowedRootFileResolver", throwOnError: true)!;
var method = resolver.GetMethod(
    "TryResolveUniqueSuffix",
    BindingFlags.Static | BindingFlags.Public | BindingFlags.NonPublic)!;
var roots = new[] { root };
var rows = new List<object>();
foreach (var request in new[]
{
    "unique-target.txt", "missing-target.txt", "duplicate-target.txt"
})
{
    var times = new List<double>();
    var result = false;
    string? resolved = null;
    for (var iteration = 0; iteration < 5; iteration++)
    {
        object?[] invokeArguments = [request, roots, null];
        var timer = Stopwatch.StartNew();
        result = (bool)method.Invoke(null, invokeArguments)!;
        timer.Stop();
        resolved = invokeArguments[2] as string;
        times.Add(timer.Elapsed.TotalMilliseconds);
    }
    times.Sort();
    rows.Add(new
    {
        request,
        result,
        resolved,
        min_ms = times[0],
        median_ms = times[2],
        max_ms = times[^1]
    });
}
Console.WriteLine(JsonSerializer.Serialize(rows));
'@ | Set-Content -LiteralPath $probeProgram -Encoding utf8

    & dotnet build $probeProject --configuration Release --verbosity quiet
    if ($LASTEXITCODE -ne 0) { throw "Scale probe build failed." }
    $probeJson = (& dotnet run --no-build --project $probeProject --configuration Release -- $root | Out-String).Trim()
    if ($LASTEXITCODE -ne 0) { throw "Scale probe execution failed." }
    $parsedRows = $probeJson | ConvertFrom-Json
    $rows = @()
    foreach ($row in $parsedRows) {
        $rows += $row
    }

    if (-not $rows[0].result -or $rows[1].result -or $rows[2].result) {
        throw "Unique, missing, or ambiguous fail-closed contract failed."
    }
    if (@($rows | Where-Object { $_.max_ms -ge 1000 }).Count -ne 0) {
        throw "A scale operation exceeded the one-second bound."
    }

    $report = [ordered]@{
        schema_version = 1
        product_sha = (& git -C $productRoot rev-parse HEAD).Trim()
        file_count = $fileCount
        repetitions = 5
        one_second_bound_passed = $true
        fail_closed_contract_passed = $true
        operations = $rows
    }
    $output = [IO.Path]::GetFullPath($OutputPath)
    [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($output)) | Out-Null
    $report | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $output -Encoding utf8
    $report | ConvertTo-Json -Depth 5
}
finally {
    foreach ($candidate in @($root, $probeRoot)) {
        $cleanup = [IO.Path]::GetFullPath($candidate)
        $cleanupLeaf = [IO.Path]::GetFileName($cleanup)
        if ($cleanup.StartsWith($tempBase, [StringComparison]::OrdinalIgnoreCase) -and
            $cleanupLeaf.StartsWith("sir-thaddeus-scale-", [StringComparison]::Ordinal)) {
            if (Test-Path -LiteralPath $cleanup) {
                Remove-Item -LiteralPath $cleanup -Recurse -Force
            }
        }
        else {
            throw "Refusing unsafe scale cleanup: $cleanup"
        }
    }
}

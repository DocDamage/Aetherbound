param(
    [string] $Package = 'Artifacts/Elderboom-Development/Windows',
    [string] $Output
)
$ErrorActionPreference = 'Stop'
$project = Split-Path $PSScriptRoot
if (![IO.Path]::IsPathRooted($Package)) { $Package = Join-Path $project $Package }
if (!$Output) {
    $Output = Join-Path $project ("Saved/Benchmarks/ElderboomWeather-" + (Get-Date -Format "yyyyMMdd-HHmmss"))
}
$Output = [IO.Path]::GetFullPath($Output)
$gameExe = Join-Path $Package 'Aetherbound/Binaries/Win64/Aetherbound.exe'
if (!(Test-Path -LiteralPath $gameExe)) { throw 'Build the Win64 Development package before running the benchmark.' }
[IO.Directory]::CreateDirectory($Output) | Out-Null
$desktopGpu = & nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv,noheader
if ($LASTEXITCODE -ne 0) { throw 'Could not record the NVIDIA desktop hardware.' }
$desktopGpu | Set-Content -LiteralPath (Join-Path $Output 'gpu.txt')

$course = '/Game/Aetherbound/World/Eldervale/Elderboom/L_Elderboom'
$caseOrder = 'clear', 'rain', 'rain', 'clear'
for ($index = 0; $index -lt $caseOrder.Length; ++$index) {
    $weather = $caseOrder[$index]
    $runDir = Join-Path $Output ('{0}-{1}' -f ($index + 1), $weather)
    [IO.Directory]::CreateDirectory($runDir) | Out-Null
    $runLog = Join-Path $runDir 'run.log'
    $arguments = @(
        $course, '-d3d12', '-Windowed', '-ForceRes', '-ResX=1920', '-ResY=1080',
        '-unattended', '-NoSplash', '-NoSound', "-ABWeatherBenchmark=$weather",
        ('-ABBenchmarkOutput="{0}"' -f $runDir), ('-abslog="{0}"' -f $runLog),
        '-ExecCmds="t.MaxFPS 0,r.VSync 0,r.DynamicRes.OperationMode 0,t.IdleWhenNotForeground 0"'
    )
    Write-Output "Measuring $weather in $runDir"
    $game = Start-Process -FilePath $gameExe -ArgumentList $arguments -WorkingDirectory $Package -PassThru -WindowStyle Hidden
    if (!$game.WaitForExit(210000)) {
        Stop-Process -Id $game.Id -ErrorAction SilentlyContinue
        throw "The benchmark timed out. See $runLog"
    }
    if ($game.ExitCode -ne 0 -or !(Select-String -Quiet -LiteralPath $runLog -Pattern 'AB_WEATHER_BENCHMARK_OK')) {
        throw "The benchmark failed. See $runLog"
    }
    (Select-String -LiteralPath $runLog -Pattern 'AB_WEATHER_BENCHMARK_(COURSE|CAPTURE|OK)').Line
}
python (Join-Path $PSScriptRoot 'summarize_weather_benchmark.py') $Output
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

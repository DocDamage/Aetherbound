param(
    [Parameter(Mandatory)] [string] $Script,
    [string] $LogName = 'EditorAutomation',
    [switch] $Render,
    [string] $EngineRoot
)
$ErrorActionPreference = 'Stop'
$project = Split-Path $PSScriptRoot
if (!$EngineRoot) {
    $manifest = Join-Path $env:ProgramData 'Epic/UnrealEngineLauncher/LauncherInstalled.dat'
    $installation = (Get-Content -Raw -LiteralPath $manifest | ConvertFrom-Json).InstallationList |
        Where-Object AppName -eq 'UE_5.8' | Select-Object -First 1
    $EngineRoot = $installation.InstallLocation
}
if (!$EngineRoot) { throw 'Supply the Unreal Engine 5.8.4 installation path with -EngineRoot.' }
$version = Get-Content -Raw -LiteralPath (Join-Path $EngineRoot 'Engine/Build/Build.version') | ConvertFrom-Json
if ("$($version.MajorVersion).$($version.MinorVersion).$($version.PatchVersion)" -ne '5.8.4') {
    throw "Expected Unreal Engine 5.8.4 at $EngineRoot"
}
$scriptPath = (Resolve-Path -LiteralPath $Script).Path
$logDir = Join-Path $project 'Saved/Logs'
[IO.Directory]::CreateDirectory($logDir) | Out-Null
$log = Join-Path $logDir "$LogName.log"
$editor = Join-Path $EngineRoot 'Engine/Binaries/Win64/UnrealEditor.exe'
$ddc = Join-Path $project 'DerivedDataCache'
$uproject = Join-Path $project 'Aetherbound.uproject'
$arguments = @(
    ('"{0}"' -f $uproject), '-unattended', '-nosplash', '-NoSound', '-NoLiveCoding',
    '-ddc=InstalledNoZenLocalFallback', ('-LocalDataCachePath="{0}"' -f $ddc),
    '-DisablePlugins=FabLauncher', '-EnablePlugins=PythonScriptPlugin',
    ('-abslog="{0}"' -f $log), ('-ExecutePythonScript="{0}"' -f $scriptPath)
)
if (!$Render) { $arguments += '-NullRHI' }
$process = Start-Process -FilePath $editor -ArgumentList $arguments -PassThru -WindowStyle Hidden
Write-Output "Editor PID $($process.Id), log $log"
$process.WaitForExit()
if ($process.ExitCode) { exit $process.ExitCode }
if (Select-String -Quiet -LiteralPath $log -Pattern 'LogPython: Error:') {
    Get-Content -LiteralPath $log | Select-String -Pattern 'LogPython: Error:' -Context 0,16
    exit 1
}
exit 0

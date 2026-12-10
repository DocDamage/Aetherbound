param([string]$EngineRoot)
$ErrorActionPreference = 'Stop'
$project = Split-Path $PSScriptRoot
if (!$EngineRoot) {
    $manifest = Join-Path $env:ProgramData 'Epic/UnrealEngineLauncher/LauncherInstalled.dat'
    $EngineRoot = ((Get-Content -Raw -LiteralPath $manifest | ConvertFrom-Json).InstallationList |
        Where-Object AppName -eq 'UE_5.8' | Select-Object -First 1).InstallLocation
}
if (!$EngineRoot) { throw 'Supply the Unreal Engine 5.8.4 installation path with -EngineRoot.' }
$version = Get-Content -Raw -LiteralPath (Join-Path $EngineRoot 'Engine/Build/Build.version') | ConvertFrom-Json
if ("$($version.MajorVersion).$($version.MinorVersion).$($version.PatchVersion)" -ne '5.8.4') {
    throw "Expected Unreal Engine 5.8.4 at $EngineRoot"
}
$map = '/Game/Aetherbound/World/Eldervale/Elderboom/L_Elderboom'
if (!(Test-Path -LiteralPath "$project/Content/Aetherbound/World/Eldervale/Elderboom/L_Elderboom.umap")) {
    throw 'Import and commission the licensed local Elderboom map before packaging.'
}
$maps = @($map)
$regionalMaps = 'Eldervale/Whisperwood/L_Whisperwood', 'Eldervale/Faymere/L_Faymere',
    'Eldervale/Crownfall/L_Crownfall', 'Eldervale/Crownfall/ForgottenCatacombs/L_ForgottenCatacombs',
    'Eldervale/Highcrest/L_Highcrest', 'Eldervale/HighcrestCastle/L_HighcrestCastle',
    'Eldervale/HighcrestCastle/Keep/L_HighcrestKeep', 'Eldervale/ZeppelinStation/L_ZeppelinStation',
    'Eldervale/ZeppelinStation/Cabin/L_ZeppelinCabin',
    'Overworld/L_EldervaleOverworld'
foreach ($region in $regionalMaps) {
    $localMap = "Aetherbound/World/$region"
    if (Test-Path -LiteralPath "$project/Content/$localMap.umap") {
        $maps += "/Game/$localMap"
    }
}
$uat = Join-Path $EngineRoot 'Engine/Build/BatchFiles/RunUAT.bat'
$ddc = Join-Path $project 'DerivedDataCache'
& $uat BuildCookRun "-project=$project/Aetherbound.uproject" -noP4 -unattended -platform=Win64 `
    -clientconfig=Development -build -cook -stage -pak -iostore -package -archive `
    "-map=$($maps -join '+')" "-archivedirectory=$project/Artifacts/Elderboom-Development" -ddc=InstalledNoZenLocalFallback `
    "-additionalcookeroptions=-DisablePlugins=FabLauncher -LocalDataCachePath=`"$ddc`""
if ($LASTEXITCODE) { exit $LASTEXITCODE }

param([string]$EngineRoot, [string]$ArchiveDirectory)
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
$regionalMaps = 'Eldervale/CoastalHometown/L_CoastalHometown',
    'Eldervale/Whisperwood/L_Whisperwood', 'Eldervale/Faymere/L_Faymere',
    'Eldervale/Whisperwood/Hamlet/L_WhisperwoodHamlet', 'Eldervale/Faymere/Docks/L_FaymereDocks',
    'Eldervale/FaymereNetLoft/L_FaymereNetLoft',
    'Eldervale/Crownfall/L_Crownfall', 'Eldervale/Crownfall/ForgottenCatacombs/L_ForgottenCatacombs',
    'Eldervale/Crownfall/Ruins/L_CrownfallRuins', 'Eldervale/BellkeepersUndercroft/L_BellkeepersUndercroft',
    'Eldervale/Highcrest/L_Highcrest', 'Eldervale/HighcrestCastle/L_HighcrestCastle',
    'Eldervale/Highcrest/ServiceTunnels/L_HighcrestServiceTunnels',
    'Eldervale/HighcrestCastle/Keep/L_HighcrestKeep',
    'Eldervale/HighcrestCastle/ServiceWing/L_HighcrestServiceWing', 'Eldervale/ZeppelinStation/L_ZeppelinStation',
    'Eldervale/ZeppelinStation/Cabin/L_ZeppelinCabin',
    'Ironreach/Brassport/L_BrassportLanding', 'Ironreach/FreightOffice/L_BrassportFreightOffice',
    'Ironreach/RivetMarket/L_RivetMarket', 'Ironreach/Foundry/L_IronreachFoundry',
    'Ironreach/BoilerTunnels/L_BoilerTunnels', 'Ironreach/Stormrail/L_StormrailStation',
    'Ironreach/Meridian/L_MeridianObservatory',
    'Ironreach/FarSideRoute/L_FarSideRoute', 'Ironreach/FarSideOutpost/L_FarSideOutpost',
    'Ironreach/FarSideObservatory/L_FarSideObservatory',
    'Underdeep/RelayDescent/L_RelayDescent', 'Underdeep/LanternCamp/L_LanternCamp',
    'Underdeep/LanternDryRoom/L_LanternDryRoom',
    'Underdeep/CrystalAquifer/L_CrystalAquifer', 'Underdeep/Veinward/L_Veinward',
    'Underdeep/DeepwayGate/L_DeepwayGate',
    'Underdeep/PressureVault/L_PressureVault',
    'Ashara/DustgatePass/L_DustgatePass', 'Ashara/SaffronBazaar/L_SaffronBazaar',
    'Ashara/SunkenCistern/L_SunkenCistern', 'Ashara/GlassDunes/L_GlassDunes',
    'Ashara/SunspireCrossing/L_SunspireCrossing',
    'Verdanth/CanopyRoad/L_CanopyRoad', 'Verdanth/Rainmarket/L_Rainmarket',
    'Verdanth/RainmarketDyehouse/L_RainmarketDyehouse',
    'Verdanth/VinewaterBasin/L_VinewaterBasin', 'Verdanth/RootTemple/L_RootTemple',
    'Verdanth/EstuaryWatch/L_EstuaryWatch',
    'Tidebreak/SaltwindApproach/L_SaltwindApproach', 'Tidebreak/Driftmarket/L_Driftmarket',
    'Tidebreak/TideglassMarsh/L_TideglassMarsh', 'Tidebreak/WreckwaterCove/L_WreckwaterCove',
    'Tidebreak/BreakwaterCitadel/L_BreakwaterCitadel',
    'Nerathis/WreckLanding/L_WreckLanding', 'Nerathis/SurveyHold/L_SurveyHold',
    'Nerathis/DrownedVestibule/L_DrownedVestibule',
    'Nerathis/LanternSanctum/L_LanternSanctum',
    'Frostheim/SnowlinePass/L_SnowlinePass', 'Frostheim/Ridgehold/L_Ridgehold', 'Frostheim/RidgeholdForge/L_RidgeholdForge',
    'Frostheim/GlacierVault/L_GlacierVault',
    'Skyreach/Cloudhaven/L_Cloudhaven', 'Solkaris/ResonanceWorks/L_ResonanceWorks',
    'Kenzora/BellRoad/L_BellRoad', 'Ashlands/EclipseCrucible/L_EclipseCrucible',
    'Overworld/L_EldervaleOverworld'
foreach ($region in $regionalMaps) {
    $localMap = "Aetherbound/World/$region"
    if (Test-Path -LiteralPath "$project/Content/$localMap.umap") {
        $maps += "/Game/$localMap"
    }
}
$uat = Join-Path $EngineRoot 'Engine/Build/BatchFiles/RunUAT.bat'
$ddc = Join-Path $project 'DerivedDataCache'
if (!$ArchiveDirectory) { $ArchiveDirectory = "$project/Artifacts/Elderboom-Development" }
& $uat BuildCookRun "-project=$project/Aetherbound.uproject" -noP4 -unattended -platform=Win64 `
    -clientconfig=Development -build -cook -stage -pak -iostore -package -archive `
    "-map=$($maps -join '+')" "-archivedirectory=$ArchiveDirectory" -ddc=InstalledNoZenLocalFallback `
    "-additionalcookeroptions=-DisablePlugins=FabLauncher -LocalDataCachePath=`"$ddc`""
if ($LASTEXITCODE) { exit $LASTEXITCODE }
$launcher = Join-Path $ArchiveDirectory 'Windows/Aetherbound.exe'
if (Test-Path -LiteralPath $launcher) {
    Copy-Item -LiteralPath $launcher -Destination (Join-Path $ArchiveDirectory 'Windows/The Sun We Owe.exe')
}

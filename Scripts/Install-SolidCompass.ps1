param([Parameter(Mandatory)][string]$PluginSource)

$ErrorActionPreference = 'Stop'
$project = Split-Path $PSScriptRoot
$source = (Resolve-Path -LiteralPath $PluginSource).Path
$destination = Join-Path $project 'Plugins/SolidCompassSystem'
$descriptorName = 'SolidCompassSystem.uplugin'
$descriptor = Get-Content -Raw -LiteralPath (Join-Path $source $descriptorName) | ConvertFrom-Json
if ($descriptor.EngineVersion -notmatch '^5\.8\.' -or 'SolidCompassSystem' -notin $descriptor.Modules.Name) {
    throw 'Use the Solid Compass and Ping System package for Unreal 5.8.'
}
if (Test-Path -LiteralPath $destination) {
    throw "A local Solid Compass copy already exists at $destination."
}

# Build the licensed module in the project with the active Unreal toolchain.
foreach ($folder in 'Source', 'Content', 'Resources') {
    if (!(Test-Path -LiteralPath (Join-Path $source $folder) -PathType Container)) {
        throw "The installed plugin is missing its $folder directory."
    }
}
$staging = Join-Path $project ("Intermediate/SolidCompassInstall-" + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $staging | Out-Null
foreach ($folder in 'Source', 'Content', 'Resources') {
    Copy-Item -LiteralPath (Join-Path $source $folder) -Destination $staging -Recurse
}
$descriptor | Add-Member -NotePropertyName Installed -NotePropertyValue $false -Force
$descriptor | ConvertTo-Json -Depth 12 | Set-Content -LiteralPath (Join-Path $staging $descriptorName) -Encoding utf8
[IO.Directory]::Move($staging, $destination)
Write-Output "Installed Solid Compass for this project at $destination"

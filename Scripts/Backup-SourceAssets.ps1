param(
    [Parameter(Mandatory)] [string] $BackupRoot
)
$ErrorActionPreference = 'Stop'
$project = (Resolve-Path -LiteralPath (Split-Path $PSScriptRoot)).Path
$backupBase = [IO.Path]::GetFullPath($BackupRoot)
if ($backupBase.TrimEnd('\') -eq $project.TrimEnd('\') -or
    $backupBase.StartsWith($project.TrimEnd('\') + '\', [StringComparison]::OrdinalIgnoreCase)) {
    throw 'Choose a backup directory outside the project.'
}

$snapshot = Join-Path $backupBase ('Aetherbound-' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
if (Test-Path -LiteralPath $snapshot) { throw "Snapshot already exists at $snapshot" }
[IO.Directory]::CreateDirectory($snapshot) | Out-Null
foreach ($folder in 'AssetRegistry', 'Config', 'Content', 'Documentation', 'Plugins', 'Scripts', 'Source', 'Tests') {
    $from = Join-Path $project $folder
    if (Test-Path -LiteralPath $from) {
        robocopy $from (Join-Path $snapshot $folder) /E /COPY:DAT /XJ /R:1 /W:1 /XD Binaries Intermediate __pycache__ /NJH /NJS /NFL /NDL /NP
        if ($LASTEXITCODE -ge 8) { throw "Backup failed for $folder. Check the partial snapshot at $snapshot." }
    }
}
foreach ($file in '.gitattributes', '.gitignore', 'Aetherbound.uproject', 'README.md') {
    Copy-Item -LiteralPath (Join-Path $project $file) -Destination $snapshot
}

foreach ($path in 'Config/UserEngine.ini', 'AssetRegistry/Local/catalog.json', 'Content/Aetherbound/World/Eldervale/Elderboom/L_Elderboom.umap') {
    $source = Join-Path $project $path
    if (Test-Path -LiteralPath $source) {
        $copy = Join-Path $snapshot $path
        if ((Get-FileHash -LiteralPath $source).Hash -ne (Get-FileHash -LiteralPath $copy).Hash) {
            throw "Backup verification failed for $path"
        }
    }
}
Write-Output "Verified snapshot: $snapshot"

# Put native Windows qualification inputs on a local fixed NTFS volume.
param([switch]$SourceCheckout)
$ErrorActionPreference = 'Stop'

function Test-LocalNtfs([string]$Path) {
    $drive = [IO.DriveInfo]::new([IO.Path]::GetPathRoot($Path))
    return $drive.DriveType -eq 'Fixed' -and $drive.DriveFormat -eq 'NTFS'
}

$base = @($env:RUNNER_TEMP, [Environment]::GetFolderPath('LocalApplicationData')) |
    Where-Object { Test-LocalNtfs $_ } | Select-Object -First 1
if (!$base) { throw 'Windows checks require a local fixed NTFS volume for fixture files.' }
$root = (New-Item -ItemType Directory -Path (Join-Path $base ([IO.Path]::GetRandomFileName()))).FullName
"path=$root" >> $env:GITHUB_OUTPUT
"TEMP=$root" >> $env:GITHUB_ENV
"TMP=$root" >> $env:GITHUB_ENV
Write-Host "Windows fixtures use local NTFS at $root."

if ($SourceCheckout) {
    $source = $env:GITHUB_WORKSPACE
    if (!(Test-LocalNtfs $source)) {
        $source = Join-Path $root 'source'
        git init --quiet $source
        if ($LASTEXITCODE) { exit $LASTEXITCODE }
        git -C $source fetch --quiet --no-tags --depth=1 $env:GITHUB_WORKSPACE $env:GITHUB_SHA
        if ($LASTEXITCODE) { exit $LASTEXITCODE }
        git -C $source checkout --quiet --detach FETCH_HEAD
        if ($LASTEXITCODE) { exit $LASTEXITCODE }
    }
    $head = git -C $source rev-parse HEAD
    if ($LASTEXITCODE -or $head -ne $env:GITHUB_SHA) { throw "Unexpected source revision at $source." }
    "source=$source" >> $env:GITHUB_OUTPUT
    Write-Host "Windows source checks use $source at $head."
}

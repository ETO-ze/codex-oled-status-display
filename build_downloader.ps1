$ErrorActionPreference = "Stop"

$projectRoot = $PSScriptRoot
$buildRoot = Join-Path $projectRoot ".downloader-build"
$distRoot = Join-Path $buildRoot "dist"
$workRoot = Join-Path $buildRoot "work"
$specRoot = Join-Path $buildRoot "spec"
$releaseRoot = Join-Path $projectRoot "release"
$setupPath = Join-Path $releaseRoot "CodexOLED-Bootstrap-Windows-x64.exe"
$checksumPath = "$setupPath.sha256"

& py -m pip install --disable-pip-version-check -q pyinstaller
if ($LASTEXITCODE -ne 0) {
    throw "Unable to install PyInstaller."
}

New-Item -ItemType Directory -Force -Path $distRoot, $workRoot, $specRoot, $releaseRoot | Out-Null

& py -m PyInstaller `
    --noconfirm `
    --clean `
    --onefile `
    --windowed `
    --name CodexOLED-Bootstrap-Windows-x64 `
    --distpath $distRoot `
    --workpath $workRoot `
    --specpath $specRoot `
    (Join-Path $projectRoot "host\codex_oled_installer.py")
if ($LASTEXITCODE -ne 0) {
    throw "Downloader build failed."
}

Copy-Item -Force (Join-Path $distRoot "CodexOLED-Bootstrap-Windows-x64.exe") $setupPath
$hash = (Get-FileHash -Algorithm SHA256 -LiteralPath $setupPath).Hash.ToLowerInvariant()
Set-Content -Encoding ascii -LiteralPath $checksumPath -Value "$hash  CodexOLED-Bootstrap-Windows-x64.exe"

Write-Output "Downloader: $setupPath"
Write-Output "Checksum: $checksumPath"

$ErrorActionPreference = "Stop"

$projectRoot = $PSScriptRoot
$buildRoot = Join-Path $projectRoot ".portable-build"
$distRoot = Join-Path $buildRoot "dist"
$workRoot = Join-Path $buildRoot "work"
$specRoot = Join-Path $buildRoot "spec"
$packageRoot = Join-Path $projectRoot "release\CodexOLED-Portable"
$zipPath = Join-Path $projectRoot "release\CodexOLED-Portable-Windows-x64.zip"
$checksumPath = "$zipPath.sha256"

function Compress-ArchiveWithRetry([string]$Source, [string]$Destination) {
    for ($attempt = 1; $attempt -le 10; $attempt++) {
        try {
            Compress-Archive -Force -Path $Source -DestinationPath $Destination -ErrorAction Stop
            return
        } catch {
            if ($attempt -eq 10) {
                throw
            }
            Start-Sleep -Milliseconds 750
        }
    }
}

& py -m pip install --disable-pip-version-check -q pyinstaller
if ($LASTEXITCODE -ne 0) {
    throw "Unable to install PyInstaller."
}
& py -m pip install --disable-pip-version-check -q -r (Join-Path $projectRoot "requirements.txt")
if ($LASTEXITCODE -ne 0) {
    throw "Unable to install the portable runtime dependencies."
}

New-Item -ItemType Directory -Force -Path $distRoot, $workRoot, $specRoot, $packageRoot | Out-Null

& py -m PyInstaller `
    --noconfirm `
    --clean `
    --onefile `
    --windowed `
    --exclude-module numpy `
    --name CodexOLED `
    --paths (Join-Path $projectRoot "host") `
    --distpath $distRoot `
    --workpath $workRoot `
    --specpath $specRoot `
    (Join-Path $projectRoot "host\codex_oled_app.py")
if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller build failed."
}

Copy-Item -Force (Join-Path $distRoot "CodexOLED.exe") (Join-Path $packageRoot "CodexOLED.exe")
Copy-Item -Force (Join-Path $projectRoot "portable\install_autostart.ps1") $packageRoot
Copy-Item -Force (Join-Path $projectRoot "portable\trust_publisher.ps1") $packageRoot
Copy-Item -Force (Join-Path $projectRoot "portable\README.txt") $packageRoot
Copy-Item -Force (Join-Path $projectRoot "docs\SIGNING.md") $packageRoot
Copy-Item -Force (Join-Path $projectRoot "LICENSE") $packageRoot
$publicCertificate = Join-Path $projectRoot "portable\ETO-ze-CodeSigning.cer"
if (Test-Path -LiteralPath $publicCertificate) {
    Copy-Item -Force $publicCertificate $packageRoot
}

Compress-ArchiveWithRetry (Join-Path $packageRoot "*") $zipPath
$hash = (Get-FileHash -Algorithm SHA256 -LiteralPath $zipPath).Hash.ToLowerInvariant()
Set-Content -Encoding ascii -LiteralPath $checksumPath -Value "$hash  CodexOLED-Portable-Windows-x64.zip"

Write-Output "Portable executable: $(Join-Path $packageRoot 'CodexOLED.exe')"
Write-Output "Portable package: $zipPath"
Write-Output "Portable checksum: $checksumPath"

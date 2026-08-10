param(
    [Parameter(Mandatory = $true)]
    [string]$CertificateThumbprint
)

$ErrorActionPreference = "Stop"
$projectRoot = $PSScriptRoot
$compilerCandidates = @(
    "C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
    "C:\Program Files\Inno Setup 6\ISCC.exe",
    (Join-Path $env:LOCALAPPDATA "Programs\Inno Setup 6\ISCC.exe")
)
$compiler = $compilerCandidates | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
if (-not $compiler) {
    throw "Inno Setup 6 was not found. Install it with: winget install --id JRSoftware.InnoSetup"
}

$portableExecutable = Join-Path $projectRoot "release\CodexOLED-Portable\CodexOLED.exe"
$setupExecutable = Join-Path $projectRoot "release\CodexOLED-Setup-Windows-x64.exe"
foreach ($lockedExecutable in @($portableExecutable, $setupExecutable)) {
    if (Test-Path -LiteralPath $lockedExecutable) {
        $lockedFullPath = [IO.Path]::GetFullPath($lockedExecutable)
        $lockedName = Split-Path -Leaf $lockedFullPath
        Get-CimInstance Win32_Process -Filter "Name='$lockedName'" -ErrorAction SilentlyContinue |
            Where-Object { $_.ExecutablePath -and ([IO.Path]::GetFullPath($_.ExecutablePath) -eq $lockedFullPath) } |
            ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
    }
}
Start-Sleep -Milliseconds 500

& (Join-Path $projectRoot "build_portable.ps1")

& (Join-Path $projectRoot "sign_release.ps1") -CertificateThumbprint $CertificateThumbprint -SkipSetup

& $compiler (Join-Path $projectRoot "installer\CodexOLED.iss")
if ($LASTEXITCODE -ne 0) {
    throw "Inno Setup compilation failed."
}

& (Join-Path $projectRoot "sign_release.ps1") -CertificateThumbprint $CertificateThumbprint -SkipPortable

Write-Output "Offline installer: $(Join-Path $projectRoot 'release\CodexOLED-Setup-Windows-x64.exe')"

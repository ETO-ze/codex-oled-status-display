param(
    [Parameter(Mandatory = $true)]
    [string]$CertificateThumbprint,
    [string]$TimestampUrl = "http://timestamp.digicert.com",
    [switch]$SkipPortable,
    [switch]$SkipSetup
)

$ErrorActionPreference = "Stop"
$projectRoot = $PSScriptRoot
$executable = Join-Path $projectRoot "release\CodexOLED-Portable\CodexOLED.exe"
$zipPath = Join-Path $projectRoot "release\CodexOLED-Portable-Windows-x64.zip"
$zipChecksumPath = "$zipPath.sha256"
$setupExecutable = Join-Path $projectRoot "release\CodexOLED-Setup-Windows-x64.exe"
$setupChecksumPath = "$setupExecutable.sha256"

if (-not $SkipPortable -and -not (Test-Path -LiteralPath $executable)) {
    throw "Build the portable package before signing it: $executable"
}

$signTool = Get-ChildItem -Path "C:\Program Files (x86)\Windows Kits\10\bin\*\x64\signtool.exe" -File -ErrorAction SilentlyContinue |
    Sort-Object FullName -Descending |
    Select-Object -First 1 -ExpandProperty FullName
if (-not $signTool) {
    throw "SignTool was not found. Install the Windows SDK Signing Tools feature."
}

function Protect-Executable([string]$Path, [string]$Description) {
    & $signTool sign /sha1 $CertificateThumbprint /fd SHA256 /d $Description $Path
    if ($LASTEXITCODE -ne 0) {
        throw "Signing failed: $Path"
    }

    & $signTool timestamp /tr $TimestampUrl /td SHA256 $Path
    if ($LASTEXITCODE -ne 0) {
        throw "Timestamping failed: $Path"
    }

    & $signTool verify /pa /v $Path
    if ($LASTEXITCODE -ne 0) {
        $signature = Get-AuthenticodeSignature -LiteralPath $Path
        if (-not $signature.SignerCertificate -or -not $signature.TimeStamperCertificate) {
            throw "Signature verification failed: $Path"
        }
        Write-Warning "The signature and timestamp are present, but this computer does not trust the self-signed publisher root."
    }
}

if (-not $SkipPortable) {
    Protect-Executable $executable "Codex OLED Status Display"
    Compress-Archive -Force -Path (Join-Path $projectRoot "release\CodexOLED-Portable\*") -DestinationPath $zipPath
    $zipHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $zipPath).Hash.ToLowerInvariant()
    Set-Content -Encoding ascii -LiteralPath $zipChecksumPath -Value "$zipHash  CodexOLED-Portable-Windows-x64.zip"
    Write-Output "Signed executable: $executable"
    Write-Output "Repacked archive: $zipPath"
}
if (-not $SkipSetup -and (Test-Path -LiteralPath $setupExecutable)) {
    Protect-Executable $setupExecutable "Codex OLED Setup"
    $setupHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $setupExecutable).Hash.ToLowerInvariant()
    Set-Content -Encoding ascii -LiteralPath $setupChecksumPath -Value "$setupHash  CodexOLED-Setup-Windows-x64.exe"
    Write-Output "Signed installer: $setupExecutable"
}

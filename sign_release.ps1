param(
    [Parameter(Mandatory = $true)]
    [string]$CertificateThumbprint,
    [string]$TimestampUrl = "http://timestamp.digicert.com"
)

$ErrorActionPreference = "Stop"
$projectRoot = $PSScriptRoot
$executable = Join-Path $projectRoot "release\CodexOLED-Portable\CodexOLED.exe"
$zipPath = Join-Path $projectRoot "release\CodexOLED-Portable-Windows-x64.zip"

if (-not (Test-Path -LiteralPath $executable)) {
    throw "Build the portable package before signing it: $executable"
}

$signTool = Get-ChildItem -Path "C:\Program Files (x86)\Windows Kits\10\bin\*\x64\signtool.exe" -File -ErrorAction SilentlyContinue |
    Sort-Object FullName -Descending |
    Select-Object -First 1 -ExpandProperty FullName
if (-not $signTool) {
    throw "SignTool was not found. Install the Windows SDK Signing Tools feature."
}

& $signTool sign /sha1 $CertificateThumbprint /fd SHA256 /d "Codex OLED Status Display" $executable
if ($LASTEXITCODE -ne 0) {
    throw "Signing failed."
}

& $signTool timestamp /tr $TimestampUrl /td SHA256 $executable
if ($LASTEXITCODE -ne 0) {
    throw "Timestamping failed."
}

& $signTool verify /pa /v $executable
if ($LASTEXITCODE -ne 0) {
    $signature = Get-AuthenticodeSignature -LiteralPath $executable
    if (-not $signature.SignerCertificate -or -not $signature.TimeStamperCertificate) {
        throw "Signature verification failed."
    }
    Write-Warning "The signature and timestamp are present, but this computer does not trust the self-signed publisher root."
}

Compress-Archive -Force -Path (Join-Path $projectRoot "release\CodexOLED-Portable\*") -DestinationPath $zipPath
Write-Output "Signed executable: $executable"
Write-Output "Repacked archive: $zipPath"

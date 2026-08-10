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

if (-not $SkipPortable -and -not (Test-Path -LiteralPath $executable)) {
    throw "Build the portable package before signing it: $executable"
}

$signTool = Get-ChildItem -Path "C:\Program Files (x86)\Windows Kits\10\bin\*\x64\signtool.exe" -File -ErrorAction SilentlyContinue |
    Sort-Object FullName -Descending |
    Select-Object -First 1 -ExpandProperty FullName
if (-not $signTool) {
    throw "SignTool was not found. Install the Windows SDK Signing Tools feature."
}

function Invoke-SignToolWithRetry([string[]]$Arguments, [string]$Action, [string]$Path) {
    for ($attempt = 1; $attempt -le 10; $attempt++) {
        & $signTool @Arguments
        if ($LASTEXITCODE -eq 0) {
            return
        }
        if ($attempt -eq 10) {
            throw "$Action failed: $Path"
        }
        Start-Sleep -Milliseconds 750
    }
}

function Protect-Executable([string]$Path, [string]$Description) {
    Invoke-SignToolWithRetry @("sign", "/sha1", $CertificateThumbprint, "/fd", "SHA256", "/d", $Description, $Path) "Signing" $Path
    Invoke-SignToolWithRetry @("timestamp", "/tr", $TimestampUrl, "/td", "SHA256", $Path) "Timestamping" $Path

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
    Compress-ArchiveWithRetry (Join-Path $projectRoot "release\CodexOLED-Portable\*") $zipPath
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

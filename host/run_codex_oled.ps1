param(
    [string]$Port = "auto"
)

$projectRoot = Split-Path -Parent $PSScriptRoot
& py -c "import serial" 2>$null
if ($LASTEXITCODE -ne 0) {
    & py -m pip install --disable-pip-version-check -q -r (Join-Path $projectRoot "requirements.txt")
    if ($LASTEXITCODE -ne 0) {
        throw "Unable to install the OLED host dependencies."
    }
}
$bridge = Start-Process -FilePath "py" -ArgumentList (Join-Path $PSScriptRoot "codex_activity_bridge.py") -WindowStyle Hidden -PassThru
try {
    & py (Join-Path $PSScriptRoot "codex_oled_status.py") --port $Port --hidden
}
finally {
    if (-not $bridge.HasExited) {
        Stop-Process -Id $bridge.Id -Force
    }
}

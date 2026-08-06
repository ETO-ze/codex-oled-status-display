param(
    [string]$Port = "auto"
)

$projectRoot = Split-Path -Parent $PSScriptRoot
& py -m pip install --disable-pip-version-check -q -r (Join-Path $projectRoot "requirements.txt")
$bridge = Start-Process -FilePath "py" -ArgumentList (Join-Path $PSScriptRoot "codex_activity_bridge.py") -WindowStyle Hidden -PassThru
try {
    & py (Join-Path $PSScriptRoot "codex_oled_status.py") --port $Port
}
finally {
    if (-not $bridge.HasExited) {
        Stop-Process -Id $bridge.Id -Force
    }
}

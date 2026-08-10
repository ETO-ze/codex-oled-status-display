param(
    [string]$Port = "auto"
)

$ErrorActionPreference = "Stop"

$launcher = Join-Path $PSScriptRoot "run_codex_oled.ps1"
if (-not (Test-Path -LiteralPath $launcher)) {
    throw "OLED launcher not found: $launcher"
}

$startup = [Environment]::GetFolderPath("Startup")
$shortcutPath = Join-Path $startup "Codex OLED Status Display.lnk"
$powershell = Join-Path $PSHOME "powershell.exe"
if (-not (Test-Path -LiteralPath $powershell)) {
    $powershell = "powershell.exe"
}

$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut($shortcutPath)
$shortcut.TargetPath = $powershell
$shortcut.Arguments = '-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "{0}" -Port "{1}"' -f $launcher, $Port
$shortcut.WorkingDirectory = Split-Path -Parent $PSScriptRoot
$shortcut.Description = "Start the Codex OLED activity bridge and USB display publisher"
$shortcut.WindowStyle = 7
$shortcut.Save()

Write-Output "Installed current-user startup shortcut: $shortcutPath"
Write-Output "Serial port setting: $Port"

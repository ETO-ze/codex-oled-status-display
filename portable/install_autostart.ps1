$ErrorActionPreference = "Stop"

$executable = Join-Path $PSScriptRoot "CodexOLED.exe"
if (-not (Test-Path -LiteralPath $executable)) {
    throw "CodexOLED.exe must remain beside this script."
}

$startup = [Environment]::GetFolderPath("Startup")
$shortcutPath = Join-Path $startup "Codex OLED Status Display.lnk"
$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut($shortcutPath)
$shortcut.TargetPath = $executable
$shortcut.Arguments = "--hidden"
$shortcut.WorkingDirectory = $PSScriptRoot
$shortcut.Description = "Start Codex OLED automatically at Windows sign-in"
$shortcut.Save()

Write-Output "Installed startup shortcut: $shortcutPath"

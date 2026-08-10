$startup = [Environment]::GetFolderPath("Startup")
$shortcutPath = Join-Path $startup "Codex OLED Status Display.lnk"

if (Test-Path -LiteralPath $shortcutPath) {
    Remove-Item -LiteralPath $shortcutPath
    Write-Output "Removed startup shortcut: $shortcutPath"
} else {
    Write-Output "Startup shortcut is not installed."
}

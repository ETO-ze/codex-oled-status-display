Codex OLED Portable Edition
===========================

For most Windows users, the standard CodexOLED-Setup-Windows-x64.exe wizard is
recommended. This portable folder is intended for copy-and-run use.

Quick start:
1. Connect the RP2040-Zero that already has the Codex OLED firmware installed.
2. Make sure Codex Desktop is running.
3. Double-click CodexOLED.exe.

No Python installation, pyserial package, or COM-port setting is required. The
application discovers the RP2040 USB serial device and local Codex sessions
automatically. A normal launch opens the control center; pass --hidden for a
tray-only launch. Double-click the tray cat to show the control center; use its
menu to hide it or exit.

Optional auto-start:
Right-click install_autostart.ps1 and choose "Run with PowerShell" to start the
application whenever the current Windows user signs in. If this folder is moved,
run that script again so the shortcut points to the new location.

Windows security note:
Modern Windows versions do not automatically launch ordinary USB executables
when a device is inserted. The first launch therefore requires a double-click.
Because this build uses a personal self-signed publisher, Windows SmartScreen
may still show an "Unknown publisher" notice on a new computer; choose "More
info" and "Run anyway" after confirming the file came from this project.

Self-signed publisher certificate:
This package is signed by CN=ETO-ze. On a computer you control, run
trust_publisher.ps1 and approve the Windows root-certificate warning once to
trust that publisher. Verify the certificate SHA-1 fingerprint before approval:
69F6F44BCAF63B137B8A91D0199FAA1EC9E355FF

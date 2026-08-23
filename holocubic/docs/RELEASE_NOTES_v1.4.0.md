# HoloCubic Hub 1.4.0

## Single executable

`HoloCubicHub.exe` now replaces the separate configuration and background bridge executables.

- Normal launch opens the Workbench.
- `--background` is silent and is the mode used by Windows sign-in.
- The bridge stops cleanly when the Workbench needs exclusive USB access, then restarts from the same executable.
- A device-port selection is discovered dynamically; the release contains no per-computer port setting.

## Stability improvements

- Fixed an LVGL application-transition crash path that could leave the display frozen after switching apps.
- Fixed the screen-share startup acknowledgment sequence and reduced Codex frame pressure with safe JPEG sizing and two-frame-per-second streaming.
- Fixed Wi-Fi reconnect detection when the radio link disappears but the previous state flag remained set.
- Serialized background bridge USB operations so concurrent LED, clock and app-switch commands cannot interleave.
- Retained offline clock synchronization and the five-minute return from Codex display to the normal clock page.

## Privacy

The release does not include runtime configuration, logs, Wi-Fi credentials, addresses, network names, usernames, machine-specific paths or device identifiers. The Workbench sends a manually entered or automatically detected 2.4 GHz credential directly to the device and does not expose it again.

## Known limitation

The release removes the observed common desktop freeze paths, but the full upstream firmware still has synchronous networking and decode paths. The next hardening milestone is documented in `STABILITY_REPORT.md`: move network producers to workers, make screen-share receive non-blocking, enforce LVGL ownership, and add a soak-test gate.

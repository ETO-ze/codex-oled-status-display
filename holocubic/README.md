# HoloCubic Hub

HoloCubic Hub is a desktop companion and stability patch set for an ESP32 HoloCubic display. It combines the configuration workbench and the invisible Codex status bridge into **one Windows executable**.

The executable has two modes:

- Open it normally to configure Wi-Fi, weather, pictures, stocks, Bilibili, anniversaries, media, RGB, PC monitoring and screen sharing.
- Windows starts the same file with `--background` at sign-in. This mode is windowless, maintains the offline clock over USB, and shows Codex activity only while work is active.

No Python installation, environment variable, fixed serial-port number, account token, Wi-Fi password, address, or network name is embedded in the release.

![HoloCubic Workbench overview](docs/images/workbench-overview.png)

![Codex display state system](docs/images/codex-status-preview.png)

## What is included

| Area | Capability |
| --- | --- |
| Workbench | Local settings, device inspection, automatic 2.4 GHz Wi-Fi setup, Picture workspace, stock/watchlist controls and AIO settings |
| Codex display | Animated `IDLE` / `THINK` / `TOOL` / `DONE` / `ERROR` status page; active task count; 5-minute automatic return to the clock |
| Display transport | JPEG screen-share transport with handshake, back-pressure and a conservative 2 FPS status mode |
| Offline reliability | USB time synchronization at startup and every six hours; clock remains useful without Wi-Fi |
| LED behaviour | Yellow while thinking/tool use, green when complete, red on error, and the user RGB effect is restored on the normal desktop |
| Firmware patch set | Safer remote app transitions, Wi-Fi reconnect correction, deterministic screen-share listener start, local config protocol and password-safe diagnostics |

## Install and run

1. Download `HoloCubicHub.exe` from the matching GitHub Release.
2. Connect the HoloCubic by USB, open the executable, and use **连接检测**. The program chooses a compatible USB-UART device automatically; do not assume a fixed `COM` number.
3. On the Wi-Fi page, use **自动使用当前电脑的 2.4G Wi-Fi** or enter a 2.4 GHz network manually. Passwords are sent directly to the device and are never returned to the UI, logs, source tree, or release.
4. Enable the login-start option in the workbench if desired. It registers this same executable with `--background`; no second helper executable is required.

To run the background service manually:

```powershell
.\HoloCubicHub.exe --background
```

## Stability work

The detailed fault analysis, current mitigations, and remaining firmware refactor are in [docs/STABILITY_REPORT.md](docs/STABILITY_REPORT.md). In brief, the important changes are:

1. A remote application transition could touch LVGL objects after the previous application's cleanup callback had destroyed them. The patched controller recreates the launcher surface before re-entering an app.
2. The screen-share client consumed the server's initial readiness acknowledgment as though it acknowledged the first JPEG. It now consumes the readiness acknowledgment first, then enforces one frame / one acknowledgment.
3. Oversized status JPEGs could exceed a receiver read window. The status renderer now targets a compact frame at two FPS, preserving legibility while avoiding decoder saturation.
4. Lost Wi-Fi could leave an internal connected flag stale, preventing a fresh association attempt. The patched state machine checks both the stored flag and the live radio state.
5. The former separate workbench and bridge processes could compete for USB. One executable plus serialized bridge device operations removes the common contention path.

## Source layout

```text
holocubic/
├── desktop/                 Windows workbench, bridge and one-file entry point
├── firmware/patched-source/ Focused, patched firmware source snapshots
└── docs/                    Stability analysis, release tests and project images
```

The firmware snapshot is intentionally focused rather than a fork of the entire upstream project. Copy its four patched files into a matching AIO firmware checkout before building with PlatformIO. Preserve the upstream project's license and attribution when redistributing a complete firmware image.

## Build the executable

Requirements: Windows, Python 3.11+, and the packages in `desktop/requirements.txt` plus PyInstaller.

```powershell
cd holocubic\desktop
py -m pip install -r requirements.txt pyinstaller
py -m PyInstaller --noconfirm --clean --noconsole --onefile --name HoloCubicHub --add-data "assets\duskrain_rose.jpg;assets" holocubic_hub.py
```

The result is `dist/HoloCubicHub.exe`. Keep runtime settings out of source control; they are intentionally excluded by `.gitignore`.

## Privacy and security

- Wi-Fi passwords are neither displayed after saving nor committed to this repository.
- Runtime files, logs and generated build files are excluded from the source snapshot.
- Project documentation and images use neutral, synthetic state names only; no machine name, username, filesystem path, address, SSID, token or device identifier is published.
- Screen sharing is for the local network display endpoint. Use only on a trusted network.

## Upstream acknowledgement

This module is an integration layer built around the HoloCubic/AIO firmware ecosystem. Please retain upstream licenses and notices when working with the full firmware base.

# Release verification record

## Desktop package

- Python syntax compilation completed for the hub, workbench, bridge, device protocol and screen-share client.
- PyInstaller produced the one-file, no-console `HoloCubicHub.exe` package.
- The packaged `--background` mode created its bridge state, remained alive, received a stop request and removed state cleanly.
- The bridge serial access is now guarded by a shared re-entrant lock.

## Device and protocol checks completed during the firmware work

- Remote app switch path exercised after the LVGL transition correction.
- Screen-share readiness handshake and compact status transfer exercised.
- Status stream constrained to two frames per second.
- LED transitions exercised for tool/yellow, completion/green, error/red and normal-desktop RGB restoration.
- USB offline time synchronization exercised.
- Wi-Fi reconnect sequence exercised after live-link state correction.

## Deliberately excluded from release

- Runtime defaults and configuration files.
- Device logs and serial captures.
- Network credentials, addresses and Wi-Fi names.
- Per-computer build folders and prior executable artifacts.

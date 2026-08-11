# Verification

The following checks were completed on the assembled RP2040 connection:

| Check | Result |
|---|---|
| Python source compilation | Host and MicroPython source passed `py -m py_compile`. |
| Frame data | Six startup bitmap modules were checked at 1024 bytes each. |
| USB connection | RP2040 MicroPython USB serial detected as `COM20`. |
| Firmware upload | `main.py` transferred with `mpremote`. |
| Serial protocol | `IDLE`, `THINK`, `TOOL`, `DONE`, `ERROR` and `TEST` were accepted and acknowledged. |
| End-to-end bridge | A local Codex `TOOL EXEC` event reached the RP2040 and returned `CODEX ACK TOOL TOOL EXEC`. |
| State regression | Intermediate commentary was verified not to map to `DONE`; only `final` and `task_complete` do. |
| USB recovery | A simulated serial write failure released the old handle; automatic discovery reconnected on a replacement COM port and resent the state. |
| Startup timing | After a real COM20 reset, SH1106 was detected at `0x3C`; repeated status heartbeats survived the startup animation and received `CODEX ACK TOOL HEARTBEAT TEST`. |
| Standby animation | `idle_anim.py` passed all four-frame framebuffer render checks; deployed COM20 firmware detected `0x3C` and acknowledged `IDLE / CAT NAPPING`. |
| Activity privacy | Tool arguments and unknown tool names are reduced to fixed allowlisted labels; successful tool output preserves the active label. |
| Animated status scenes | Host-side render tests covered `THINK`, `TOOL`, `DONE`, `ERROR`, and `TEST`, including seamless long-text ticker drawing. |
| COM7 deployment | Updated `main.py` and `status_anim.py` were deployed to the RP2040; all five normal states returned `CODEX ACK`, including a 39-character tool activity. |
| Portable Windows build | A 64-bit one-file `CodexOLED.exe` launched without the source Python entry points, discovered the relocated Codex session root, created its LocalAppData status file and acquired COM7. |
| Standard installer | The signed offline Inno Setup package installed the runtime, uninstaller, desktop shortcut and current-user Startup shortcut under `%LOCALAPPDATA%\CodexOLED`. |
| Installed COM7 runtime | The installed executable automatically selected Raspberry Pi VID `0x2E8A`, logged `RP2040 connected: COM7`, and reconnected after a direct device smoke test. |
| Installed device ACK | Direct serial testing of the installed setup returned `CODEX ACK` for `IDLE`, `THINK`, `TOOL`, `DONE`, and `ERROR`. |
| Single instance | A duplicate installed launch exited through the named mutex while the original tray runtime remained connected. |
| Bootstrap freeze | Background Tk calls were replaced by a worker-event queue polled by the main UI thread; the standard installer embeds the runtime and needs no network during installation. |
| Control center | The installed v1.0.3 desktop shortcut revealed the already-running hidden instance; the dashboard reported COM7 connected and displayed live Codex activity without creating a second runtime. |
| Offline indicators | With no desktop publisher connected, COM7 directly returned active-low RGB levels `1,1,1`, confirming that all three LEDs stay off. |
| Connected idle indicator | With Codex connected and the aggregate state idle, COM7 returned `1,1,0`, confirming that only green is lit. |
| Multi-project active indicator | An older active project beat a newer completed project in the aggregate state; the installed v1.0.3 runtime published `TOOL`, connected COM7, and the board returned `1,0,1`, confirming that only yellow is lit. |
| Long-running sibling task | The v1.0.4 bridge kept a sibling task visible through the Codex thread index even though its multi-megabyte rollout file had not been the newest session; its mapped state remained `TOOL`. |
| Session-root deduplication | The configured `D:\CodexData\.codex` root and the user-profile junction resolved to one canonical session root instead of scanning every rollout twice. |
| Stable completion transition | Regression tests confirmed that an unchanged completed task publishes `DONE`, transitions once to `IDLE` after 12 seconds, and never replays the stale `DONE`. |
| Installed v1.0.4 end-to-end | The installed aggregate published `TOOL / RUNNING PROJECT CHECKS`, automatically connected COM7, and a direct active-low RGB read returned `1,0,1` (yellow only). |
| Active task count aggregation | A live three-session snapshot returned `TOOL / RUNNING PROJECT CHECKS / 3`; completed and error sessions are excluded from the executing count. |
| OLED task counter render | Render tests confirmed that the former `USB` position shows right-aligned `T3`, offline shows `--`, and counts over 99 clamp to `T99+`. |
| COM7 task counter protocol | Updated firmware returned `CODEX ACK TOOL COUNT DISPLAY TEST TASKS 3`, confirming that `active_count` reached the RP2040. |
| Installed v1.0.5 end-to-end | The signed v1.0.5 installer completed with exit code 0; its runtime published `active_count` in `status.json`, automatically connected COM7, and logged live count changes. |

For board-level fabrication checks, see [../TEST_REPORT.md](../TEST_REPORT.md).

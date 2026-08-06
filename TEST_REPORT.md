# Verification report

Verified locally on 2026-07-31.

| Check | Result |
|---|---|
| Final board envelope | 35.40 x 42.00 mm; the upper 35.40 x 33.50 mm is the OLED mounting zone and the lower 8.50 mm is the exposed USB-C tail |
| Display mounting-hole centres | `(2.50,2.50)`, `(32.90,2.50)`, `(2.50,31.00)`, `(32.90,31.00)` mm |
| Mounting holes | 3.2 mm NPTH with 4.5 mm outside diameter |
| OLED header | J1.1-4 = `GND`, `3V3`, `SCL`, `SDA`; J1.1 at `(13.89,2.00)` mm, 2.54 mm pitch |
| RP2040-Zero pin mapping | U1.21 `3V3`, U1.22 `GND`, U1.6 `GP5/SCL`, U1.5 `GP4/SDA` |
| Status indicator mapping | LED1 red/U1.1 GP0 = `ERROR`; LED2 yellow/U1.2 GP1 = `THINK`/`TOOL`; LED3 green/U1.3 GP2 = `DONE`; each uses a 680 ohm 3.3 V pull-up and is active-low |
| PCB DRC | Re-run after the LED addition: 0 routing, clearance, or connectivity errors |
| USB host scripts | `py -m py_compile host/codex_activity_bridge.py host/codex_oled_status.py host/set_status.py` passed; automatic serial detection recognises the connected USB serial device |
| Local Codex bridge | The newest local Codex session JSONL was read and a tool-call event was mapped to `TOOL / TOOL EXEC`; no conversation body is transmitted |
| RP2040 USB test | COM20 accepted the deployed MicroPython status message and returned `CODEX ACK TOOL TOOL EXEC` |

The deployed receiver is `firmware/micropython/main.py`. It retains the DuskRain
startup page, handles the five normal Codex states over USB CDC, and supports a
temporary `TEST` state that lights all three status LEDs for assembly checks.

# Carrier-board specification

## Electrical design

| Ref | Part | Requirement |
|---|---|---|
| U1 | Waveshare RP2040-Zero | castellated MCU module; onboard USB-C provides PC power, UF2 upload and USB CDC serial |
| J1 | 1x4, 2.54 mm female header | OLED header, pin order `GND VCC SCL SDA` |
| MH1-MH4 | 3.2 mm NPTH, 4.5 mm copper keepout | M3 display mounting holes |

Use a two-layer 35.40 x 42.00 mm board. The top 35.40 x 33.50 mm is the exact supplied OLED mounting zone; the 8.50 mm lower tail leaves U1's onboard USB-C accessible outside the OLED outline. M3 holes are at `(2.50, 2.50)`, `(32.90, 2.50)`, `(2.50, 31.00)`, and `(32.90, 31.00)` mm in that mounting zone. J1.1 is at `(13.89, 2.00)` mm and the 2.54 mm pitch order is `GND, VCC, SCL, SDA`. This PCB is a front-side stack: install the OLED using raised headers/stand-offs above U1, while the USB-C tail remains exposed. Power comes from USB through U1; do not feed OLED `VCC` with 5 V. The module's built-in BOOT button is used for UF2 programming, so no external BOOT switch or USB-to-UART board is required. This minimal carrier assumes the selected OLED module includes its normal onboard I2C pull-ups and local decoupling; confirm that on the purchased module before fabrication.

## Netlist

| Net | Pins |
|---|---|
| `+3V3` | U1.21 (3V3), J1.2 |
| `GND` | U1.22 (GND), J1.1 |
| `OLED_SCL` | U1.6 (GP5), J1.3 |
| `OLED_SDA` | U1.5 (GP4), J1.4 |

The same four-wire circuit is drawn in [SCHEMATIC.md](SCHEMATIC.md); it is the authoritative connection table for fabrication and assembly.

## Firmware contract

The host sends newline-delimited JSON over USB serial at 115200 baud:

```json
{"frame":"TOOL","detail":"PCB: routing I2C","online":true}
```

The firmware targets a 128x64 SH1106/SSD1306 I2C display at `0x3C` and uses GP4 as SDA and GP5 as SCL. It defaults to SH1106; set `OLED_USE_SSD1306` to `1` only for a module labelled SSD1306.

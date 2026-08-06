# Bill of materials

| Ref. | Qty. | Part | Recommended specification / LCSC | Notes |
|---|---:|---|---|---|
| U1 | 1 | Waveshare RP2040-Zero | RP2040-Zero with onboard USB-C | USB-C supplies power, firmware upload and USB CDC status data. |
| OLED | 1 | 1.3-inch monochrome OLED | 128x64, SH1106, I2C, 4-pin | Connector order on the OLED module: `GND / VCC / SCL / SDA`. |
| J1 | 1 | 1x4 2.54 mm female socket | Through-hole, vertical | Fit a matching male pin header to the OLED module. |
| LED1 | 1 | Red 0805 LED | NCD0805R1, LCSC `C84256` | `ERROR`; cathode connects to GP0. |
| LED2 | 1 | Yellow 0805 LED | KT-0805Y, LCSC `C2296` | `THINK` / `TOOL`; cathode connects to GP1. |
| LED3 | 1 | Green 0805 LED | KT-0805G, LCSC `C2297` | `DONE`; cathode connects to GP2. |
| R1-R3 | 3 | 680 ohm 0603 resistor | LCSC `C23228` or equivalent | One current-limiting resistor per LED; no polarity. |
| MH1-MH4 | 4 | M3 hardware | 3.2 mm clearance hole | Use M3 screws/spacers; keep the 4.5 mm keepout clear. |

## LED polarity

The LED wiring is active-low: `3V3 -> 680R -> LED anode`, while the LED
cathode goes to its GP pin. Do not judge polarity by the physical orientation
of the component on the board. Use the LED's cathode mark and, if unsure, a
multimeter diode test before soldering.

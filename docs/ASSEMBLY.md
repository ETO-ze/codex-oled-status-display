# Assembly and first power-on

## Mechanical stack

1. Solder the RP2040-Zero to U1, orienting its USB-C end toward the exposed
   tail of the carrier PCB.
2. Fit the 1x4 socket at J1 and a matching raised pin header to the OLED.
3. Install spacers so the OLED clears the RP2040-Zero and its USB-C plug.
4. Install LEDs and their 680 ohm resistors. The resistor direction is
   irrelevant; LED cathodes face the GPIO side of each LED net.
5. Fasten the display through the four 3.2 mm M3 mounting holes.

## OLED wiring

| OLED module marking | Carrier J1 | RP2040-Zero |
|---|---:|---|
| GND | 1 | GND / U1.22 |
| VCC | 2 | 3V3 / U1.21 |
| SCL | 3 | GP5 / U1.6 |
| SDA | 4 | GP4 / U1.5 |

Use **3.3 V** for the OLED. Do not wire its VCC terminal to 5 V.

## LED check before full assembly

The MicroPython firmware accepts the diagnostic state below. It turns on all
three LED outputs simultaneously, then return to `IDLE` after checking.

```json
{"frame":"TEST","detail":"ALL LEDS ON","online":true}
```

Normal behaviour is red for `ERROR`, yellow for `THINK`/`TOOL`, and green for
`DONE`. In `IDLE` all three LEDs are off.

## I2C troubleshooting

At boot the serial console prints the discovered I2C addresses. A correct
SH1106 module reports a single `0x3c` or `0x3d`. No address, every address, or
an OLED that stays dark indicates a physical issue: check 3.3 V, GND, SDA and
SCL for solder bridges, missing joints and swapped wires before changing code.

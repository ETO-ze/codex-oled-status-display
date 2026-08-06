# Final electrical schematic

```text
              USB-C to PC
                   |
        +-----------------------+
        | U1 Waveshare          |
        | RP2040-Zero           |
        |                       |
 +3V3 --+ 3V3 (pin 21)          |
 GND ---+ GND (pin 22)          |
 SDA ---+ GP4 (pin 5)           |
 SCL ---+ GP5 (pin 6)           |
        +-----------------------+
           |      |      |      |
        J1.2   J1.1   J1.4   J1.3
        VCC    GND    SDA    SCL
           \______ 1.3-inch OLED ______/

 U1.GP0 -- LED1 red ---- R1 680R ---- +3V3    (active-low fault)
 U1.GP1 -- LED2 yellow - R2 680R ---- +3V3    (active-low executing)
 U1.GP2 -- LED3 green -- R3 680R ---- +3V3    (active-low complete)
```

## Authoritative connection table

| OLED header J1 | Signal | RP2040-Zero U1 |
|---|---|---|
| 1 | GND | pin 22 GND |
| 2 | VCC / 3V3 | pin 21 3V3 |
| 3 | SCL | pin 6 GP5 |
| 4 | SDA | pin 5 GP4 |

## Status LEDs

| PCB reference | Colour | U1 net / GPIO | Firmware state |
|---|---|---|---|
| LED1 + R1 (680 ohm) | Red | `LED_RED_CTL`, GP0 / U1.1 | `ERROR` |
| LED2 + R2 (680 ohm) | Yellow | `LED_YELLOW_CTL`, GP1 / U1.2 | `THINK`, `TOOL` |
| LED3 + R3 (680 ohm) | Green | `LED_GREEN_CTL`, GP2 / U1.3 | `DONE` |

Each LED is connected from 3.3 V through its resistor to the GPIO, making it
active-low. The firmware drives an LED LOW to light it and defaults all three
to OFF during boot.

USB-C is deliberately not repeated as a second connector: it is part of U1 and is the only connection to the PC. It supplies U1, exposes the USB CDC serial device used by the host program, and enters UF2 boot mode using U1's built-in BOOT control. Do not add a 5 V connection to J1.2.

# CodexOLED - HS20HS072RX 2-inch TFT carrier, v0.2

## Design source and scope

This is the first PCB revision for the bare **HS20HS072RX** TFT LCD supplied
in `C5329582_LCD显示屏_HS20HS072RX_规格书_WJ1776294.PDF`. It replaces the
previous provisional Waveshare 8-pin module assumption.

The display is a 240 x 320, 262K-colour, normally-transmissive TFT using an
ST7789T3 controller and a 4-wire SPI write interface. The carrier retains the
Waveshare RP2040-Zero module for USB-C power, firmware upload, and USB serial
status transport.

**Revision note — bare MCU implementation:** The working EasyEDA page now
replaces the RP2040-Zero module with a bare RP2040 QFN-56, external 2 MB QSPI
flash, 12 MHz crystal, USB-C, and a four-pad SWD programming connector. Treat
the RP2040-Zero wording below as superseded by this note while the document is
being consolidated.

## Confirmed display facts

| Item | Specification |
|---|---|
| Panel part | HS20HS072RX |
| Driver | ST7789T3 |
| Resolution | 240(H) x 320(V) RGB |
| LCD outline | 51.80 x 36.20 mm |
| Active area | 40.80 x 30.60 mm |
| Module thickness | 2.05 mm nominal (drawing tolerance +0.05/-0.20) |
| FPC | 12 contacts, 0.50 mm pitch, 6.50 mm contact width |
| FPC free tail | 20.725 mm nominal from drawing datum |
| Logic I/O rail, IOVCC | 1.65 to 3.30 V (1.8 V typical) |
| Controller supply, VCC | 2.40 to 3.30 V (2.75 V typical) |
| Backlight | 4 white LEDs in parallel, 3.0 V typical at 80 mA total |
| Operating range | -20 to +70 C |

## Electrical architecture

`IOVCC` and `VCC` are both specified up to 3.3 V. This revision powers both
from the RP2040-Zero regulated `+3V3` rail and uses direct 3.3 V SPI signals;
no level shifter is required. This is within the display data-sheet limits and
the input-high threshold at 3.3 V supply (>=0.7 x IOVCC).

The backlight is separate from LCD logic. Do **not** connect it directly to a
GPIO. Use a low-side, 80 mA constant-current sink with a PWM/enable input from
GP8. The selected driver must be rated for 80 mA continuous LED current and
must regulate at the available 3.3 V headroom. A final part is gated on its
data-sheet dropout voltage and dimming behaviour; the schematic reserves this
as `U2`/`Q1` rather than pretending the raw panel LED string has a resistor.

## FPC pin contract

The mapping below follows the data-sheet pin table. Pin-1 orientation must be
verified against the chosen FPC connector's contact side before assembly.

| LCD pin | Name | Carrier net | Bare RP2040 |
|---:|---|---|---|
| 1 | GND | `GND` | exposed pad / system ground |
| 2 | CS | `LCD_CS_N` | GPIO5, package pin 7 |
| 3 | RS | `LCD_DC` | GPIO4, package pin 6 |
| 4 | SCL | `LCD_SCK` | GPIO6, package pin 8 / SPI0 SCK |
| 5 | SDA | `LCD_MOSI` | GPIO7, package pin 9 / SPI0 TX |
| 6 | RST | `LCD_RST_N` | GPIO3, package pin 5 |
| 7 | NC | `NC` | no connection |
| 8 | I/O-VCC | `+3V3` | 3.3 V regulator rail |
| 9 | VCC | `+3V3` | 3.3 V regulator rail |
| 10 | LEDA | `LCD_LEDA` | +3V3 through TPS61165 current-driver topology |
| 11 | LEDK | `LCD_LED_K` | U2/Q1 constant-current sink |
| 12 | GND | `GND` | GND pin 22 |

`LCD_CS_N` and `LCD_RST_N` each receive a 10 kohm pull-up to `+3V3_LCD` so the
panel remains deselected and out of reset during MCU boot. Use 22 ohm series
resistors on SCK and MOSI at U1; retain DNP footprints for CS/DC/RST series
resistors if signal integrity requires them after bring-up.

## PCB target

- 4 layers, 1.2 mm FR-4. L2 is uninterrupted GND; L1 is for RP2040/QSPI,
  crystal, USB, and other critical routes.
- Carrier target: **36 x 28 mm**. The ZIF and USB-C remain top-side; passive
  parts may use the rear only after enclosure-height verification.
- J2 USB-C is centred on the south edge; it remains accessible through the case.
- J1 is a 12-position, 0.5 mm-pitch ZIF FPC connector on the north edge with
  the flex cable leaving toward the display tail.
- Place C1 (100 nF) and C2 (4.7 uF) within 3 mm of J1 pins 8/9 and a ground pin.
- Place U2/Q1, its sense/program network and LED supply loop away from the FPC
  signal pins; use wide traces for the 80 mA backlight loop.

## Mechanical baseline

- Display glass/module envelope: 51.8 x 36.2 x 2.05 mm.
- Visible opening: 41.6 x 31.4 mm, providing 0.4 mm overlap on every active-area edge.
- The FPC exits from the long-side centreline and has a 20.725 mm free tail.
  Its gold fingers face the display front; use upper-contact FH12A-12S-0.5SH(55).
- Provisional enclosure: 56.0 x 62.0 x 8.0 mm, with a rear carrier cavity.

Before mould/print release, measure a physical panel for connector contact
side, actual flex thickness, bend radius, panel rim thickness, and USB-C
protrusion. The data sheet does not provide mounting holes, so the enclosure
will use a front bezel, compliant foam gasket and non-load-bearing rear support
instead of clamps on the active glass.

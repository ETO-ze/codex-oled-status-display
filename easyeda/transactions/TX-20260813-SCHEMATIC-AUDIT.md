# CodexOLED LCD 2-inch — schematic audit, 2026-08-13

- Mode: read-only audit.
- Pinned project/page: `c36b1e0ff5d6245a41c16f5c4ea99915921ad6d070ffd0df063173970696a325` / `057b0b72be51c179`.
- Window after reconnect: `5a555dbe-271e-4b79-870c-7c1697805194`.
- ERC: a single strict call `sch_Drc.check(true,false,true)` returned bare `false`, without a finding list. Classified as `INDETERMINATE_API`; not rerun.

## Confirmed connectivity by live wire readback

- U1 GP3/GP4/GP5/GP6/GP7/GP8 are attached through explicit short stubs to `LCD_RST_N`, `LCD_DC`, `LCD_CS_N`, `LCD_SCK_RAW`, `LCD_MOSI_RAW`, and `LCD_BL_PWM` respectively.
- J1 pins 1..12 have assigned stubs for GND, CS, DC, SCK, MOSI, reset, NC-reserved pin 7, IOVCC, VCC, LEDA, LEDK, and GND. The mount tabs J1.13/J1.14 have no electrical connection by design.
- U2 connections are explicit: FB=`LCD_LED_K`, COMP=`BL_COMP`, GND/EP=`GND`, SW=`BL_SW`, CTRL=`LCD_BL_PWM`, VIN=`+3V3`.
- L1, D1, R5, C3, C4 and C5 match the intended TPS61165 boost topology.

## Release blockers

1. **FPC contact side — BLOCKER**: J1 is currently Hirose FH12-12S-0.5SH(55), a bottom-contact connector for 0.3-mm FPC. The supplied LCD drawing establishes 12 positions at 0.5-mm pitch but does not establish which FPC face carries the exposed contacts. Do not save, import into PCB, order fabrication, or manufacture before a photo/physical inspection confirms it. The safe evidence is the gold-pad face of the loose LCD flex.
2. **Carrier versus bare MCU — REVIEW REQUIRED**: U1 is currently a Waveshare RP2040-Zero module placeholder. Its library entry has no PCB footprint, so a compact fabricated PCB needs either a controlled custom castellated-pad footprint or a full bare-RP2040 + QSPI-flash + crystal + USB implementation. This is a design-scope choice, not an automatic substitution.
3. **Backlight validation — HIGH**: The LCD specifies four internal parallel white LEDs. TPS61165 sets total current to about 80mA with R5=2.49ohm, but uniformity and total current must be bench-checked on the actual panel before release.

## Recommendation

`REVIEW REQUIRED` before PCB placement. Keep the present schematic as unsaved staged work until the FPC contact face and the intended MCU integration form are confirmed.

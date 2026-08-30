# TX-20260817-BOARD2-SILKSCREEN

- Project: `CodexOLED LCD 2inch v0.1`
- Project UUID: `c36b1e0ff5d6245a41c16f5c4ea99915921ad6d070ffd0df063173970696a325`
- Document: `PCB2` / `2aa13d2fde5ffabb`
- Window: `20d8d039-993a-47f7-bff1-a13585712953`
- Scope: bottom reference-designator silkscreen only
- Allowed fields: `x`, `y`, `rotation`
- Snapshot: `design/snapshots/TX-20260817-BOARD2-SILKSCREEN-BEFORE.json`

## Applied layout

| Reference | Final X | Final Y | Rotation |
|---|---:|---:|---:|
| C1 | 560 | 800 | 180 |
| C4 | 560 | 650 | 180 |
| C16 | 560 | 720 | 180 |
| C2 | 1200 | 800 | 180 |
| C6 | 1200 | 720 | 180 |
| C13 | 1220 | 650 | 180 |
| U1 | 650 | 880 | 180 |
| R5 | 1120 | 870 | 180 |
| C12 | 730 | 1070 | 180 |
| Y1 | 850 | 1070 | 180 |
| C11 | 970 | 1070 | 180 |

## Verification

- Target reference-to-bottom/multilayer-pad collisions at 20 mil expanded clearance: `0`
- Target reference-to-reference collisions at 20 mil expanded clearance: `0`
- Reference style: all 43 references remain `25 mil` high / `3 mil` line width
- Baseline and final primitive counts: 43 components, 130 strings, 193 pads, 668 line segments, 69 vias, 4 pours
- DRC result after fresh full check: `All (0)`
- Save result: `true`
- Readback after save: all 11 changed strings retained final coordinates and unchanged non-placement properties

The visible `+3V3`, `GND`, `RUN`, and similar text inside pads is the EasyEDA editor's pad-net overlay and is not fabricated silkscreen.

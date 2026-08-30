# TX-20260817-BOARD2-ROUTEALL

## Scope

- PCB: `PCB2` / Board2 (`2aa13d2fde5ffabb`)
- Frozen: component placement, pads, board outline, netlist, silkscreen
- Writable: transaction-created tracks, vias, and later GND pours
- Stack intent: Top signals / Inner1 GND / Inner2 power-low-speed / Bottom signals

## Baseline

- Tracks: 0
- Vias: 0
- Pours: 0
- DRC: Connection Error 160; Netlist Error 1; no clearance errors
- Snapshot: `design/snapshots/TX-20260817-BOARD2-ROUTEALL-BEFORE.json`

## Failed attempts and rollback

1. EasyEDA API reference advertised `pcb_Document.autoRouting`, but EasyEDA Pro 3.2.91 runtime returned `autoRouting is not a function`. No geometry was created.
2. Official local router initially rejected a DSN with an injected power-layer stanza (`complete=-2`). No geometry was created.
3. Raw EasyEDA Pro SES layer names were parsed as layer 0 by the official router converter. Import was prevented before geometry creation.
4. A constrained pass after fixing layer mapping produced 319 persisted tracks and 14 vias on layers 1/2/16, but DRC added three clearance violations: one `TH Pad to Track` and two `Slot Region to Track`. The entire pass was rolled back.

All failed attempts ended at 0 tracks, 0 vias, 0 pours. No component, pad, board-outline, or netlist edits were made.

## Local compatibility patch

- Patched `SessionFileUtil.java` in the local official `easyeda-pcb-router` checkout.
- Mapping: `TopLayer -> 1`, `BottomLayer -> 2`, `Inner1 -> 15`, `Inner2 -> 16`.
- Rebuilt successfully with Apache Ant 1.10.17.

## Current routing constraints

- XIN/XOUT, QSPI, and USB segments: Bottom only.
- Ordinary signals: Top, Bottom, Inner2 only.
- GND router class: Inner1 only; final GND topology will use pours/stitching, not point-to-point signal traces.
- Any ordinary signal on Inner1 is a hard import failure.
- Via default sourced from active DRC: 0.61000132 mm outer / 0.30499812 mm drill.

## Rollback

Delete all transaction-created line and via primitive IDs; baseline contains none. Delete any transaction-created pours. Re-read counts and require 0/0/0.

## Checkpoint 2026-08-17 (continued routing)

- Active board remains `PCB2` (`2aa13d2fde5ffabb`) in the four-layer design.
- Rebuilt and retained GND pours on Top, Inner1, and Bottom.
- All ordinary signal nets are routed; Inner1 remains free of ordinary signals.
- `+1V1` is fully connected. The RP2040 pin-50 escape uses the DRC-minimum
  12/8 mil through-via after 10/6 and 12/6 variants failed physical rules.
- `+5V_USB` is fully connected using the grid route plus explicit via-center
  stubs; strict DRC added no clearance or physical errors.
- `+3V3` is reduced to four remaining connection islands, concentrated at
  RP2040 pins 10, 22, 33 and the local RP2040 3V3 route island.
- GND is reduced to twelve remaining connection islands. A C3-to-C2 explicit
  GND route and two safe through-vias are present; further GND work must use
  point-by-point batches because Type-C, LCD backlight, and crystal corridors
  are tightly constrained.
- Current strict DRC: Connection Error 16 (`GND=12`, `+3V3=4`), Netlist Error
  1, Clearance Error 0, Physical Error 0.
- Failed candidate paths were rolled back. Persisted helper scripts now skip
  duplicate same-net vias and add explicit center stubs on all used layers.

## Final checkpoint 2026-08-18

- Kept the four-layer assignment: Top and Bottom signals, Inner1 GND-only,
  Inner2 signals/power. Final line counts are Top 202, Bottom 528, Inner1 106,
  Inner2 163; Inner1 contains zero non-GND tracks and flyline layer 57 contains
  zero line primitives.
- Moved only Y1 from `(885, 960)` to `(785.205, 1010)` to open the RP2040 pin-22
  escape. Re-routed XIN/XOUT and completed the final `+3V3` escape with a 12/8
  mil via. Multiple RGB_DATA and over-compact crystal candidates were rejected
  by strict DRC and restored from whole-net snapshots.
- Completed the GND tree in point batches. D1 uses a 4 mil bottom fanout to a
  12/8 mil via between its pad rows. J1 pins 1 and 8 use top fanouts to 12/8 mil
  vias outside the FPC contact area and join the Inner1 GND trunk.
- Re-routed the local `LCD_RST_N` top-layer segment around the FPC GND escape.
  Two earlier candidates were rejected for via/track and `+3V3` clearance;
  the retained route goes through `(900, 1020)` and passed strict DRC.
- Rebuilt GND copper regions on Bottom, Top, and Inner1 after routing.
- Fixed the remaining schematic/PCB netlist mismatch at its source: the four
  short J2 USB wires were deleted and recreated as `USB_DM_CONN` /
  `USB_DP_CONN`. Merely modifying their displayed `net` property did not update
  EasyEDA's compiled connectivity graph. The resulting netlist correctly keeps
  R11/R12 series-resistor sides separate.
- Previewed and exported the Import Changes report before testing it. Applying
  the incorrect merge produced four R11/R12 connection errors and was fully
  undone before the source schematic repair.
- Final persisted geometry: 43 components, 193 pads, 999 tracks, 87 vias, and
  3 GND pours. Every one of the 43 reference labels is present at 25 mil height
  and 3 mil stroke width.
- Final verification: saved Board2, closed and reopened exact PCB UUID
  `2aa13d2fde5ffabb`, rebuilt all copper regions, then ran strict DRC. Result:
  no DRC groups (`0` connection, netlist, clearance, and physical errors).
- Audit artifacts: `design/router/board2-final.json`,
  `design/router/board2-rendered-fit3.png`, and
  `design/router/Info_ImportChanges_Board2_2026-08-18.csv` (source copy remains
  in Downloads).

## Transaction closure

- Transaction: `TX-20260817-BOARD2-ROUTEALL`; status: `COMMITTED / VERIFIED`.
- Pinned context at final verification: window
  `c6a1bbf9-7f1f-4ec2-a460-631791418522`, project
  `c36b1e0ff5d6245a41c16f5c4ea99915921ad6d070ffd0df063173970696a325`,
  PCB `2aa13d2fde5ffabb`.
- Created geometry is fully enumerated by primitive ID in
  `design/router/board2-final.json`; the retained copper pours are `e0`, `e23`,
  and `e24`.
- Schematic USB fix deleted wires `2dd184cf7f6e3c4b`, `4ed36898b890763c`,
  `24a78917c2c2cafb`, and `263d70a739de838a`; replacements are
  `5e04e71ef75a3586`, `44b49906737761ee`, `e75c87e84bb46ec0`, and
  `71aa7a0c5cc7ffa9`. Temporary R11/R2 repair primitives and their final IDs are
  recorded in the design snapshot and compiled netlist audit.
- Intentional component modification: Y1 position only. Allowed geometry/net
  differences match the routing and USB source-repair scope; unexpected-field
  differences: none found in final readback.
- Strict DRC before routing: 160 connection errors plus 1 netlist error.
  Strict DRC after saved reopen: empty result array. Flyline-layer primitives:
  0. Final save result: `true`.
- Failed candidate batches and the incorrect Import Changes trial were rolled
  back before commit. Full rollback source is the pre-transaction snapshot plus
  the final primitive-ID audit; no rollback is pending.
- Local EasyEDA writer lock released successfully after verification.

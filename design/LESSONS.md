# Design lessons

## 2026-08-15 — Compact-layout failure and corrective rules

Failure: the first 32 mm × 25 mm PCB draft compressed every component before clearance and mechanical checks. It produced overlap and routing failures.

Corrective rules:

1. Do not start routing or copper pours until connector, button, LED, LCD/FPC and component courtyards pass placement checks.
2. Move one functional cluster at a time, then run overlap and board-edge audits.
3. For a two-sided board, assign sides deliberately; the LCD-facing side is a mechanical keepout, not spare placement area.
4. Place high-speed support parts according to the actual MCU pin edge. U2 on the RP2040 right side was visually tidy but electrically wrong because the QSPI pins are on the lower-left edge.
5. Lock USB-C, FPC, buttons and LED as mechanical anchors before optimizing electrical clusters.
6. DRC 0 does not prove that no ratlines remain. Isolate the flyline layer and independently verify the connectivity graph.
7. Copper pours do not always clear EasyEDA's ratline display when created through the API. Explicitly connect GND, keep those connections on the GND-only inner layer, then rebuild the plane.
8. A completed autorouter pass is not automatically acceptable. Check critical-net length, via count, layer use and visual topology; undo the whole pass if it duplicates or lengthens existing routes.
9. Keep Inner1 free of ordinary signals so it remains a continuous return reference.
10. Treat FPC hold-down pads as mechanical and verify that no accidental electrical net is assigned.
11. Treat schematic functional frames as geometry: frames, components and wires must be pairwise non-overlapping and fully contained.
12. Enclosure release is a separate gate from PCB DRC and requires measured FPC, USB-C, button and component-height data.
13. EasyEDA may merge or split a newly created collinear same-net primitive; a returned primitive ID can subsequently resolve to nothing. Roll back risky routing trials from a whole-net geometry snapshot, not only from returned IDs.
14. For schematic connectivity repairs, changing a wire object's `net` property is not enough evidence that the compiled graph changed. Regenerate the manufacturing netlist; if the old net remains, delete and recreate the short wire with the intended net.
15. Always preview and export Import Changes before applying it. A visually plausible net rename can collapse the two sides of a series resistor and replace one netlist warning with real connection errors.

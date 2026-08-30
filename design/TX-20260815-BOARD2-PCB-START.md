# TX-20260815 Board2 PCB start

Status: OVERLAP_CORRECTED_PENDING_ROUTING

Scope authorised by user: retain Board2 only; begin a compact PCB layout.

Pre-write baseline:

- Project contains one board, `Board2`, with one schematic and one PCB.
- Board2 PCB and schematic each contain 43 placed-component primitives.
- Obsolete, unnetted PCB-only C18–C23 copies were removed before layout.
- Mechanical geometry remains provisional pending physical display, FPC bend, connector, and enclosure fit checks.

Layout target:

- 32.0 mm x 25.0 mm, 4-layer rigid PCB; 1.2 mm nominal thickness.
- LCD FPC J1 on the display edge with its contact orientation chosen for the display-front flex.
- USB-C J2 centered on the opposite board edge; it is the sole external data/download interface.
- L1 components and critical signals; L2 continuous ground; L3 power/low-speed; L4 low-speed.

Not a release record: routing, DRC, physical-fit verification, and enclosure production remain pending.

First saved placement:

- Four locked board-outline segments form the 32.0 mm x 25.0 mm rectangle.
- J1 is centered on the north edge and J2 is centered on the south edge.
- All 44 components are inside the PCB outline by pad extent; the PCB has been saved.
- The first DRC reported 81 top-layer clearance conflicts introduced by the overly dense draft placement, plus 159 expected unconnected-net reports because routing had not begun.
- Correction completed: ordinary R/C components were moved to a spaced bottom-side grid; top-side connectors, ICs and power parts were re-spaced. A subsequent PCB DRC reports **0 clearance errors**. The unconnected-net reports remain expected until routing is completed.
- Schematic correction completed: all component symbols are inside at least one red functional frame, and an expanded-pin-box overlap audit reports **0 overlaps**. Moved-pin wire endpoints were translated with each component move to preserve the existing wire geometry.
- Second correction completed: the four red schematic functional frames are pairwise non-overlapping; U7 (the tall SWD header) was deleted from both documents. J1 is verified as the FH12A-12S-0.5 mm 12-contact FPC footprint. Its two mechanical pads (13 and 14) are unnetted. All 43 PCB reference strings use 25 mil height and 3 mil line width. The clearance DRC has no clearance-type violations; Connection and Netlist errors remain until routing is complete.
- Electrical release blocker discovered during final interface review: the inherited schematic has no net labels or power-port primitives, and the existing PCB netlist assigns Type-C GND/shell pads and CC pull-down return pads to `+3V3`. Do not route, manufacture, or claim USB functionality until the power/ground and USB-C schematic blocks are rebuilt and the PCB is re-synchronized.
- Repair in progress (2026-08-16): pin-level reconstruction has established named GND, +5V_USB, +3V3, +1V1, USB_DP/USB_DM, CC1/CC2, QSPI and display-interface flags at their source pins. The Type-C GND contacts and shell, both CC pull-down return pads, USB ESD ground, FPC pins 1/8, and RP2040 ground pad are now explicitly `GND` on the PCB; Type-C VBUS remains `+5V_USB`. All nine RP2040 thermal vias are being rebuilt as `GND` to remove their old +3V3 association. Full netlist synchronization, routing, and final DRC remain open gates.

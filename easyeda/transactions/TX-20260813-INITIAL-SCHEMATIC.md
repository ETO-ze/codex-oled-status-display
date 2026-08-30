# EasyEDA transaction report

- Transaction ID: `TX-20260813-INITIAL-SCHEMATIC`
- Status: `APPLIED_AND_VERIFIED_NOT_SAVED`
- Bridge: `http://127.0.0.1:49620`
- Window ID: `8d1d8b3e-512b-41c8-ab01-43dce352f41a`
- Project: `CodexOLED LCD 2inch v0.1`
- Project UUID: `c36b1e0ff5d6245a41c16f5c4ea99915921ad6d070ffd0df063173970696a325`
- Board UUID: `bcd2a0a4b07031e5`
- Schematic UUID: `2603d93bb9aeb6df`
- Page UUID: `057b0b72be51c179`
- Document type: `1` (schematic page)
- Scope: place the three anchor components `U1` (RP2040-Zero), `J1` (12P 0.5 mm FPC connector), and `U2` (TPS61165 backlight boost/current regulator) on the empty P1 page. No wires, netlist mutation, save, or deletion in this batch.
- Expected side effects: three newly created schematic component primitives only.
- Verification: re-read exact primitive IDs, symbols/footprints, locations and all pin maps; retain IDs for inverse deletion.
- Rollback: delete only the three created primitive IDs before saving.
- Created primitive IDs: `078a25bd235739b2` (RP2040-Zero), `535fc1e6f3a65457` (FH12-12S-0.5SH(55)), `c2d7eeaa64c2babe` (TPS61165DRVT).
- Verification: all three primitives were re-read with the expected manufacturer identity, BOM/PCB inclusion and pin maps. No pre-existing user primitive was modified or deleted.
- Save result: not attempted.

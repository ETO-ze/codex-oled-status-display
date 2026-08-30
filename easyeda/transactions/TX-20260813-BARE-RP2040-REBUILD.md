# EasyEDA transaction report

- Transaction ID: `TX-20260813-BARE-RP2040-REBUILD`
- Status: `IN_PROGRESS`
- User-authorized scope: replace the RP2040-Zero module with a bare RP2040 system and replace the 12P FPC connector with an upper-contact connector, after the user confirmed that the LCD FPC gold fingers face the display front.
- Pinned source context: bridge port `49620`, window `5a555dbe-271e-4b79-870c-7c1697805194`, project `c36b1e0ff5d6245a41c16f5c4ea99915921ad6d070ffd0df063173970696a325`, schematic `2603d93bb9aeb6df`, page `057b0b72be51c179`.
- Full source snapshot: `easyeda/snapshots/pre_bare_rp2040_20260813_bridge.json`.
- Rebuild safety boundary: copy source page before structural edits; preserve original P1. New page is the only write target until review and verification complete.
- Added on rebuild page `P1_1`: RP2040 QFN56 (`C2961140`), W25Q16JVUXIQ 2 MB QSPI flash (`C2843335`), 12 MHz crystal (`C9002`), USB-C (`C165948`) with CC pull-downs and USBLC6-2SC6 ESD, TPAP2112K-3.3 LDO (`C3021085`), power/clock/flash passives, BOOT and RUN switches, and J1=FH12A-12S-0.5SH(55) upper-contact 12P/0.5 mm FPC.
- Added RGB replacement: one WS2812B-V7 5050 LED (`C55109525`) on USB 5 V, locally decoupled and driven from RP2040 GPIO9 through a 5 V 74AHCT1G17 level buffer (`C554578`) and a 330 ohm series resistor. This replaces the earlier three-LED concept.
- In-progress electrical checks: bare RP2040 power/clock/flash/USB/FPC connections are being completed before retiring the copied legacy RP2040-Zero and lower-contact FPC primitives.
- Structural replacement applied on `P1_1`: the legacy RP2040-Zero (`078a25bd235739b2`) and lower-contact FPC (`535fc1e6f3a65457`) plus their captured stubs were removed only from the copied page. Original `P1` and the pre-change JSON snapshot remain rollback sources.
- Verification: exact target project/page remained pinned. Independent primitive enumeration reports both legacy IDs absent from `P1_1`. EasyEDA ERC returned only boolean `false` with no diagnostics, so it is recorded as `INDETERMINATE_API`, not a pass/fail verdict.
- Open release items: visual schematic cleanup and complete netlist/ERC evidence; import into PCB, place/route under the revised 36 x 28 mm four-layer constraints; mechanical/enclosure fit check; explicit user approval to save.
- PCB handoff attempt: created isolated `Board2` / `PCB2` and copied the verified page into its own schematic. `PCB_Document.importChanges()` returned `true` twice but PCB primitive enumeration remained empty. The likely cause is that EasyEDA imports the last saved schematic state, while this transaction is intentionally unsaved. No PCB placement or routing was applied.
- Not yet authorized/attempted: saving, PCB import, PCB placement/routing, manufacturing data, or enclosure production.

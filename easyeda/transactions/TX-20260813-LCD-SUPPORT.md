# EasyEDA transaction report

- Transaction ID: `TX-20260813-LCD-SUPPORT`
- Status: `APPLIED_AND_VERIFIED_NOT_SAVED`
- Pinned context: window `8d1d8b3e-512b-41c8-ab01-43dce352f41a`, project `c36b1e0ff5d6245a41c16f5c4ea99915921ad6d070ffd0df063173970696a325`, page `057b0b72be51c179`.
- Scope: create R1/R2 22-ohm SPI series resistors, R3/R4 10-kohm pull-ups, and C1 100-nF/C2 4.7-uF LCD logic decoupling. No wire, no netlist mutation, no deletion and no save.
- Verification: full component and pin readback; rollback is deletion of exactly the created IDs before save.
- Created primitive IDs: `acdcb877c00bc123`, `b42ccc573d3233d9` (22-ohm resistors); `5af5d9e536b3ebb6`, `c16f5db3bb4efc35` (10-kohm resistors); `dcc63fcfc362e001` (100-nF capacitor); `74acd38f84f05b92` (4.7-uF capacitor).
- Verification: all six primitives were re-read with expected part values and pin geometry. No wire or existing primitive was modified or deleted.
- Save result: not attempted.

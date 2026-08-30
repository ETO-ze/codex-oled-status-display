# EasyEDA transaction report

- Transaction ID: `TX-20260813-BACKLIGHT-STAGE`
- Status: `APPLIED_AND_VERIFIED_NOT_SAVED`
- Pinned context: window `8d1d8b3e-512b-41c8-ab01-43dce352f41a`, project `c36b1e0ff5d6245a41c16f5c4ea99915921ad6d070ffd0df063173970696a325`, page `057b0b72be51c179`.
- Scope: six new components only; no deletion, modification, PCB import, routing, or save.
- New components: L1=`GCNR4018E-100M01` 10uH/1.3A (`C439335`); D1=`MBR0540` 40V/500mA (`C232833`); R5=`GR0603F2R49T5G00` 2.49ohm/1% (`C49654761`); C3=4.7uF/6.3V X5R (`C71631`); C4=220nF/25V X7R (`C21120`); C5=1uF/50V X5R (`C15849`). U2 is already present as TPS61165DRVT.
- Intended topology: +3V3 -> L1 -> SW; SW -> D1 anode; D1 cathode -> `LCD_LEDA`; `LCD_LED_K` -> FB; R5 from FB to GND; C3 VIN-GND; C4 COMP-GND; C5 LEDA-GND; CTRL is `LCD_BL_PWM`.
- Expected current: about 80mA total at R5=2.49ohm, based on the TPS61165 200mV reference. The LCD exposes internally-parallel LEDs, so bench validation of backlight current and uniformity is a release gate.
- Rollback: delete only the returned IDs from this transaction before saving.
- Created component IDs: L1=`fcef8d155511a7bd`; D1=`1c566f9cbd9463de`; R5=`6ec85230a09b5bf6`; C3=`00cd1685789ed1df`; C4=`de2621df95d300c6`; C5=`7a3a1c36c238ec7f`.
- Created wire IDs: `ffcddbebd6688d30`, `e7b21fa439863ffd`, `9b46068a2b91dbf3`, `a188dcbf9cfac0f9`, `3197b208f37718f4`, `634ef14c2a7e8843`, `d762a06d7db18d3b`, `5327b447f81717bc`, `41efc1c32e2ef91a`, `3bfb9a0586f4b4d4`, `4d9ddba8609ac984`, `34ef2ba49658c2c2`, `d2471e25c17a0c9d`, `73d3574fdc898bf3`, `6d7cf568127ea52e`, `442eecb9ac95409e`, `d34992bbaeb1b779`, `9765208f5f723d91`, `bf534c4a3baa7de8`.
- Window reconnect: original pinned window `8d1d8b3e-512b-41c8-ab01-43dce352f41a` disconnected before the final designator batch. The same project/page was independently revalidated in replacement window `5a555dbe-271e-4b79-870c-7c1697805194`; the guardian lock was released and reacquired for that exact page before resuming.
- Component designators verified after full-payload modifications: U1/J1/U2, R1-R5, C1-C5, L1 and D1. Full readback found no unintended change in coordinates, rotation, mirror, BOM/PCB flags, supplier, manufacturer, or properties.
- One strict ERC run returned only `false` without findings. Per the bridge compatibility policy this is `INDETERMINATE_API`, not a component-level failure; no repeat run was made.

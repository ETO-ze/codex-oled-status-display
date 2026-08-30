# EasyEDA transaction report

- Transaction ID: `TX-20260813-LCD-NETLIST`
- Status: `APPLIED_AND_VERIFIED_NOT_SAVED`
- Pinned context: window `8d1d8b3e-512b-41c8-ab01-43dce352f41a`, project `c36b1e0ff5d6245a41c16f5c4ea99915921ad6d070ffd0df063173970696a325`, page `057b0b72be51c179`.
- Scope: create explicit-net short wire stubs only for U1, J1, R1-R4 and C1-C2.
- Net mapping: GP3/RST/J1.6=`LCD_RST_N`; GP4/J1.3=`LCD_DC`; GP5/R3.1/J1.2=`LCD_CS_N`; GP6/R2.1=`LCD_SCK_RAW`; R2.2/J1.4=`LCD_SCK`; GP7/R1.1=`LCD_MOSI_RAW`; R1.2/J1.5=`LCD_MOSI`; GP8=`LCD_BL_PWM`; U1.3V3/R3.2/R4.2/C1.1/C2.1/J1.8/J1.9=`+3V3`; U1.GND/C1.2/C2.2/J1.1/J1.12=`GND`; J1.10=`LCD_LEDA`; J1.11=`LCD_LED_K`.
- Excluded from this batch: J1.7 (NC), TPS61165 power stage and save.
- Batch size: <=10 creates per bridge call.
- Verification: enumerate and read every created wire; then read endpoint pin network evidence.
- Rollback: delete only wire IDs listed by this transaction before saving.
- Created wire IDs: `53eaba5fda29e2d4`, `44bf78d8e9e11fd7`, `7fd8e5dd1d902b52`, `ba71a044642b556a`, `9bf8d3e07751fbd1`, `4f1d23bf8c40e9ba`, `494013ed5d41c5c1`, `86bf94a2bb8b120f`, `f730d10090dba8db`, `51a4e638afb32735`, `f84a75c8893ff483`, `5c632c271a3f997f`, `aca8c4a6a38a5f7b`, `fd67b36ae8ed3d65`, `f3fb44b2c4db971d`, `c15e26e4dc37ed65`, `240d60d097de2370`, `5aaa5b4bcdfb5926`, `903ec08ab8320634`, `1f7ab1625cfb89e0`, `2041d62614772f7f`, `47583225e3143617`, `0961d65fb0dbf6dd`, `b645e88ef55a1b39`, `8abf0fd8a9f77219`, `c9b61b30c39783ef`, `a7dd2b53dc89febc`, `469fab9106c5b636`, `868686f17b551b89`, `a9c7d7f68b925c0d`, `5177fc045818506d`.

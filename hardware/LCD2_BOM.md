# CodexOLED HS20HS072RX provisional BOM, v0.2

| Ref | Qty | Part | Suggested selection / note |
|---|---:|---|---|
| U1 | 1 | RP2040, QFN-56 | LCSC `C2961140`; bare MCU directly on carrier PCB |
| U2 | 1 | W25Q16JVUXIQ, 16 Mbit QSPI flash | LCSC `C2843335`; external boot flash |
| Y1 | 1 | 12 MHz 3225 crystal | LCSC `C9002`; 20 pF load |
| U3 | 1 | TPAP2112K-3.3TRG1 | LCSC `C3021085`; 600 mA USB-5V-to-3.3V LDO |
| J2 | 1 | TYPE-C-31-M-12 | LCSC `C165948`; USB-C receptacle |
| D1 | 1 | USBLC6-2SC6 | LCSC `C2687116`; USB ESD protection |
| LCD1 | 1 | HS20HS072RX | 2-inch, 240x320 ST7789T3 bare TFT |
| J1 | 1 | 12P, 0.5 mm upper-contact ZIF FPC connector | FH12A-12S-0.5SH(55), LCSC `C596811`; contacts face display front |
| U2/Q1 | 1 | 80 mA dimmable LED current sink | Selected only after dropout/PWM data-sheet check; required for LCD backlight |
| R1-R2 | 2 | 22 ohm, 0603 | `LCD_SCK`, `LCD_MOSI` series termination |
| R3-R4 | 2 | 10 kohm, 0603 | `LCD_CS_N`, `LCD_RST_N` pull-ups |
| R5-R7 | 3 | 0 ohm or 22 ohm, 0603 DNP | Optional CS/DC/RST tuning links |
| C1 | 1 | 100 nF, 16 V, X7R, 0603 | LCD local logic decoupling, e.g. LCSC `C14663` |
| C2 | 1 | 4.7 uF or 10 uF, >=6.3 V, X5R/X7R | LCD local bulk capacitance |
| C3 | 1 | Driver input capacitor | Per selected LED current-sink data sheet |
| R8/R9 | 2 | Driver programming/dimming parts | Per selected LED current-sink data sheet |
| U5 | 1 | WS2812B-V7, 5050 RGB LED | LCSC `C55109525`; replaces original 3 LEDs |
| U4 | 1 | 74AHCT1G17 5 V buffer | LCSC `C554578`; makes RP2040 3.3 V RGB data robust at WS2812B 5 V supply |
| R* / C* | 1 + 1 | 330 ohm series + 1 uF local bulk | data damping and WS2812B 5 V local decoupling |

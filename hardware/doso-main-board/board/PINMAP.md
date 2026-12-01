# Doso main board: ESP32-S3-MINI-1-N8 pin map

Second pin plan, 2026-12-01. The source is the `GPIO` table in `generators/design.py`; this file explains it
so the firmware board config can follow. Firmware has not been changed yet.

The module sits at the left edge with its antenna pointing left. Its three pad rows face up, right and down.
Each signal uses the row that faces its destination, and within a row the order follows where the tracks end
up, so a bundle can fan out without tracks crossing.

| Signal | GPIO | Was | Module side | Why this pin |
|---|---|---|---|---|
| BAT_SENSE | 1 | 1 | upper row | Analog input, must be ADC1 (GPIO1 to 10). Destination is the highest on the board, so it takes the left-most pad. |
| I2C_SDA | 2 | 8 | upper row | Screen plug at the right edge; pull-up sits above the module. |
| I2C_SCL | 4 | 9 | upper row | As SDA, next lane down. |
| CHG_STAT | 5 | 2 | upper row | Charger /CHG on the right; open drain with a 10k pull-up. |
| USB_PGOOD | 6 | 39 | upper row | Charger /PGOOD, next charger pin along. |
| CHG_EN1 | 7 | 41 | upper row | Charger EN1; default level set by R6/R42 while the pin floats. |
| CHG_EN2 | 8 | 42 | upper row | Charger EN2; pulled low by R43 while the pin floats. |
| OLED_RST | 9 | 40 | upper row | Lowest pin of the screen plug, passes below the charger lanes. |
| BOOST_EN | 10 | 38 | upper row | Load switch above the driver; 100k pull-down keeps 12 V off at reset. |
| DIR | 11 | 14 | upper row | Driver, left side, upper pin. |
| STEP | 12 | 13 | right column | Driver, left side, lower pin. |
| DRV_UART_TX | 13 | 17 | right column | Ends at the 1k resistor beside the module. |
| DRV_UART_RX | 14 | 18 | right column | Driver PDN_UART, bottom side. |
| DRV_DIAG | 15 | 21 | right column | Driver DIAG, bottom side. |
| DRV_EN | 16 | 16 | right column | Driver ENN on its far side; 10k pull-up keeps the motor off at reset. |
| ENC_A | 17 | 10 | right column | Knob, to the right. RTC pin. |
| ENC_B | 18 | 11 | right column | Knob. RTC pin. |
| USB_DM | 19 | 19 | right column | Fixed by the chip (native USB). |
| USB_DP | 20 | 20 | right column | Fixed by the chip (native USB). |
| ENC_SW | 21 | 12 | right column | Knob push. RTC pin, so it can wake the board from deep sleep. |
| SCALE_DOUT | 38 | 4 | lower row | Load cell ADC, reached along the bottom of the board. |
| SCALE_SCLK | 39 | 5 | lower row | As DOUT, next lane. |
| SCALE_PDWN | 40 | 7 | lower row | 10k pull-down holds the ADC in power-down at reset. |
| SCALE_SPEED | 41 | 6 | lower row | High = 80 SPS, low = 10 SPS. |
| SCALE_A0 | 42 | 15 | lower row | ADC input select, on the far side of the ADC. |
| BOOT | 0 | 0 | upper row | Strapping pin, test pads only. |

Not used: GPIO3, 45, 46 (strapping), 43 and 44 (UART0, kept free for logs and flashing), 26, 33 to 37, 47, 48.

Notes for firmware:
- GPIO39 to 42 are the JTAG pins. They are ordinary GPIO unless JTAG is moved to the pads by eFuse or by
  strapping GPIO3, which this board leaves open (debugging goes over USB).
- Every ADC1 pin (GPIO1 to 10) is taken, so USB-C CC sensing is still not fitted.
- Drive STEP, DIR, DRV_EN and the driver UART low before dropping BOOST_EN (see RISKS in design.py).

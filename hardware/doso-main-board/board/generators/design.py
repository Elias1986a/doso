"""Doso main board v1: single source of truth (DRAFT: schematic generated, no board layout yet).

Follows the layout of PUSH/hardware/pushtype-button/board/generators/design.py.
Status 2026-12-01: nets are listed by pin function name; PINS maps each name to its pin number and
VALUES holds strap and passive values. Both were read from the manufacturers' datasheets on
2026-12-01 (document ids in SOURCES). Entries marked CALC are computed from a datasheet formula;
entries marked OPEN could not be read and must not be guessed.
COMPONENTS (bottom of this file) is the explicit netlist; gen_lib.py and gen_sch.py build the KiCad
library and schematic from it (run build_sch.sh).
Coordinates: millimetres, seen from the FRONT of the board (screen side), origin bottom-left.
"""

# 80 x 90 since 2026-12-01 (was 80 x 72): at 72 mm the rear could hold the parts but not their routing.
# The extra 18 mm is all in the band between the bottom-edge connectors and the battery holder; the holder
# and the top mounting holes moved up with the top edge, everything measured from the bottom stayed put.
# Two stackups are kept, both with through vias only; `layers` picks one (DOSO_LAYERS=4 or 6 overrides it
# for one build, see build_pcb.sh):
#   6: F signal / In1 GND plane / In2 signal / In3 signal / In4 +3V3 plane / B signal and parts
#   4: F signal / In1 GND plane / In2 mixed (mixed_in2: signal tracks, +3V3 poured into what is left) / B
# PCBWay instant quote 2026-12-01, 5 bare boards 80 x 90 mm: 32.20 USD on 4 layers, 172.11 USD on 6.
import os as _os
BOARD = dict(w=80.0, h=90.0, thickness=1.6, layers=int(_os.environ.get('DOSO_LAYERS', 4)), mixed_in2=True,
             holes=[(3.5, 3.5), (76.5, 3.5), (3.5, 86.5), (76.5, 86.5)], hole_d=3.2)

# Decisions by Kingpin, 2026-11-30
DECISIONS = dict(
    assembly='PCBWay turnkey, bare chips, nothing to solder',
    motors=1, power_button='press-and-hold on the knob (deep sleep, wake on ENC_SW)',
    battery='18650 in a holder on the rear',
    screen='Waveshare 2.42in OLED, SSD1309, 128x64, 7-pin cable; 4-wire SPI, the mode the module ships in '
           '(2026-12-01: I2C would need two resistors moved on the module with a soldering iron)',
    motor='StepperOnline 17HS08-1004S, NEMA 17, 20 mm long, 1.0 A per phase (Kingpin 2026-12-01); bought outside',
    load_cell='SparkFun SEN-14728 (TAL221, 500 g mini straight bar); 500 g confirmed by Kingpin 2026-12-01 ("500 it is"); bought through the BOM',
    scale='load cell in the base under the jar; two inputs on the board',
)

# ESP32-S3-MINI-1 GPIO plan (second plan, 2026-12-01). Avoids strapping pins 0, 3, 45, 46, USB pins 19, 20
# and UART0 (43, 44). Each signal leaves the module on the side that faces its destination, in an order that
# lets a bundle fan out without crossing; the reasons per pin are in ../PINMAP.md. Module as placed (FIXED):
#   upper row (GPIO1 to 11, pads face up):       far right-hand parts, highest destination on the left-most pad
#   right column, upper (GPIO12 to 18):          driver above right, then the knob
#   right column, lower (GPIO21, 26, 47, 33, 34, 48): knob push on 21, the rest unused
#   lower row (GPIO35 to 42, pads face down):    load cell ADC along the bottom of the board; 35 to 37 unused
GPIO = {
    'BAT_SENSE': 1,    # ADC1, battery through a 2:1 divider
    'OLED_MOSI': 2, 'OLED_SCK': 4,   # screen, 4-wire SPI (were I2C_SDA / I2C_SCL; same pins, same tracks)
    'CHG_STAT': 5,     # charger /CHG, open drain, pull-up to 3V3
    'USB_PGOOD': 6,    # charger /PGOOD: USB power present
    'CHG_EN1': 7, 'CHG_EN2': 8,   # charger input-current select (BQ24074 Table 7-2); not strapping pins
    'OLED_RST': 9,
    'OLED_DC': 47,     # screen data/command select; spare pin on the right column, not a strapping pin
    'BOOST_EN': 10,    # 12 V motor supply on only while dosing; pull-down keeps it off at reset
    'DIR': 11, 'STEP': 12, 'DRV_UART_TX': 13, 'DRV_UART_RX': 14, 'DRV_DIAG': 15,
    'DRV_EN': 16,      # 10k pull-up at the driver: motor off while the pin floats at reset
    'ENC_A': 17, 'ENC_B': 18, 'ENC_SW': 21,   # all three are RTC pins; ENC_SW wakes the board from deep sleep
    'USB_DM': 19, 'USB_DP': 20,
    'SCALE_DOUT': 38, 'SCALE_SCLK': 39, 'SCALE_PDWN': 40, 'SCALE_SPEED': 41, 'SCALE_A0': 42,
    # CC1/CC2 sensing is NOT fitted: every ADC1 pin (GPIO1-10) is in use and GPIO3 is a strapping pin.
}

# Main parts. stock = Octopart snapshot 2026-11-30 (re-check on the distributor's page before ordering).
PARTS = [
    dict(ref='U1', mpn='ESP32-S3-MINI-1-N8', mfr='Espressif', role='controller, Wi-Fi/BLE, native USB', stock='Digi-Key 9047'),
    dict(ref='U2', mpn='TMC2209-LA-T', mfr='Analog Devices', role='stepper driver, STEP/DIR + UART', stock='Mouser 8094; Digi-Key 3998 (TMC2209-LA tray)'),
    dict(ref='U3', mpn='ADS1232IPWR', mfr='Texas Instruments', role='24-bit load cell ADC, 2 inputs, 10/80 SPS', stock='Mouser 4796; Digi-Key 2771'),
    dict(ref='U4', mpn='BQ24074RGTR', mfr='Texas Instruments', role='Li-ion charger with power path', stock='Mouser 5649; Digi-Key 3297'),
    dict(ref='U5', mpn='TPS55340RTER', mfr='Texas Instruments', role='12 V boost for the motor', stock='Mouser 12440; Digi-Key 4711'),
    dict(ref='U6', mpn='TPS63802DLAR', mfr='Texas Instruments', role='3.3 V buck-boost', stock='Digi-Key 19156; Mouser 831'),
    dict(ref='U7', mpn='LP5907MFX-3.0/NOPB', mfr='Texas Instruments', role='quiet 3.0 V for the ADC and load cell', stock='Digi-Key 23663; Mouser 4335'),
    dict(ref='U8', mpn='USBLC6-2SC6', mfr='STMicroelectronics', role='USB ESD protection', stock='2026-12-01: Newark 68479, Avnet 57873 (ST original); no Digi-Key/Mouser row on Octopart'),
    dict(ref='BT1', mpn='1043', mfr='Keystone', role='18650 holder, through-hole', stock='2026-12-01: Mouser 14,708 (1043P polarized: 18,723); Arrow 5100, Newark 3375'),
    dict(ref='J1', mpn='USB4105-GF-A-120 (orientation TBD with housing)', mfr='GCT', role='power, charge, flash', stock='2026-12-01: Mouser 75973'),
    dict(ref='J2', mpn='B4B-XH-A', mfr='JST', role='motor', stock='Digi-Key 75705'),
    dict(ref='J3', mpn='B4B-PH-K-S', mfr='JST', role='load cell 1 (jar)', stock='Digi-Key 53524'),
    dict(ref='J4', mpn='B4B-PH-K-S', mfr='JST', role='load cell 2 (optional)', stock='Digi-Key 53524'),
    dict(ref='J5', mpn='53047-0710', mfr='Molex', role='screen cable, 1.25 mm 7-pin', stock='2026-12-01: Avnet 15348, Newark 10510; no Digi-Key/Mouser row on Octopart'),
    dict(ref='J6', mpn='B5B-PH-K-S', mfr='JST', role='spare internal USB plug for a rear USB-C socket (Kingpin 2026-11-30): VBUS, D-, D+, GND, spare', stock='not checked; same family as J3'),
    dict(ref='SW1', mpn='PEC11R-4215F-S0024', mfr='Bourns', role='knob with push', stock='2026-12-01: Newark 2531, Avnet 891; no Digi-Key/Mouser row on Octopart'),
]

# Nets by pin function. 'U3.AINP1' means the pin of U3 that the datasheet names AINP1.
NETS = {
    # power path
    'VBUS':   ['J1.VBUS', 'U8.VBUS', 'U4.IN', 'F1 polyfuse in series', 'TVS to GND'],
    'CC1':    ['J1.CC1', '5.1k to GND'], 'CC2': ['J1.CC2', '5.1k to GND'],
    'VBAT':   ['BT1.+ through the reverse-cell switch Q2', 'U4.BAT', 'DW01A supply', 'BAT_SENSE divider top'],
    'VSYS':   ['U4.OUT', 'U6.VIN', 'load switch Q4 to the boost input (VBOOST_IN: U5.VIN, U5.EN, L2)'],
    '+3V3':   ['U6.VOUT', 'U1.3V3', 'U2.VCC_IO', 'U3.DVDD', 'U7.IN', 'J5.VCC', 'pull-ups'],
    '+3V0A':  ['U7.OUT', 'U3.AVDD', 'U3.REFP', 'J3.E+', 'J4.E+'],
    '+12V':   ['U5 output via inductor + Schottky', 'U2.VS', '100uF + 100nF at U2'],
    'GND':    ['everything; analog return joined to the plane under U3 only'],
    # charger straps (values from the BQ24074 datasheet tables)
    'CHG_STAT':  ['U4./CHG', 'U1.GPIO5', 'LED'], 'USB_PGOOD': ['U4./PGOOD', 'U1.GPIO6', 'LED'],
    # USB data
    'USB_DP': ['J1.DP1', 'J1.DP2', 'U8', 'U1.GPIO20'], 'USB_DM': ['J1.DN1', 'J1.DN2', 'U8', 'U1.GPIO19'],
    # motor
    'STEP': ['U1.GPIO12', 'U2.STEP'], 'DIR': ['U1.GPIO11', 'U2.DIR'],
    'DRV_EN': ['U1.GPIO16', 'U2.ENN', '10k pull-up: motor off at boot'],
    'DRV_UART': ['U2.PDN_UART', 'U1.GPIO14 direct', 'U1.GPIO13 through 1k'],
    'DRV_DIAG': ['U2.DIAG', 'U1.GPIO15'],
    'BOOST_EN': ['U1.GPIO10', 'load switch Q5/Q4', 'pull-down: 12 V off at boot and in sleep'],
    'MOT_A1': ['U2.OA1', 'J2.1'], 'MOT_A2': ['U2.OA2', 'J2.2'], 'MOT_B1': ['U2.OB1', 'J2.3'], 'MOT_B2': ['U2.OB2', 'J2.4'],
    # scale
    'SCALE_DOUT': ['U3.DRDY/DOUT', 'U1.GPIO38'], 'SCALE_SCLK': ['U3.SCLK', 'U1.GPIO39'],
    'SCALE_SPEED': ['U3.SPEED', 'U1.GPIO41'], 'SCALE_PDWN': ['U3.PDWN', 'U1.GPIO40'], 'SCALE_A0': ['U3.A0', 'U1.GPIO42'],
    'LC1_P': ['J3.A+', 'RC filter', 'U3.AINP1'], 'LC1_N': ['J3.A-', 'RC filter', 'U3.AINN1'],
    'LC2_P': ['J4.A+', 'RC filter', 'U3.AINP2'], 'LC2_N': ['J4.A-', 'RC filter', 'U3.AINN2'],
    # screen and knob
    'OLED_MOSI': ['U1.GPIO2', 'J5.DIN', '4.7k pull-up footprint, not fitted'], 'OLED_SCK': ['U1.GPIO4', 'J5.CLK', '4.7k pull-up footprint, not fitted'],
    'OLED_DC': ['U1.GPIO47', 'J5.DC'],
    'OLED_RST': ['U1.GPIO9', 'J5.RST'],
    'ENC_A': ['SW1.A', 'U1.GPIO17', 'RC'], 'ENC_B': ['SW1.B', 'U1.GPIO18', 'RC'], 'ENC_SW': ['SW1.SW', 'U1.GPIO21', 'RC'],
    'BAT_SENSE': ['divider mid', 'U1.GPIO1', '100nF'],
    'EN': ['U1.EN', '10k pull-up', '1uF', 'reset pads'], 'BOOT': ['U1.GPIO0', 'boot pads'],
}

SOURCES = dict(
    U1='Espressif ESP32-S3-MINI-1/1U datasheet v1.7, Table 3-1 and Table 4-1',
    U2='Analog Devices TMC2209 datasheet rev 1.09, sections 2.2, 3.1, 4 (chapters 8, 19-21 NOT read)',
    U3='TI ADS1232 SBAS350H, Table 4-1, 7-1, 7-3, 7-6, sections 7.4.5, 8.3.1',
    U4='TI BQ2407x SLUS810N, Table 7-1, 7-2, section 8.5 (sections 9-10 NOT read)',
    U5='TI TPS55340 SLVSBD4E, Table 5-1, sections 6.5, 8.2.1',
    U6='TI TPS63802 SLVSEU9D, Table 7-1, 10-1 to 10-5',
    U7='TI LP5907 SNVS798Q, Table 4-2, section 5.6',
)

# Pin name -> pin number, per package.
PINS = {
    # ESP32-S3-MINI-1: GPIOn -> module pin. GND = 1, 2, 42, 43, 46-65. 3V3 = 3. EN = 45.
    'U1': {'3V3': 3, 'EN': 45, 'GPIO0': 4, 'GPIO1': 5, 'GPIO2': 6, 'GPIO3': 7, 'GPIO4': 8, 'GPIO5': 9,
           'GPIO6': 10, 'GPIO7': 11, 'GPIO8': 12, 'GPIO9': 13, 'GPIO10': 14, 'GPIO11': 15, 'GPIO12': 16,
           'GPIO13': 17, 'GPIO14': 18, 'GPIO15': 19, 'GPIO16': 20, 'GPIO17': 21, 'GPIO18': 22,
           'GPIO19': 23, 'GPIO20': 24, 'GPIO21': 25, 'GPIO26': 26, 'GPIO47': 27, 'GPIO33': 28,
           'GPIO34': 29, 'GPIO48': 30, 'GPIO35': 31, 'GPIO36': 32, 'GPIO37': 33, 'GPIO38': 34,
           'GPIO39': 35, 'GPIO40': 36, 'GPIO41': 37, 'GPIO42': 38, 'GPIO43/TXD0': 39, 'GPIO44/RXD0': 40,
           'GPIO45': 41, 'GPIO46': 44, 'GND': [1, 2, 42, 43] + list(range(46, 66))},
    # TMC2209-LA, QFN28 5x5. Exposed pad = GND.
    'U2': {'OB2': 1, 'ENN': 2, 'GND': [3, 18], 'CPO': 4, 'CPI': 5, 'VCP': 6, 'SPREAD': 7, '5VOUT': 8,
           'MS1_AD0': 9, 'MS2_AD1': 10, 'DIAG': 11, 'INDEX': 12, 'CLK': 13, 'PDN_UART': 14, 'VCC_IO': 15,
           'STEP': 16, 'VREF': 17, 'DIR': 19, 'STDBY': 20, 'OA2': 21, 'VS': [22, 28], 'BRA': 23,
           'OA1': 24, 'NC': 25, 'OB1': 26, 'BRB': 27, 'EP': 'GND'},
    # ADS1232IPW, TSSOP-24.
    'U3': {'DVDD': 1, 'DGND': [2, 5, 6], 'CLKIN': 3, 'XTAL2': 4, 'TEMP': 7, 'A0': 8, 'CAP_A': 9, 'CAP_B': 10,
           'AINP1': 11, 'AINN1': 12, 'AINN2': 13, 'AINP2': 14, 'REFN': 15, 'REFP': 16, 'AGND': 17,
           'AVDD': 18, 'GAIN0': 19, 'GAIN1': 20, 'SPEED': 21, 'PDWN': 22, 'SCLK': 23, 'DRDY/DOUT': 24},
    # BQ24074RGT, VQFN-16. Thermal pad to VSS potential. No SYSOFF pin on the '74.
    'U4': {'TS': 1, 'BAT': [2, 3], '/CE': 4, 'EN2': 5, 'EN1': 6, '/PGOOD': 7, 'VSS': 8, '/CHG': 9,
           'OUT': [10, 11], 'ILIM': 12, 'IN': 13, 'TMR': 14, 'ITERM': 15, 'ISET': 16, 'EP': 'VSS'},
    # TPS55340RTE, WQFN-16. Thermal pad to AGND, AGND and PGND joined at the pad.
    'U5': {'SW': [1, 15, 16], 'VIN': 2, 'EN': 3, 'SS': 4, 'SYNC': 5, 'AGND': 6, 'COMP': 7, 'FB': 8,
           'FREQ': 9, 'NC': [10, 14], 'PGND': [11, 12, 13], 'EP': 'AGND'},
    # TPS63802DLA, 10-pin VSON-HR.
    'U6': {'EN': 1, 'MODE': 2, 'AGND': 3, 'FB': 4, 'PG': 5, 'VOUT': 6, 'L2': 7, 'GND': 8, 'L1': 9, 'VIN': 10},
    # LP5907 SOT-23-5.
    'U7': {'IN': 1, 'GND': 2, 'EN': 3, 'NC': 4, 'OUT': 5},
}

# Straps and passives. Plain entries are datasheet values; CALC = computed here from the datasheet formula.
VALUES = {
    'U1': ['EN: 10k pull-up + 1uF to GND (datasheet page 41 recommendation)',
           '3V3: 22uF + 100nF at pin 3 (page 41)',
           'GPIO0 pulled up inside (boot pads pull it low for download); GPIO3, 45, 46 left unconnected',
           'antenna end of the module overhangs or faces a copper-free zone; keep-out size from the '
           'Espressif hardware design guidelines, OPEN'],
    'U2': ['CPO-CPI 22nF 50V; VCP-VS 100nF 16V; 5VOUT 2.2uF 6.3V (2.2 to 4.7uF) to GND; VCC_IO 100nF',
           'VS: at least 100uF near the driver plus 100nF; VS slope below 1 V/us',
           'CLK to GND (internal clock); SPREAD and STDBY unconnected (internal pulldowns)',
           'MS1_AD0 and MS2_AD1 to GND: UART address 0',
           'PDN_UART: MCU RX direct, MCU TX through 1k in series (figure 4.1, page 20, read from the drawing)',
           'ENN: driven by GPIO16, 10k pull-up to 3V3 so the motor is off at boot',
           'VREF: left open, firmware sets GCONF.I_scale_analog = 0 and current by IRUN/IHOLD',
           'BRA, BRB sense resistors: 0.22 ohm 1% 1206 0.5 W low-inductance, one per coil, separate ground '
           'returns (chapter 8 table, page 52: 0.22 ohm = 0.96 A RMS at IRUN 31, vsense 0; IRUN 16 gives '
           'about 0.5 A). CHOICE for a motor rated 0.5 to 1 A; change with the motor: 0.33 = 0.66 A, 0.47 = 0.47 A.',
           'IRMS = (CS+1)/32 x VFS/(RSENSE + 0.02) / sqrt(2); VFS 0.325 V (vsense 0), 0.18 V (vsense 1)',
           'VS 5.5 to 29 V with the internal regulator; VCC_IO 3.0 to 5.25 V; 1.4 A RMS continuous',
           'optional 470pF 100V on each motor output for EMC'],
    'U3': ['GAIN1 = GAIN0 = high (to AVDD rail logic high): gain 128',
           'SPEED: GPIO41 (high = 80 SPS, low = 10 SPS)',
           'CLKIN to GND: internal oscillator; XTAL2 unconnected',
           'TEMP to GND; A0: GPIO42 (0 = cell 1, 1 = cell 2)',
           'CAP_A to CAP_B: 100nF (C0G was the first choice; X7R fitted, see PASSIVES)',
           'AVDD 100nF X7R, DVDD 100nF X7R, both tight to the pins',
           'REFP = +3V0A, REFN = AGND (ratiometric with the cell excitation)',
           'input RC filters optional; if fitted, matched time constants (C0G preferred; X7R fitted, see PASSIVES)',
           'unused channel 2 inputs: 100k each to GND so an empty J4 does not float (CALC choice; the '
           'datasheet example grounds unused inputs)',
           'PDWN: hold low until supplies are stable +10us, then high 26us, low 26us, high. 10k pulldown.',
           'AVDD and DVDD 2.7 to 5.3 V: AVDD = 3.0 V, DVDD = 3.3 V'],
    'U4': ['ISET 1.78k 1%: 500 mA charge (CALC, K = 890, spread 797 to 975)',
           'ILIM 1.24k 1%: 1.3 A input limit (CALC, K = 1610)',
           'EN2 = low, EN1 = high by default (USB500); firmware sets EN2 = high, EN1 = low for the ILIM limit '
           '(GPIO8, GPIO7). Pulls: see COMPONENTS.',
           'TMR unconnected: default timers (30 min precharge, 5 h charge)',
           'ITERM unconnected: terminate at 10 percent of charge current',
           'TS: 10k to VSS (no thermistor in an 18650 holder)',
           '/CE to GND: charging enabled',
           '/CHG and /PGOOD: open drain, 10k pull-ups to 3V3',
           'IN 1uF (1 to 10uF), OUT 4.7uF (4.7 to 47uF), BAT 4.7uF (4.7 to 47uF)',
           'OUT = 4.4 V typ on USB, battery voltage otherwise. IN works to 10.2 V, survives 28 V.'],
    'U5': ['12 V: R_top 86.6k, R_bottom 10k (Vref 1.229 V; gives 11.87 V CALC)',
           'FREQ 78.7k: 600 kHz',
           'SS 47nF; COMP 3.16k + 100nF in series, 120pF in parallel (CALC for 12 V out, arithmetic in COMPONENTS)',
           'L 10uH, Isat above 5.25 A (Bourns SRP1038A-100M; the datasheet example is Wurth 74437368100)',
           'D Schottky 40 V, 3 A minimum',
           'C_out 3 x 4.7uF 50V X7R 1210 (the 100uF at U2 adds to it); C_in 10uF + 100nF',
           'SYNC to AGND; NC pins 10, 14 to AGND',
           'EN: tied to VIN behind the load switch; GPIO10 (100k pulldown) drives the switch. On above 1.08 V typ.',
           'VIN 2.9 to 32 V: with a cell below about 3.0 V the boost is at its limit, firmware refuses to '
           'dose under 3.3 V'],
    'U6': ['3.3 V: R1 511k (VOUT-FB), R2 91k (FB-GND), Vfb 0.5 V',
           'L 0.47uH (0.37 to 0.57): Bourns SRP4020TA-R47M',
           'C_in 10uF 6.3V X5R, C_out 22uF 6.3V X5R',
           'EN to VIN; MODE to GND (power save) ; PG unconnected',
           'VIN 1.3 to 5.5 V, 2 A at 3.3 V out'],
    'U7': ['C_in 1uF, C_out 1uF X7R, C_in within 1 cm', 'EN to IN (or to a GPIO later to cut cell current in sleep)',
           'IN 2.2 to 5.5 V; fed from +3V3, 0.3 V headroom is fine at the few mA the ADC and cell draw',
           'ordering code LP5907MFX-3.0/NOPB seen only in a summary of the orderable table, VERIFY on ti.com'],
    'J6': ['pin 1 VBUS (before the polyfuse, same node as J1), 2 USB_DM, 3 USB_DP, 4 spare, 5 GND', 'a rear socket board carries its own 5.1k CC resistors', 'J1 and J6 are never used at the same time; stubs kept short, full-speed USB only'],
    'USB': ['CC1 and CC2: 5.1k each to GND', 'D+/D- direct to GPIO20/GPIO19 through U8'],
    'BAT_SENSE': ['2 x 1.2M divider from VBAT (1.75 uA), 100nF at GPIO1'],
}

# KiCad 9.0.9 stock library names (looked up on 2026-12-01). None = must be drawn for this project.
KICAD = {
    'U1': dict(symbol='RF_Module:ESP32-S3-MINI-1', footprint='RF_Module:ESP32-S2-MINI-1',
               note='pads checked against the S3-MINI-1 datasheet fig. 11-1: identical; module body is 0.5 mm longer at the antenna end'),
    'U2': dict(symbol='Driver_Motor:TMC2209-LA',
               footprint='Package_DFN_QFN:VQFN-28-1EP_5x5mm_P0.5mm_EP3.7x3.7mm_ThermalVias'),
    'U3': dict(symbol='Analog_ADC:ADS1232IPW', footprint='Package_SO:TSSOP-24_4.4x7.8mm_P0.65mm'),
    'U4': dict(symbol='Battery_Management:BQ24074RGT',
               footprint='Package_DFN_QFN:VQFN-16-1EP_3x3mm_P0.5mm_EP1.6x1.6mm_ThermalVias'),
    'U5': dict(symbol='doso:TPS55340RTE', footprint='Package_DFN_QFN:VQFN-16-1EP_3x3mm_P0.5mm_EP1.68x1.68mm_ThermalVias',
               note='project symbol (gen_lib.py); thermal pad 1.68 x 1.68 per TI RTE0016C, page 42'),
    'U6': dict(symbol='doso:TPS63802DLA', footprint='doso:TI_DLA0010A_VSON-HR-10_3x2mm',
               note='project symbol and footprint (gen_lib.py), see FOOTPRINT_DLA0010A'),
    'U7': dict(symbol='Regulator_Linear:LP5907MFX-3.0', footprint='Package_TO_SOT_SMD:SOT-23-5'),
    'U8': dict(symbol='Power_Protection:USBLC6-2SC6', footprint='Package_TO_SOT_SMD:SOT-23-6'),
    'J1': dict(symbol='Connector:USB_C_Receptacle_USB2.0_16P',
               footprint='Connector_USB:USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal'),
    'J2': dict(symbol='Connector_Generic:Conn_01x04', footprint='Connector_JST:JST_XH_B4B-XH-A_1x04_P2.50mm_Vertical'),
    'J3': dict(symbol='Connector_Generic:Conn_01x04', footprint='Connector_JST:JST_PH_B4B-PH-K_1x04_P2.00mm_Vertical'),
    'J4': dict(symbol='Connector_Generic:Conn_01x04', footprint='Connector_JST:JST_PH_B4B-PH-K_1x04_P2.00mm_Vertical'),
    'J6': dict(symbol='Connector_Generic:Conn_01x05', footprint='Connector_JST:JST_PH_B5B-PH-K_1x05_P2.00mm_Vertical'),
    'J5': dict(symbol='Connector_Generic:Conn_01x07',
               footprint='Connector_Molex:Molex_PicoBlade_53047-0710_1x07_P1.25mm_Vertical'),
    'BT1': dict(symbol='Device:Battery_Cell', footprint='doso:BatteryHolder_Keystone_1043_1x18650',
                note='through-hole Keystone 1043, project footprint from FOOTPRINT_KEYSTONE_1043. The SMD 1042 '
                     'cannot be used: its pads span 86.9 mm, wider than the 80 mm board'),
    'U9': dict(symbol='Battery_Management:DW01A', footprint='Package_TO_SOT_SMD:SOT-23-6'),
    'Q1': dict(symbol='doso:FS8205A', footprint='Package_SO:TSSOP-8_4.4x3mm_P0.65mm',
               note='project symbol (gen_lib.py). Confirmed 2026-12-01 from Fortune FS8205A-DS-12_EN rev 1.2: p. 3 pin '
                    'assignment 1, 8 = D12, 2, 3 = S1, 4 = G1, 5 = G2, 6, 7 = S2; p. 6 outline D 2.93, E1 4.40, E 6.40, '
                    'e 0.65 (JEDEC MO-153 AA), i.e. this footprint'),
    'PFET': dict(symbol='doso:DMP2021UFDF', footprint='Package_DFN_QFN:Diodes_UDFN2020-6_Type-F',
                 note='project symbol (gen_lib.py); pins from the Diodes datasheet DS37195 rev 4-2 p. 1: 1, 2, 5, 6 and '
                      'the large pad = drain, 3 = gate, 4 and the small pad = source. Confirmed 2026-12-01: p. 7 names '
                      'the package U-DFN2020-6 (Type F); its suggested pad layout (0.40 x 0.425 pins at 0.65 pitch, '
                      '0.95 x 1.15 drain pad, 0.48 x 0.80 source pad, 2.30 overall) matches the KiCad footprint pad for pad'),
    'NFET': dict(symbol='Transistor_FET:BSS138', footprint='Package_TO_SOT_SMD:SOT-23',
                 note='pins 1 gate, 2 source, 3 drain (onsemi BSS138 datasheet p. 1) = KiCad symbol'),
    'L1': dict(symbol='Device:L', footprint='doso:L_Bourns_SRP4020TA'),
    'L2': dict(symbol='Device:L', footprint='doso:L_Bourns_SRP1038A'),
    'SW1': dict(symbol='Device:RotaryEncoder_Switch',
                footprint='Rotary_Encoder:RotaryEncoder_Bourns_Vertical_PEC12R-3x17F-Sxxxx',
                note='checked against the PEC11R drawing: pins identical; lug slots 2.0 x 3.1 cover the 1.8 x 2.6 lugs with no margin on the outer edge'),
}

# TPS63802 DLA0010A land pattern, TI drawing 4223750/D (datasheet page 36); read again 2026-12-01, every
# number below matches the drawing. mm from the package centre,
# top view, y up. Pin 1 top-left; 1-5 down the left side, 6-10 up the right side. Corners R0.05.
FOOTPRINT_DLA0010A = {
    1: dict(x=-0.9, y=1.0, w=0.6, h=0.25), 2: dict(x=-0.9, y=0.5, w=0.6, h=0.25),
    3: dict(x=-0.9, y=0.0, w=0.6, h=0.25), 4: dict(x=-0.9, y=-0.5, w=0.6, h=0.25),
    5: dict(x=-0.9, y=-1.0, w=0.6, h=0.25),
    6: dict(x=0.75, y=-1.0, w=0.9, h=0.25), 7: dict(x=0.75, y=-0.5, w=0.9, h=0.25),
    8: dict(x=0.55, y=0.0, w=1.3, h=0.25),   # GND, the one long pad
    9: dict(x=0.75, y=0.5, w=0.9, h=0.25), 10: dict(x=0.75, y=1.0, w=0.9, h=0.25),
}

# Keystone 1043 through-hole 18650 holder, from Keystone catalogue M65 page 27 ("Mounting Detail", single
# cell, thru hole mount). mm from the holder centre, component side, y up as drawn.
#   body 77.1 x 20.7, 18.0 high; contact pins 71.6 apart on the centre line in 1.19 holes;
#   two snap-in posts in 3.45 holes, 55.2 apart along the holder and 16.0 apart across it (one each side);
#   one 1.57 post in a 2.39 hole, level with the right-hand pin, on the lower side.
# The 1043 has leaf springs at both ends and no fixed polarity: the board decides. Pin 1 (left) = plus.
# Under the board: contact pins reach 3.6 below the holder base and the posts 3.3 (same page), i.e. 2.0 and
# 1.7 mm through a 1.6 mm board. The polarized 1043P shares this mounting detail on the page; which end is
# its plus was not readable there, so it is not used.
FOOTPRINT_KEYSTONE_1043 = dict(
    body=(77.1, 20.7), height=18.0,
    pins={1: (-35.8, 0.0), 2: (35.8, 0.0)}, pin_drill=1.2, pin_pad=2.6,
    posts=[(27.6, 8.0, 3.45), (-27.6, -8.0, 3.45), (35.8, -8.0, 2.39)],
    pin_below=3.6, post_below=3.3,
)
# Housing requirement that follows from it: the holder is on the REAR, so on the FRONT its pins stand
# 2.0 mm proud at x = 4.2 and 75.8 (outside the OLED module, which spans x 9.25 to 70.75) and its posts
# 1.7 mm proud at x = 12.4 and 67.6 (under the module). The OLED module therefore needs at least 2.5 mm of
# standoff above the board front (1.7 mm post + clearance), or the posts trimmed flush after fitting.
HOUSING = dict(oled_standoff_min=2.5, holder_pin_front=2.0, holder_post_front=1.7, rear_tallest=18.0 + 1.0)

# Two-pad inductor land patterns from the Bourns datasheets ("Recommended Layout", p. 1 of each), mm.
# span = outer edge to outer edge, gap = between the pads, pad_h = pad length across the part.
FOOTPRINT_2PAD = {
    'L_Bourns_SRP4020TA': dict(span=5.2, gap=2.2, pad_h=2.4, body=(4.45, 4.06), height=1.8,
                               src='Bourns SRP4020TA datasheet p. 1'),
    'L_Bourns_SRP1038A': dict(span=13.6, gap=5.4, pad_h=3.5, body=(11.0, 10.0), height=3.8,
                              src='Bourns SRP1038A datasheet p. 1 (lead frame terminal)'),
}

OPEN = [
    'Motor current: sense resistors assume a 0.5 to 1 A motor; confirm against the chosen motor',
    'Antenna keep-out size: Espressif hardware design guidelines not read yet (footprint carries a keep-out)',
    'TPS55340 compensation recalculated for 12 V out; BQ24074 sections 9-10 read through once',
    'Pin numbers for J1, J5, SW1, U8 (after the exact parts are confirmed in stock); U3 analog layout',
    'Waveshare 2.42in module: I2C mode confirmed on the wiki (two 0R resistors moved, DC = address, CS unused); '
    'still open: connector series and pin 1 end on the module, and the cable that mates with J5',
    'USB-C socket orientation and the 90-degree plug pocket (housing step)',
    'Load cell adapter (snap-off): solder holes + lever clamps -> JST PH 4',
    'Holder, knob, screen header, USB ESD: in stock at Newark/Arrow/Avnet (PCBWay buys there too); check Digi-Key/Mouser pages directly',
    'Inductors: Wurth 74437368100 at Digi-Key 2693 / Mouser 1125; Coilcraft XFL4015-471MEC only 17 at Mouser, pick another 0.47uH',
    'KiCad 9 not installable in the cloud sandbox yet',
    'C24, C27, C28 are X7R, not C0G (stock): check scale noise with the motor running, see PASSIVES',
    'J3/J4 pin order (E+, A+, A-, E-) and the load cell input filter values are choices, see COMPONENTS',
    'Mounting holes are not in the schematic (board outline step)',
]


# =====================================================================================================
# Explicit netlist (2026-12-01). Every component, every pin: a net or a no-connect.
# gen_sch.py draws the schematic from COMPONENTS and refuses to run if a symbol pin is neither.
# ICs are wired by pin NAME through PINS above, so a pin number lives in one place only.
# Flags used in notes: CHOICE = picked here, not in a datasheet; RECHECK and OPEN = carried over from
# VALUES / OPEN above; "p." = page of the datasheet the value was read from.
# Generic passives carry a full spec in desc but no MPN yet: MPNs are assigned at the BOM stage.
# =====================================================================================================
import uuid as _uuid
_NS = _uuid.UUID('5b1b7c1e-6d2a-4c0e-9d53-646f736f6d62')
ROOT_UUID = str(_uuid.uuid5(_NS, 'root-sheet'))
def sym_uuid(ref): return str(_uuid.uuid5(_NS, 'sym:' + ref))

NAME = 'doso-main-board'
TITLE = dict(title='Doso main board', rev='1.0 draft', company='Doso',
             comment='ESP32-S3, TMC2209 stepper, ADS1232 load cell ADC, 18650 with charger, USB-C')

R0402 = 'Resistor_SMD:R_0402_1005Metric'
R1206 = 'Resistor_SMD:R_1206_3216Metric'
C0402 = 'Capacitor_SMD:C_0402_1005Metric'
C0603 = 'Capacitor_SMD:C_0603_1608Metric'
C0805 = 'Capacitor_SMD:C_0805_2012Metric'
C1210 = 'Capacitor_SMD:C_1210_3225Metric'
TP15 = 'TestPoint:TestPoint_Pad_D1.5mm'

# Exposed-pad pin numbers of the KiCad symbols (PINS lists the pad only as 'EP').
EP_PIN = {'U2': '29', 'U4': '17', 'U5': '17'}
# Net on GPIO14 and on PDN_UART (NETS calls the pair DRV_UART): RX is direct, TX goes through R24.
_MAIN = {p['ref']: p for p in PARTS}

COMPONENTS = []
DNP = set()
def P(ref, value, sym, fp, nets, group, nc=(), mpn='', mfr='', desc='', note='', bom=True):
    assert all(r['ref'] != ref for r in COMPONENTS), ref
    COMPONENTS.append(dict(ref=ref, value=value, sym=sym, fp=fp, nets={str(k): v for k, v in nets.items()},
                           nc=[str(n) for n in nc], group=group, mpn=mpn, mfr=mfr, desc=desc, note=note, bom=bom))

def by_name(ref, named, nc=()):
    """Pin-function names -> pin numbers through PINS[ref]. Every name in PINS[ref] must be used."""
    nets, ncs, table = {}, [], PINS[ref]
    for name, net in named.items():
        nums = table[name]
        for n in (nums if isinstance(nums, list) else [nums]): nets[str(n)] = net
    for name in nc:
        nums = table[name]
        for n in (nums if isinstance(nums, list) else [nums]): ncs.append(str(n))
    left = set(table) - set(named) - set(nc) - {'EP'}
    assert not left, (ref, sorted(left))
    if 'EP' in table: nets[EP_PIN[ref]] = table['EP'] if table['EP'] == 'GND' else 'GND'   # VSS, AGND = GND
    return nets, ncs

def IC(ref, value, named, group, nc=(), desc='', note=''):
    nets, ncs = by_name(ref, named, nc)
    m = _MAIN[ref]
    P(ref, value, KICAD[ref]['symbol'], KICAD[ref]['footprint'], nets, group, nc=ncs,
      mpn=m['mpn'], mfr=m['mfr'], desc=desc or m['role'], note=note)

def R(ref, value, a, b, group, desc='', note='', fp=R0402):
    P(ref, value, 'Device:R', fp, {1: a, 2: b}, group, desc=desc or f'Resistor {value} 1% 0402', note=note)
def C(ref, value, a, b, group, desc, note='', fp=C0402):
    P(ref, value, 'Device:C', fp, {1: a, 2: b}, group, desc=desc, note=note)

# ---- USB-C input ---------------------------------------------------------------------------------
G = 'USB-C input and ESD'
P('J1', 'USB4105-GF-A', KICAD['J1']['symbol'], KICAD['J1']['footprint'],
  {'A1': 'GND', 'A12': 'GND', 'B1': 'GND', 'B12': 'GND', 'S1': 'GND',
   'A4': 'VBUS_IN', 'A9': 'VBUS_IN', 'B4': 'VBUS_IN', 'B9': 'VBUS_IN', 'A5': 'CC1', 'B5': 'CC2',
   'A6': 'USB_DP', 'B6': 'USB_DP', 'A7': 'USB_DM', 'B7': 'USB_DM'}, G, nc=['A8', 'B8'],
  mpn=_MAIN['J1']['mpn'], mfr='GCT', desc='USB-C receptacle, USB 2.0, 16 pin',
  note='shell tied straight to GND (CHOICE); orientation OPEN with the housing')
P('J6', 'USB_REAR', KICAD['J6']['symbol'], KICAD['J6']['footprint'],
  {1: 'VBUS_IN', 2: 'USB_DM', 3: 'USB_DP', 5: 'GND'}, G, nc=[4],
  mpn=_MAIN['J6']['mpn'], mfr='JST', desc='spare internal USB plug for a rear USB-C socket',
  note='pin order from VALUES[J6]; VBUS joins J1 before the polyfuse')
P('F1', 'PTC 2A', 'Device:Polyfuse', 'Fuse:Fuse_1812_4532Metric', {1: 'VBUS_IN', 2: 'VBUS'}, G,
  mpn='MF-MSMF200/16X-2', mfr='Bourns', desc='Resettable fuse 2.0 A hold, 3.5 A trip, 16 V, 0.020 to 0.070 ohm, 1812',
  note='Bourns MF-MSMF datasheet p. 1. CHOICE: 2 A hold leaves room above the 1.3 A input limit when warm. Mouser stock 2026-12-01: 10,208')
P('D1', 'SMAJ5.0A', 'Device:D_Zener', 'Diode_SMD:D_SMA', {1: 'VBUS', 2: 'GND'}, G,
  mpn='SMAJ5.0A-TR', mfr='STMicroelectronics', desc='TVS 5.0 V standoff, unidirectional, 6.40 to 7.00 V breakdown, 9.2 V clamp at 43.5 A, SMA',
  note='Cathode (pin 1) to VBUS. Values in desc are from the Bourns SMAJ table; the ST part (400 W, 5.0 V, unidirectional, SMA) replaces it for stock and its own datasheet was NOT read. Mouser stock 2026-12-01: 195,494 (Bourns SMAJ5.0A: 176)')
P('U8', 'USBLC6-2SC6', KICAD['U8']['symbol'], KICAD['U8']['footprint'],
  {1: 'USB_DM', 6: 'USB_DM', 3: 'USB_DP', 4: 'USB_DP', 2: 'GND', 5: 'VBUS'}, G,
  mpn='USBLC6-2SC6', mfr='STMicroelectronics', desc='USB ESD protection',
  note='pin numbers from the KiCad symbol (1, 6 = I/O1; 3, 4 = I/O2; 2 GND; 5 VBUS), not re-read from the ST datasheet')
R('R1', '5.1k', 'CC1', 'GND', G); R('R2', '5.1k', 'CC2', 'GND', G)

# ---- Charger and power path (BQ24074, VALUES[U4]) -----------------------------------------------
G = 'Charger and power path'
IC('U4', 'BQ24074RGT', {'IN': 'VBUS', 'OUT': 'VSYS', 'BAT': 'VBAT', 'VSS': 'GND', 'TS': 'CHG_TS', '/CE': 'GND',
                         'EN2': 'CHG_EN2', 'EN1': 'CHG_EN1', '/PGOOD': 'USB_PGOOD', '/CHG': 'CHG_STAT',
                         'ILIM': 'CHG_ILIM', 'ISET': 'CHG_ISET'}, G, nc=['TMR', 'ITERM'],
   note='TMR and ITERM open = default timers and 10 percent termination (VALUES[U4])')
R('R3', '1.78k', 'CHG_ISET', 'GND', G, note='500 mA charge (CALC in VALUES[U4])')
R('R4', '1.24k', 'CHG_ILIM', 'GND', G, note='1.3 A input limit (CALC in VALUES[U4])')
R('R5', '10k', 'CHG_TS', 'GND', G, note='stands in for a thermistor')
# Input current select, BQ24074 Table 7-2 (p. 9): EN2 EN1 = 0 0 100 mA, 0 1 500 mA, 1 0 ILIM resistor
# (1.3 A here), 1 1 standby. Default is USB500 without firmware: EN1 is pulled high from VBUS (so nothing
# is drawn from the cell when USB is absent) and EN2 is pulled low. GPIO7 (EN1) and GPIO8 (EN2) override.
# EN1 level: 68k from VBUS over 150k in parallel with the pin's own pull-down. Logic high needs 1.4 V
# (p. 14); the pull-down sinks at most 10 uA at 1.4 V. Worst case VBUS 4.4 V: about 2.3 V. VBUS 5.5 V
# with a weak pull-down (285k): 3.25 V, inside the ESP32 pin's 3.6 V. CALC.
R('R6', '68k', 'VBUS', 'CHG_EN1', G, note='EN1 high while USB is present: USB500 by default')
R('R42', '150k', 'CHG_EN1', 'GND', G, note='keeps CHG_EN1 under 3.3 V for GPIO7')
R('R43', '100k', 'CHG_EN2', 'GND', G, note='EN2 low by default')
R('R7', '10k', '+3V3', 'CHG_STAT', G); R('R8', '10k', '+3V3', 'USB_PGOOD', G)
R('R9', '1k', '+3V3', 'LED_CHG_A', G, note='CHOICE: about 1 mA through the LED')
R('R10', '1k', '+3V3', 'LED_PWR_A', G, note='CHOICE: about 1 mA through the LED')
P('D3', 'LED amber', 'Device:LED', 'LED_SMD:LED_0603_1608Metric', {2: 'LED_CHG_A', 1: 'CHG_STAT'}, G,
  mpn='LTST-C191KFKT', mfr='Lite-On', desc='LED 0603 orange 605 nm, charging', note='Mouser stock 2026-12-01: 90,238. '
  'CHOICE: colour and package; lit while /CHG is low')
P('D4', 'LED green', 'Device:LED', 'LED_SMD:LED_0603_1608Metric', {2: 'LED_PWR_A', 1: 'USB_PGOOD'}, G,
  mpn='LTST-C191KGKT', mfr='Lite-On', desc='LED 0603 green 571 nm, USB power present', note='Mouser stock 2026-12-01: 2,293,926. '
  'CHOICE: colour and package; lit while /PGOOD is low')
C('C1', '1u', 'VBUS', 'GND', G, 'Cap 1uF 25V X5R 0603', fp=C0603, note='IN cap; 25 V rating is a CHOICE')
C('C2', '4.7u', 'VSYS', 'GND', G, 'Cap 4.7uF 10V X5R 0603', fp=C0603,
  note='OUT cap. No extra bulk cap on VSYS: C2 + C6 total 14.7 uF, plus C10 + C11 (10.1 uF) behind the load '
       'switch Q4; the datasheet range for OUT is 4.7 to 47 uF (VALUES[U4])')
C('C3', '4.7u', 'VBAT', 'GND', G, 'Cap 4.7uF 10V X5R 0603', fp=C0603, note='BAT cap')

# ---- Battery, protection, battery sense -----------------------------------------------------------
# DW01A typical application circuit, Fortune DW01A datasheet rev 1.0 p. 5: R1 100 ohm to VCC, C1 0.1 uF
# VCC to GND (cell minus), R2 1k from CS to pack minus, M1 gate on OD with its source at cell minus,
# M2 gate on OC with its source at pack minus. FS8205A pins from its datasheet rev 1.2 p. 3 (TSSOP-8):
# 1, 8 = D12 (common drain); 2, 3 = S1; 4 = G1; 5 = G2; 6, 7 = S2.
G = 'Battery, protection, battery sense'
P('BT1', '18650', KICAD['BT1']['symbol'], KICAD['BT1']['footprint'], {1: 'BAT_P', 2: 'BAT_N'}, G,
  mpn='1043', mfr='Keystone', desc='18650 holder, through-hole, 77.1 x 20.7 x 18 mm',
  note='pin 1 = plus (board choice, marked in silkscreen); reaches VBAT only through Q2. Mouser stock 2026-12-01: 14,708')
# Reverse-cell protection. Q2 (P-channel) sits in the positive lead: drain to the holder's plus terminal,
# source to VBAT, so its body diode points from the cell to the board. Its gate is NOT tied to the minus
# terminal directly: with a charger on VBAT that classic circuit would switch the FET on even with the
# cell backwards (source at +4.2 V, gate near 0 V). Instead Q3 (small N-channel, source on the holder's
# minus terminal, gate fed from the plus terminal through R44) pulls Q2's gate down only when the cell
# itself has the right polarity; R46 holds the gate at the source otherwise.
#   Cell the right way round: BAT_P - BAT_N = +2.4 to +4.2 V, Q3 on (needs 1.5 V max), Q2 gate at BAT_N,
#     Q2 Vgs = -VBAT, on. Discharge and charge current both flow through the channel (22 mOhm max).
#   Cell backwards: BAT_P - BAT_N is negative, Q3 off, Q2 gate = source, off. Q2's body diode is reverse
#     biased (drain below source) and blocks; it sees up to 4.2 + 4.2 = 8.4 V against a 20 V rating.
#     Q3's gate sees about -3.6 V (rated +-20 V). The charger then simply sees no battery. The DW01A is
#     supplied from VBAT (board side), so it never sees a reversed supply either.
#   No cell: R45 holds Q3 off, so a live charger cannot latch Q2 on before a cell is inserted.
#   Deeply discharged cell with the DW01A open: Q3 still sees the cell voltage across its own terminals
#     and turns Q2 on, so the charger can recover the cell through M1's body diode.
# Datasheet values. DMP2021UFDF (Diodes DS37195 rev 4-2, p. 3): VDSS -20 V, VGSS +-8 V, VGS(th) -0.35 to
# -1.0 V, RDS(on) 15 typ / 22 max mOhm at VGS = -2.5 V (12 / 16 at -4.5 V), IGSS +-10 uA max at +-8 V.
# BSS138 (onsemi, p. 2): VDSS 50 V, VGSS +-20 V, VGS(th) 0.8 / 1.3 / 1.5 V.
# Standing drain from the cell: R44 + R45 0.8 uA and R46 0.9 uA at 4.2 V (CALC), plus Q2 gate leakage.
P('Q2', 'DMP2021UFDF', KICAD['PFET']['symbol'], KICAD['PFET']['footprint'],
  {4: 'VBAT', 8: 'VBAT', 3: 'RP_GATE', 1: 'BAT_P', 2: 'BAT_P', 5: 'BAT_P', 6: 'BAT_P', 7: 'BAT_P'}, G,
  mpn='DMP2021UFDF-7', mfr='Diodes Incorporated', desc='P-MOSFET -20 V, 22 mOhm max at -2.5 V, U-DFN2020-6',
  note='reverse-cell switch. Mouser stock 2026-12-01: 8,161')
P('Q3', 'BSS138', KICAD['NFET']['symbol'], KICAD['NFET']['footprint'], {1: 'RP_SENSE', 2: 'BAT_N', 3: 'RP_GATE'}, G,
  mpn='BSS138', mfr='onsemi', desc='N-MOSFET 50 V, logic level, SOT-23',
  note='turns Q2 on only for a correctly inserted cell. Mouser stock 2026-12-01: 194,742')
R('R44', '100k', 'BAT_P', 'RP_SENSE', G, note='CHOICE: gate series resistor')
R('R45', '4.7M', 'RP_SENSE', 'BAT_N', G, note='CHOICE: holds Q3 off with no cell; 0.8 uA from the cell')
R('R46', '4.7M', 'VBAT', 'RP_GATE', G, note='CHOICE: holds Q2 off; 0.9 uA while Q3 is on')
P('U9', 'DW01A', KICAD['U9']['symbol'], KICAD['U9']['footprint'],
  {1: 'PROT_OD', 2: 'PROT_CS', 3: 'PROT_OC', 5: 'PROT_VCC', 6: 'BAT_N'}, G, nc=[4],
  mpn='DW01A', mfr='Fortune Semiconductor', desc='one-cell Li-ion protection',
  note='pin numbers from the KiCad symbol; TD left open as in the datasheet circuit')
P('Q1', 'FS8205A', KICAD['Q1']['symbol'], KICAD['Q1']['footprint'],
  {2: 'BAT_N', 3: 'BAT_N', 4: 'PROT_OD', 1: 'PROT_D', 8: 'PROT_D', 5: 'PROT_OC', 6: 'GND', 7: 'GND'}, G,
  mpn='FS8205A', mfr='Fortune Semiconductor', desc='dual N-MOSFET, common drain, 20 V')
R('R11', '100R', 'VBAT', 'PROT_VCC', G); R('R12', '1k', 'PROT_CS', 'GND', G)
C('C4', '100n', 'PROT_VCC', 'BAT_N', G, 'Cap 100nF 16V X7R 0402')
# Battery sense: 2 x 1.2M draws 1.75 uA at 4.2 V (CALC), under the 2 uA target, with no switch to forget.
# C5 holds the sample charge; the 600k source impedance needs about 0.3 s to settle after a step (5 RC),
# and the ADC pin's own leakage (not read from the ESP32-S3 datasheet) adds an offset: calibrate once.
R('R13', '1.2M', 'VBAT', 'BAT_SENSE', G); R('R14', '1.2M', 'BAT_SENSE', 'GND', G)
C('C5', '100n', 'BAT_SENSE', 'GND', G, 'Cap 100nF 16V X7R 0402')

# ---- 3.3 V buck-boost (TPS63802, VALUES[U6]) ------------------------------------------------------
G = '3.3 V buck-boost'
IC('U6', 'TPS63802DLA', {'VIN': 'VSYS', 'EN': 'VSYS', 'MODE': 'GND', 'AGND': 'GND', 'GND': 'GND', 'FB': 'FB_3V3',
                          'VOUT': '+3V3', 'L1': 'BB_L1', 'L2': 'BB_L2'}, G, nc=['PG'])
P('L1', '0.47uH', KICAD['L1']['symbol'], KICAD['L1']['footprint'], {1: 'BB_L1', 2: 'BB_L2'}, G,
  mpn='SRP4020TA-R47M', mfr='Bourns', desc='Inductor 0.47 uH 20%, 11.2 typ / 14 max mOhm, Isat 12 A, Irms 8 A, 4.45 x 4.06 x 1.8 mm',
  note='Bourns SRP4020TA datasheet p. 1; 0.376 to 0.564 uH is inside the 0.37 to 0.57 uH the TPS63802 needs. '
       'Mouser stock 2026-12-01: 1,629')
R('R15', '511k', '+3V3', 'FB_3V3', G); R('R16', '91k', 'FB_3V3', 'GND', G)
C('C6', '10u', 'VSYS', 'GND', G, 'Cap 10uF 10V X5R 0603', fp=C0603, note='10 V rating is a CHOICE (VALUES says 6.3 V)')
C('C7', '22u', '+3V3', 'GND', G, 'Cap 22uF 6.3V X5R 0805', fp=C0805)

# ---- 3.0 V analog supply (LP5907, VALUES[U7]) -----------------------------------------------------
G = '3.0 V analog supply'
IC('U7', 'LP5907MFX-3.0', {'IN': '+3V3', 'EN': '+3V3', 'GND': 'GND', 'OUT': '+3V0A'}, G, nc=['NC'],
   note='ordering code still to VERIFY on ti.com (VALUES[U7])')
C('C8', '1u', '+3V3', 'GND', G, 'Cap 1uF 10V X7R 0603', fp=C0603)
C('C9', '1u', '+3V0A', 'GND', G, 'Cap 1uF 10V X7R 0603', fp=C0603)

# ---- 12 V boost for the motor (TPS55340, VALUES[U5]) ---------------------------------------------
G = '12 V motor boost'
# True off for the 12 V rail: Q4 (P-channel, same part as Q2) sits between VSYS and everything on the
# boost input (L2, U5.VIN, U5.EN, C10, C11). BOOST_EN high turns Q5 on, which pulls Q4's gate down through
# R48; R47 turns Q4 off again. C35 across gate and source slows the turn-on to about 1 ms (R48 x C35) so
# charging C10 does not dip VSYS. With BOOST_EN low nothing on the 12 V side is connected to the battery.
# Drop across Q4: 22 mOhm max at -2.5 V gate drive (DMP2021UFDF p. 3), so 66 mV at 3 A, 37 mV at 1.7 A.
# U5.EN is tied to its own (switched) VIN, so the converter starts as soon as Q4 is on.
P('Q4', 'DMP2021UFDF', KICAD['PFET']['symbol'], KICAD['PFET']['footprint'],
  {4: 'VSYS', 8: 'VSYS', 3: 'LS_GATE', 1: 'VBOOST_IN', 2: 'VBOOST_IN', 5: 'VBOOST_IN', 6: 'VBOOST_IN', 7: 'VBOOST_IN'}, G,
  mpn='DMP2021UFDF-7', mfr='Diodes Incorporated', desc='P-MOSFET -20 V, 22 mOhm max at -2.5 V, U-DFN2020-6',
  note='12 V rail load switch. Mouser stock 2026-12-01: 8,161')
P('Q5', 'BSS138', KICAD['NFET']['symbol'], KICAD['NFET']['footprint'], {1: 'BOOST_EN', 2: 'GND', 3: 'LS_DRV'}, G,
  mpn='BSS138', mfr='onsemi', desc='N-MOSFET 50 V, logic level, SOT-23', note='level shifter for Q4')
R('R47', '100k', 'VSYS', 'LS_GATE', G, note='CHOICE: Q4 off by default')
R('R48', '10k', 'LS_GATE', 'LS_DRV', G, note='CHOICE: with C35 sets the turn-on ramp')
C('C35', '100n', 'VSYS', 'LS_GATE', G, 'Cap 100nF 16V X7R 0402', note='CHOICE: about 1 ms turn-on ramp')
IC('U5', 'TPS55340RTE', {'VIN': 'VBOOST_IN', 'EN': 'VBOOST_IN', 'SS': 'BOOST_SS', 'SYNC': 'GND', 'AGND': 'GND',
                          'COMP': 'BOOST_COMP', 'FB': 'BOOST_FB', 'FREQ': 'BOOST_FREQ', 'NC': 'GND',
                          'PGND': 'GND', 'SW': 'BOOST_SW'}, G,
   note='VIN and EN both sit behind the load switch Q4')
P('L2', '10uH', KICAD['L2']['symbol'], KICAD['L2']['footprint'], {1: 'VBOOST_IN', 2: 'BOOST_SW'}, G,
  mpn='SRP1038A-100M', mfr='Bourns', desc='Inductor 10 uH 20%, 27 typ / 30 max mOhm, Isat 12 A, Irms 7.5 A, 11 x 10 x 3.8 mm',
  note='Bourns SRP1038A datasheet p. 1; Isat is above the 7.75 A maximum switch current limit. Chosen over the '
       'Wurth 74437368100 (Mouser 720) because the Wurth datasheet could not be read for a footprint. '
       'Mouser stock 2026-12-01: 10,330')
P('D2', 'B340A', 'Device:D_Schottky', 'Diode_SMD:D_SMA', {2: 'BOOST_SW', 1: '+12V'}, G,
  mpn='B340A-13-F', mfr='Diodes Incorporated', desc='Schottky 40 V 3 A, VF 0.50 V max at 3 A, SMA',
  note='Diodes DS30891 rev 20-2 p. 1. Mouser stock 2026-12-01: 230,469')
R('R17', '86.6k', '+12V', 'BOOST_FB', G); R('R18', '10k', 'BOOST_FB', 'GND', G)
R('R19', '78.7k', 'BOOST_FREQ', 'GND', G, note='600 kHz')
# Compensation for 12 V out (TPS55340 SLVSBD4E section 8.2.1.2.8, equations 27 to 39, pages 19 and 20).
# Design point: VIN 3.3 V (lowest), IOUT 0.6 A (all the battery path can feed, see RISKS), so ROUT = 20 ohm.
# L 10 uH, fSW 600 kHz, RSENSE 15 mOhm, Gea 360 uS, R1 86.6k, R2 10k.
# COUT is taken as 110 uF: C18 100 uF (Panasonic EEE-FK1E101XP, ESR 0.34 ohm per Mouser's product page) +
# about 10 uF effective from C15 to C17 under 12 V bias (ASSUMED, the datasheet example derates its ceramics
# the same way).
#   fOUT  = 2 / (2 pi x 20 x 110u)                      = 145 Hz          (27)
#   fRHPZ = 20 / (2 pi x 10u) x (3.3 / 12)^2            = 24.1 kHz        (28)
#   fESR  = 1 / (2 pi x 0.34 x 100u)                    = 4.7 kHz
#   bandwidth: lower of fSW/5 = 120 kHz and fRHPZ/3 = 8.0 kHz (32, 33); about 4 kHz chosen so that it also
#     holds at the IC's own limit of 1.18 A, where fRHPZ/3 is 4.1 kHz
#   power stage gain at DC = VIN x ROUT / (2 x VOUT x RSENSE) = 3.3 x 20 / (2 x 12 x 0.015) = 183  (from 29)
#   at 4 kHz: 183 x 1.31 (ESR zero at 4.7 kHz) x 1.01 (RHPZ) / 27.6 (pole at 145 Hz) = 8.8 (18.9 dB)
#   R3 = 1 / (Gea x R2/(R1+R2) x 8.8) = 1 / (360u x 0.1035 x 8.8) = 3.05k; 3.16k kept (crossover 4.15 kHz) (38)
#   C4 = 1 / (2 pi x R3 x fBW/10) = 126 nF. 120 nF in 0402 X7R was not in stock at Mouser on 2026-12-01, so
#     100 nF is fitted: the zero moves from 420 Hz to 504 Hz, still eight times below the crossover     (39)
#   C5 = 1 / (2 pi x R3 x 100 x fBW) = 126 pF -> 120 pF  (pole at 100 x the bandwidth, as in the example; 34)
# R20 = R3, C13 = C4, C14 = C5. Checked 2026-12-01 against the chosen C18; not measured on a board.
R('R20', '3.16k', 'BOOST_COMP', 'BOOST_COMP_RC', G, note='CALC for 12 V out, see the comment above; holds with the 0.34 ohm ESR of C18')
R('R21', '100k', 'BOOST_EN', 'GND', G, note='12 V off at boot and in sleep')
C('C10', '10u', 'VBOOST_IN', 'GND', G, 'Cap 10uF 10V X5R 0603', fp=C0603, note='boost input cap, behind Q4')
C('C11', '100n', 'VBOOST_IN', 'GND', G, 'Cap 100nF 16V X7R 0402')
C('C12', '47n', 'BOOST_SS', 'GND', G, 'Cap 47nF 16V X7R 0402')
C('C13', '100n', 'BOOST_COMP_RC', 'GND', G, 'Cap 100nF 16V X7R 0402', note='CALC 126 nF; 100 nF fitted (stock), see the comment above')
C('C14', '120p', 'BOOST_COMP', 'GND', G, 'Cap 120pF 50V C0G 0402', note='CALC, with R20')
for _r in ('C15', 'C16', 'C17'):
    C(_r, '4.7u', '+12V', 'GND', G, 'Cap 4.7uF 50V X7R 1210', fp=C1210)

# ---- Stepper driver (TMC2209, VALUES[U2]) ---------------------------------------------------------
G = 'Stepper driver'
IC('U2', 'TMC2209-LA', {'VS': '+12V', 'VCC_IO': '+3V3', 'GND': 'GND', '5VOUT': 'DRV_5V', 'VCP': 'DRV_VCP',
                         'CPO': 'DRV_CPO', 'CPI': 'DRV_CPI', 'CLK': 'GND', 'MS1_AD0': 'GND', 'MS2_AD1': 'GND',
                         'ENN': 'DRV_EN', 'STEP': 'STEP', 'DIR': 'DIR', 'DIAG': 'DRV_DIAG',
                         'PDN_UART': 'DRV_UART_RX', 'BRA': 'DRV_BRA', 'BRB': 'DRV_BRB',
                         'OA1': 'MOT_A1', 'OA2': 'MOT_A2', 'OB1': 'MOT_B1', 'OB2': 'MOT_B2'}, G,
   nc=['SPREAD', 'STDBY', 'VREF', 'INDEX', 'NC'],
   note='SPREAD, STDBY, VREF open as in VALUES[U2]; the optional 470 pF on the motor outputs is not fitted')
P('J2', 'MOTOR', KICAD['J2']['symbol'], KICAD['J2']['footprint'],
  {1: 'MOT_A1', 2: 'MOT_A2', 3: 'MOT_B1', 4: 'MOT_B2'}, G, mpn=_MAIN['J2']['mpn'], mfr='JST', desc='motor, JST XH 4')
R('R22', '0R22', 'DRV_BRA', 'GND', G, desc='Resistor 0.22 ohm 1% 1206 0.5 W, low inductance', fp=R1206)
R('R23', '0R22', 'DRV_BRB', 'GND', G, desc='Resistor 0.22 ohm 1% 1206 0.5 W, low inductance', fp=R1206)
R('R24', '1k', 'DRV_UART_TX', 'DRV_UART_RX', G, note='TMC2209 figure 4.1, p. 20')
R('R25', '10k', '+3V3', 'DRV_EN', G)
P('C18', '100u', 'Device:C_Polarized', 'Capacitor_SMD:CP_Elec_6.3x7.7', {1: '+12V', 2: 'GND'}, G,
  mpn='EEE-FK1E101XP', mfr='Panasonic', desc='Cap 100uF 25V aluminium electrolytic, 6.3 x 7.7 mm, ESR 0.34 ohm',
  note='CHOICE: type, 25 V rating and can size. Mouser stock 2026-12-01: 47,580 (EEE-FK1E101P is the 8 x 6.2 mm can: wrong footprint)')
C('C19', '100n', '+12V', 'GND', G, 'Cap 100nF 50V X7R 0603', fp=C0603)
C('C20', '100n', 'DRV_VCP', '+12V', G, 'Cap 100nF 16V X7R 0402')
C('C21', '22n', 'DRV_CPO', 'DRV_CPI', G, 'Cap 22nF 50V X7R 0402')
C('C22', '2.2u', 'DRV_5V', 'GND', G, 'Cap 2.2uF 10V X5R 0603', fp=C0603)
C('C23', '100n', '+3V3', 'GND', G, 'Cap 100nF 16V X7R 0402')

# ---- Load cell ADC (ADS1232, VALUES[U3]) ----------------------------------------------------------
G = 'Load cell ADC'
IC('U3', 'ADS1232IPW', {'DVDD': '+3V3', 'DGND': 'GND', 'AVDD': '+3V0A', 'AGND': 'GND', 'REFP': '+3V0A',
                         'REFN': 'GND', 'CLKIN': 'GND', 'TEMP': 'GND', 'GAIN0': '+3V3', 'GAIN1': '+3V3',
                         'A0': 'SCALE_A0', 'SPEED': 'SCALE_SPEED', 'PDWN': 'SCALE_PDWN', 'SCLK': 'SCALE_SCLK',
                         'DRDY/DOUT': 'SCALE_DOUT', 'CAP_A': 'ADC_CAP_A', 'CAP_B': 'ADC_CAP_B',
                         'AINP1': 'ADC_IN1_P', 'AINN1': 'ADC_IN1_N', 'AINP2': 'ADC_IN2_P', 'AINN2': 'ADC_IN2_N'},
   G, nc=['XTAL2'],
   note='GAIN0 and GAIN1 tied to DVDD (+3V3) as in ADS1232 figure 8-1, p. 28; separate analog ground is a layout matter')
# J3/J4 pin order is a CHOICE (no order in the design yet): 1 E+, 2 A+, 3 A-, 4 E-. OPEN with the load cell adapter.
P('J3', 'LOADCELL1', KICAD['J3']['symbol'], KICAD['J3']['footprint'],
  {1: '+3V0A', 2: 'LC1_P', 3: 'LC1_N', 4: 'GND'}, G, mpn=_MAIN['J3']['mpn'], mfr='JST', desc='load cell 1 (jar)',
  note='CHOICE: pin order E+, A+, A-, E-')
P('J4', 'LOADCELL2', KICAD['J4']['symbol'], KICAD['J4']['footprint'],
  {1: '+3V0A', 2: 'LC2_P', 3: 'LC2_N', 4: 'GND'}, G, mpn=_MAIN['J4']['mpn'], mfr='JST', desc='load cell 2 (optional)',
  note='CHOICE: pin order E+, A+, A-, E-')
# Input filters: the datasheet gives no values (p. 28 only asks for matched time constants), so these are a CHOICE.
for _r, _a, _b in (('R26', 'LC1_P', 'ADC_IN1_P'), ('R27', 'LC1_N', 'ADC_IN1_N'),
                   ('R28', 'LC2_P', 'ADC_IN2_P'), ('R29', 'LC2_N', 'ADC_IN2_N')):
    R(_r, '100R', _a, _b, G, note='CHOICE: input filter value')
C('C27', '100n', 'ADC_IN1_P', 'ADC_IN1_N', G, 'Cap 100nF 50V X7R 0805', fp=C0805, note='CHOICE: input filter value')
C('C28', '100n', 'ADC_IN2_P', 'ADC_IN2_N', G, 'Cap 100nF 50V X7R 0805', fp=C0805, note='CHOICE: input filter value')
R('R30', '100k', 'LC2_P', 'GND', G, note='keeps an empty J4 from floating (VALUES[U3])')
R('R31', '100k', 'LC2_N', 'GND', G, note='keeps an empty J4 from floating (VALUES[U3])')
R('R32', '10k', 'SCALE_PDWN', 'GND', G)
C('C24', '100n', 'ADC_CAP_A', 'ADC_CAP_B', G, 'Cap 100nF 50V X7R 0805', fp=C0805)
C('C25', '100n', '+3V0A', 'GND', G, 'Cap 100nF 16V X7R 0402', note='AVDD, tight to pin 18')
C('C26', '100n', '+3V3', 'GND', G, 'Cap 100nF 16V X7R 0402', note='DVDD, tight to pin 1')

# ---- Load cell adapter on the snap-off tab (see TAB in the layout section) --------------------------
G = 'Load cell adapter (snap-off tab)'
P('J7', 'CELL', KICAD['J3']['symbol'], KICAD['J3']['footprint'], {1: 'TAB_EP', 2: 'TAB_AP', 3: 'TAB_AN', 4: 'TAB_EN'}, G,
  mpn=_MAIN['J3']['mpn'], mfr='JST', desc='load cell adapter, cable to CELL 1', note='same pin order as J3: 1 E+, 2 A+, 3 A-, 4 E-')
for _r, _n, _lab in (('W1', 'TAB_EP', 'E+'), ('W2', 'TAB_AP', 'A+'), ('W3', 'TAB_AN', 'A-'), ('W4', 'TAB_EN', 'E-')):
    P(_r, _lab, 'Connector:TestPoint', 'TestPoint:TestPoint_THTPad_D2.0mm_Drill1.0mm', {1: _n}, G, desc='solder hole for a load cell lead, 1.0 mm',
      bom=False, note='the cell lead for %s is soldered here' % _lab)

# ---- Controller (ESP32-S3-MINI-1, VALUES[U1]) -----------------------------------------------------
G = 'Controller'
_u1 = {'3V3': '+3V3', 'EN': 'EN', 'GND': 'GND', 'GPIO0': 'BOOT'}
_u1.update({'GPIO%d' % g: n for n, g in GPIO.items()})
IC('U1', 'ESP32-S3-MINI-1-N8', _u1, G, nc=[k for k in PINS['U1'] if k not in _u1],
   note='GPIO3, 45, 46 and every unused GPIO left open (VALUES[U1])')
R('R33', '10k', '+3V3', 'EN', G, note='ESP32-S3-MINI-1 datasheet p. 41')
C('C29', '1u', 'EN', 'GND', G, 'Cap 1uF 10V X7R 0603', fp=C0603, note='ESP32-S3-MINI-1 datasheet p. 41')
C('C30', '22u', '+3V3', 'GND', G, 'Cap 22uF 6.3V X5R 0805', fp=C0805)
C('C31', '100n', '+3V3', 'GND', G, 'Cap 100nF 16V X7R 0402')
# Left over from the I2C plan: the footprints stay (no routing moved) but the parts are not fitted in SPI mode.
R('R34', '4.7k', '+3V3', 'OLED_MOSI', G, note='DNP: only for I2C mode'); R('R35', '4.7k', '+3V3', 'OLED_SCK', G, note='DNP: only for I2C mode')
DNP = {'R34', 'R35'}
for _r, _v, _n in (('TP1', 'EN', 'EN'), ('TP2', 'GND', 'GND'), ('TP3', 'BOOT', 'BOOT'), ('TP4', 'GND', 'GND')):
    P(_r, _v, 'Connector:TestPoint', TP15, {1: _n}, G, desc='test pad 1.5 mm', bom=False,
      note='reset pads = TP1 + TP2, boot pads = TP3 + TP4 (short each pair with tweezers)')

# ---- Screen and knob ------------------------------------------------------------------------------
# Waveshare wiki, https://www.waveshare.com/wiki/2.42inch_OLED_Module (read 2026-12-01), "PIN Function" and
# "Hardware Configuration": functions VCC, GND, DIN, CLK, CS, DC, RST. I2C mode needs the two 0R resistors
# on the back of the module moved from the SPI to the I2C position; then DIN = SDA, CLK = SCL, CS is "NC"
# and DC selects the address (low = 0x3C, high = 0x3D). J5 follows the wiki's order with DC and CS at GND.
# OPEN: the wiki does not say which end of the module's connector is pin 1, nor the connector series, and
# its photos show a cable with loose single wires on the far end, so the J5 header type (Molex PicoBlade)
# and the cable that mates with it are not confirmed.
G = 'Screen and knob'
P('J5', 'OLED', KICAD['J5']['symbol'], KICAD['J5']['footprint'],
  {1: '+3V3', 2: 'GND', 3: 'OLED_MOSI', 4: 'OLED_SCK', 5: 'GND', 6: 'OLED_DC', 7: 'OLED_RST'}, G,
  mpn=_MAIN['J5']['mpn'], mfr='Molex', desc='screen cable, 7 pin',
  note='4-wire SPI, the mode the module ships in: 1 VCC, 2 GND, 3 DIN (MOSI), 4 CLK (SCK), 5 CS (to GND: the only device on the bus), 6 DC, 7 RES. Waveshare lists the connector as MX1.25 7Pin. Pin 1 end OPEN')
P('SW1', 'PEC11R-4215F-S0024', KICAD['SW1']['symbol'], KICAD['SW1']['footprint'],
  {'A': 'ENC_A_RAW', 'B': 'ENC_B_RAW', 'C': 'GND', 'S1': 'ENC_SW_RAW', 'S2': 'GND'}, G,
  mpn=_MAIN['SW1']['mpn'], mfr='Bourns', desc='rotary encoder with push switch')
# Bourns PEC11R datasheet p. 3, "Suggested Filter Circuit": 10k pull-up, 10k in series, 0.01 uF to ground
# on terminals A and B. The same network on the push switch is a CHOICE. Pull-ups go to +3V3, not 5 V.
for _i, _n in enumerate(('ENC_A', 'ENC_B', 'ENC_SW')):
    R('R%d' % (36 + _i), '10k', '+3V3', _n + '_RAW', G)
    R('R%d' % (39 + _i), '10k', _n + '_RAW', _n, G)
    C('C%d' % (32 + _i), '10n', _n, 'GND', G, 'Cap 10nF 16V X7R 0402')

# Manufacturer part numbers for the passives, by description (2026-12-01). stock = Mouser, read that day
# from the product or search page; Digi-Key cannot be read by script. Where the part differs from the
# description (a higher voltage, another tolerance) the description is replaced by `desc`.
_Y = 'RC0402FR-07%sL'
PASSIVES = {
    'Resistor 10k 1% 0402': ('Yageo', _Y % '10K', 18302646), 'Resistor 100k 1% 0402': ('Yageo', _Y % '100K', 14990708),
    'Resistor 1k 1% 0402': ('Yageo', _Y % '1K', 7884543), 'Resistor 1.24k 1% 0402': ('Yageo', _Y % '1K24', 16125),
    'Resistor 1.2M 1% 0402': ('Yageo', _Y % '1M2', 1757094), 'Resistor 1.78k 1% 0402': ('Yageo', _Y % '1K78', 402182),
    'Resistor 100R 1% 0402': ('Yageo', _Y % '100R', 10449752), 'Resistor 150k 1% 0402': ('Yageo', _Y % '150K', 459519),
    'Resistor 3.16k 1% 0402': ('Yageo', _Y % '3K16', 449202), 'Resistor 4.7M 1% 0402': ('Yageo', _Y % '4M7', 116516),
    'Resistor 4.7k 1% 0402': ('Yageo', _Y % '4K7', 4152807), 'Resistor 5.1k 1% 0402': ('Yageo', _Y % '5K1', 1709264),
    'Resistor 511k 1% 0402': ('Yageo', _Y % '511K', 188996), 'Resistor 68k 1% 0402': ('Yageo', _Y % '68K', 455952),
    'Resistor 86.6k 1% 0402': ('Yageo', _Y % '86K6', 607556), 'Resistor 91k 1% 0402': ('Yageo', _Y % '91K', 204343),
    'Resistor 78.7k 1% 0402': ('Walsin', 'WR04X7872FTL', 167710),      # Yageo RC0402FR-0778K7L showed no stock
    'Resistor 0.22 ohm 1% 1206 0.5 W, low inductance': ('Panasonic', 'ERJ-8BQFR22V', 68384, 'Resistor 0.22 ohm 1% 1206 0.5 W, current sense'),
    'Cap 100nF 16V X7R 0402': ('Murata', 'GRM155R71C104KA88D', 2615669),
    'Cap 100nF 50V X7R 0603': ('Murata', 'GCM188R71H104KA57D', 1240000),
    'Cap 10nF 16V X7R 0402': ('Murata', 'GRM155R71H103KA88D', 58824, 'Cap 10nF 50V X7R 0402'),
    'Cap 10uF 10V X5R 0603': ('Murata', 'GRM188R61C106MA73D', 1302908, 'Cap 10uF 16V X5R 0603 20%'),
    'Cap 120pF 50V C0G 0402': ('Murata', 'GRM1555C1H121JA01D', 246513),
    'Cap 1uF 10V X7R 0603': ('Murata', 'GCJ188R71E105KA01D', 294089, 'Cap 1uF 25V X7R 0603'),
    'Cap 1uF 25V X5R 0603': ('Murata', 'GCJ188R71E105KA01D', 294089, 'Cap 1uF 25V X7R 0603'),
    'Cap 2.2uF 10V X5R 0603': ('Murata', 'GRM188R61H225KE11D', 156588, 'Cap 2.2uF 50V X5R 0603'),
    'Cap 22nF 50V X7R 0402': ('Murata', 'GRM155R71H223KA12J', 15547),
    'Cap 22uF 6.3V X5R 0805': ('Samsung', 'CL21A226KQCLRNC', 47502),
    'Cap 4.7uF 10V X5R 0603': ('Taiyo Yuden', 'LMK107BJ475KAHT', 122857),
    'Cap 4.7uF 50V X7R 1210': ('Murata', 'GRM32ER71H475KA88K', 24448),
    'Cap 47nF 16V X7R 0402': ('Murata', 'GRM155R71C473KA01J', 227919),
    # C24 (across the ADC's CAP pins), C27 and C28 (across each load cell input pair, after the 100 ohm
    # resistors). C0G was the first choice because X7R is slightly microphonic and its value moves with
    # voltage. No 100 nF C0G in 0805 was in stock at Mouser on 2026-12-01 (Murata GRM21, TDK C2012, KEMET
    # C0805C104, Samsung CL21C all searched). X7R is acceptable here: the voltage across each is millivolts
    # DC, so the voltage coefficient does not matter, and all three sit across a differential pair filtered
    # at 8 Hz by the ADC. What is left is some vibration pickup while the motor runs: to be judged on the
    # first board. If it shows, a 1206 C0G (Murata GRM31C5C1H104JA01K) needs the three footprints changed.
    'Cap 100nF 50V X7R 0805': ('Kyocera AVX', '08055C104KAT2A', 5546185),
}
for _c in COMPONENTS:
    if not _c['mpn'] and _c['desc'] in PASSIVES:
        _p = PASSIVES[_c['desc']]
        _c['mfr'], _c['mpn'] = _p[0], _p[1]
        _c['note'] = (_c['note'] + '. ' if _c['note'] else '') + ('Mouser stock 2026-12-01: %s' % format(_p[2], ',') if _p[2] else 'stock NOT confirmed')
        if len(_p) > 3: _c['desc'] = _p[3]
    _c['dnp'] = _c['ref'] in DNP
assert all(c['mpn'] or not c['bom'] for c in COMPONENTS), [c['ref'] for c in COMPONENTS if c['bom'] and not c['mpn']]

# Parts that are not soldered to the board. 'bom' = PCBWay buys it with the rest and ships it loose (or
# fits it, see the note); 'outside' = bought by hand.
EXTERNAL = [
    dict(item='Load cell', mpn='SEN-14728', mfr='SparkFun', how='outside', qty=1,
         desc='TAL221 mini straight bar load cell, 500 g, four flying leads (110 mm, bare ends)',
         note='Kingpin 2026-12-03: bought by him, not by PCBWay, and not soldered to the tab. He crimps a JST PH '
              '4-way plug onto the leads: pin 1 red E+, 2 green A+, 3 white A-, 4 black E- (colours from the '
              'SparkFun product page, read 2026-12-03). The tab stays on the board as a solder fallback. '
              'The 1 kg sibling was not confirmed'),
    dict(item='Load cell cable', mpn='made by hand', mfr='', how='outside', qty=1,
         desc='JST PH 4-circuit extension, pin 1 to pin 1, about 150 mm (the cell\'s own PH plug to CELL 1, J3)',
         note='made by Kingpin from a PH crimp kit; the cell\'s own leads are 110 mm and do not reach. '
              'A cable that reverses the pins must not be used'),
    dict(item='Screen cable', mpn='15134-0701', mfr='Molex', how='outside', qty=1,
         desc='PicoBlade 7-circuit cable assembly, socket to socket, 100 mm',
         note='Mouser stock 2026-12-01: 2,294 (150 mm 15134-0702: 1,981). Whether it wires pin 1 to pin 1 or reversed '
              'must be checked against the module in hand before boards are ordered'),
    dict(item='Screen', mpn='2.42inch OLED Module', mfr='Waveshare', how='outside', qty=1,
         desc='2.42 in OLED, SSD1309, 128 x 64, used in 4-wire SPI mode as shipped', note='not in hand yet (2026-12-01)'),
    dict(item='Motor', mpn='17HS08-1004S', mfr='StepperOnline', how='outside', qty=1,
         desc='NEMA 17 stepper, 20 mm long, 1.0 A per phase', note='confirmed by Kingpin 2026-12-01; needs a JST XH 4 plug for J2'),
    dict(item='Battery', mpn='18650 Li-ion cell, unprotected flat or button top', mfr='any', how='outside', qty=1,
         desc='one cell for the Keystone 1043 holder; plus end to the marked end', note='not chosen'),
]

# Nets that need a PWR_FLAG in the schematic: fed through a connector, a fuse, a diode or a resistor.
# VBAT needs none: the KiCad symbol types U4.BAT as a power output.
POWER_FLAGS = ['GND', 'VBUS', 'BAT_N', 'PROT_VCC', '+12V', 'VBOOST_IN']

# Things in the circuit that look wrong or risky (2026-12-01). Not fixed here: each needs a decision.
RISKS = [
    'Motor power is capped by the battery path, not by the boost. The TPS55340 can give 1.18 A at 12 V from '
    '3.3 V (minimum 5.25 A switch limit, equations 14 and 16 with 85 percent efficiency), but that needs about '
    '5 A from the cell. The DW01A trips at 150 mV (120 to 180) across the two FS8205A FETs (25 mOhm max each at '
    '4.5 V gate, 35 at 2.5 V): about 2.5 A typical, 1.7 A worst case. The BQ24074 also treats VBAT - VOUT above '
    '250 mV (200 to 300) as a short while USB is present, and its BAT pin is rated 4.5 A. So count on 0.4 A at '
    '12 V (4.8 W) guaranteed and about 0.6 A (7 W) typical at 3.3 V.',
    'TMC2209 with its supply switched off but VCC_IO, STEP, DIR, ENN and UART still at 3.3 V: not checked in '
    'its datasheet. Firmware should drive those pins low before dropping BOOST_EN.',
    'Q2 and Q4 gate leakage is specified only as 10 uA max at 8 V; at 4 V it is expected to be far lower, but '
    'the standing drain of the reverse-cell circuit (1.7 uA calculated) is not guaranteed by it.',
    'USB input: the board starts at 500 mA and firmware can select 1.3 A, but CC is still not read (no free '
    'ADC1 pin), so firmware cannot tell a 1.5 A source from a 500 mA port.',
    'Boost compensation assumes 0.3 ohm ESR for C18, which has no part number yet.',
    'D3/D4 and the 10k pull-ups load /CHG and /PGOOD from +3V3 (about 1.3 mA each when low).',
    'LP5907 runs with 0.3 V headroom from +3V3; the ADC reference is ratiometric, so this is tolerable.',
    'J5 header type and pin 1 end are not confirmed against the Waveshare module (see the note above J5).',
    'D1 (Bourns SMAJ5.0A) had only 176 at Mouser on 2026-12-01; SMAJ5.0A-Q had 8,126 but its datasheet was not read.',
    'Digi-Key stock could not be read (its site blocks automated access); all stock figures here are Mouser.',
]

def all_nets():
    s = set()
    for p in COMPONENTS: s.update(p['nets'].values())
    return sorted(s)


# =====================================================================================================
# Board layout (2026-12-01). Millimetres, seen from the FRONT (screen side), origin bottom-left, y up.
# Everything is on the REAR except SW1. FIXED gives the big parts by hand; CLUSTERS gives each functional
# block a rectangle on the rear, and gen_place.py packs that block's small parts into it, each as close as
# it can get to the pins it connects to. The result is frozen in placement.py, which gen_pcb.py reads.
# 'at' is where the footprint's courtyard centre goes unless 'anchor' names a point of the footprint
# (footprint coordinates, mm) to put there instead. 'rot' is the KiCad orientation in degrees.
# =====================================================================================================
SHEET_ORIGIN = (100.0, 100.0)        # where the board's top-left corner sits on the KiCad sheet

# Cable notch for the screen: J5 is on the rear and the OLED module is in front, so the 7-wire cable
# wraps around the right-hand edge through this notch (x from the edge inwards, y range).
NOTCH = dict(depth=2.5, y0=29.0, y1=42.0)

OLED_AREA = dict(x0=9.25, x1=70.75, y0=29.5, y1=69.0)      # front face, kept clear of parts
# Antenna end of U1 at the left edge, low down, as far from the 18650 holder as the board allows (the
# cell is 20 mm above the module). No copper on any layer inside this rectangle. The module footprint
# also carries Espressif's own keep-out: the 5 mm strip along the left edge from y 0 to 39.5 stays empty.
ANT_KEEPOUT = dict(x0=0.0, x1=5.0, y0=7.0, y1=26.6)      # x1 stops just short of the module's first pad row (5.15)
ANT_FLANK = dict(x0=0.0, x1=5.3, y0=0.0, y1=39.8)

FIXED = {
    'SW1': dict(at=(40.0, 14.0), rot=0, side='F', anchor=(7.5, 2.5)),   # shaft centre (PEC12R footprint: midway between the lugs)
    'BT1': dict(at=(40.0, 72.5), rot=0, side='B'),      # across the top; body y 62.15 to 82.85, clear of the M3 holes
    'U1':  dict(at=(10.25, 16.8), rot=90, side='B', anchor='body'),     # antenna at the left edge
    'J1':  dict(at=(27.4, 3.6), rot=0, side='B'),       # USB-C, opening off the bottom edge
    'J6':  dict(at=(14.0, 58.4), rot=0, side='B'),      # internal spare USB plug, top left under the holder
    'J2':  dict(at=(41.2, 3.0), rot=0, side='B'),       # 1 mm nearer the edge than first placed: clear of the knob's lower mounting lug
    'J3':  dict(at=(55.5, 3.4), rot=0, side='B'),
    'J4':  dict(at=(67.5, 3.4), rot=0, side='B'),
    'J5':  dict(at=(74.6, 35.5), rot=90, side='B'),     # beside the cable notch
    # Third floor plan (2026-12-01), on the 80 x 90 board. The first two packed charger, 3.3 V converter,
    # driver and boost into the left centre of a 72 mm board and could not be routed. Now: 3.3 V converter
    # beside the module, driver in the centre above the knob, boost above the driver, charger on the right
    # (linear, quiet, above the scale), battery protection top right beside the cell's plus terminal.
    'U6':  dict(at=(26.4, 11.6), rot=0, side='B'),
    'L1':  dict(at=(27.9, 22.0), rot=0, side='B'),      # clear of the knob's through-hole pins at x = 32.5
    'U2':  dict(at=(35.5, 30.0), rot=0, side='B'),
    # charge-pump capacitors hard against U2 pins 4 to 6 (CPO, CPI, VCP); the packer left them 6 to 7 mm away
    'C20': dict(at=(39.6, 28.05), rot=90, side='B'),
    'C21': dict(at=(39.6, 29.95), rot=90, side='B'),
    'C18': dict(at=(46.0, 31.5), rot=0, side='B'),
    'U5':  dict(at=(41.5, 49.0), rot=0, side='B'),
    'L2':  dict(at=(29.0, 54.5), rot=0, side='B'),
    'D2':  dict(at=(50.0, 56.5), rot=0, side='B'),
    'U4':  dict(at=(62.5, 33.5), rot=0, side='B'),
    'U3':  dict(at=(62.0, 16.5), rot=0, side='B'),
    'U7':  dict(at=(72.5, 21.0), rot=0, side='B'),
    'Q1':  dict(at=(66.0, 58.0), rot=0, side='B'),
    'U9':  dict(at=(61.0, 52.0), rot=0, side='B'),
    'Q2':  dict(at=(71.5, 52.5), rot=0, side='B'),
}

# Snap-off load cell adapter: a 12 x 22 mm tab on the right-hand edge, above the cable notch, joined by two
# bridges with a row of small holes ("mouse bites") along the break line. It goes in the base beside the load
# cell: the cell's four leads are soldered to the holes W1 to W4 and a JST PH cable runs from J7 to CELL 1
# (J3) on the main board. J7 has J3's pin order (1 E+, 2 A+, 3 A-, 4 E-), so the cable must join pin 1 to pin 1.
# No lever or spring terminal is fitted: none was chosen and checked for this tab (2026-12-01).
# The tab is on the right, not the top: 80 x 104 mm crosses PCBWay's 100 mm price step (104.76 USD against
# 62.04 USD for five boards with ENIG, instant quote 2026-12-01); 94 x 90 mm stays under it.
# Tab coordinates: u runs down the edge from the tab's top corner (0 to 22), v outwards from the tab's inner
# edge (0 to 12). tab_xy turns them into board coordinates.
TAB = dict(x0=82.0, x1=94.0, y0=58.0, y1=80.0, gap=2.0,   # the tab; the board's right edge is x = 80
           bridges=[(2.0, 5.0), (17.0, 20.0)],           # u ranges of the two bridges across the slot
           bite_d=0.5, bite_pitch=0.8,                   # hole row on the break line (x = 80)
           tie_holes=[(15.5, 9.6), (19.5, 9.6)], tie_d=2.5)   # (u, v): for a cable tie around the cell's leads
def tab_xy(u, v): return (TAB['x0'] + v, TAB['y1'] - u)
FIXED.update({
    'J7': dict(at=tab_xy(11.0, 4.0), rot=90, side='B', anchor=(0, 0)),       # pin 1 at u 11, pin 4 at u 17
    'W1': dict(at=tab_xy(2.5, 9.5), rot=0, side='B', anchor=(0, 0)), 'W2': dict(at=tab_xy(5.5, 9.5), rot=0, side='B', anchor=(0, 0)),
    'W3': dict(at=tab_xy(8.5, 9.5), rot=0, side='B', anchor=(0, 0)), 'W4': dict(at=tab_xy(11.5, 9.5), rot=0, side='B', anchor=(0, 0)),
})
OVERALL = dict(w=TAB['x1'], h=BOARD['h'])               # 94 x 90 mm with the tab attached

# name: rectangle (x0, y0, x1, y1) and the COMPONENTS groups whose remaining parts go there.
CLUSTERS = [
    ('usb',      (7.2, 0.7, 21.8, 7.5),    ['USB-C input and ESD']),
    ('buck',     (23.0, 7.0, 33.4, 26.5),  ['3.3 V buck-boost']),
    ('logic',    (7.2, 24.8, 23.0, 54.0),  ['Controller']),
    ('driver',   (21.5, 22.0, 52.0, 39.0), ['Stepper driver']),
    ('boost',    (21.5, 39.0, 57.0, 61.6), ['12 V motor boost']),
    ('knob',     (29.5, 7.6, 50.5, 21.9),  ['Screen and knob']),
    ('scale',    (50.5, 7.6, 79.4, 23.5),  ['Load cell ADC', '3.0 V analog supply']),
    ('charger',  (52.5, 24.0, 72.2, 45.0), ['Charger and power path']),
    ('battery',  (57.5, 45.0, 79.4, 61.6), ['Battery, protection, battery sense']),
]

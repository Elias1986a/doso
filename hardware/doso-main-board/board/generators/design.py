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

BOARD = dict(w=80.0, h=72.0, thickness=1.6, layers=4,
             holes=[(3.5, 3.5), (76.5, 3.5), (3.5, 68.5), (76.5, 68.5)], hole_d=3.2)

# Decisions by Kingpin, 2026-11-30
DECISIONS = dict(
    assembly='PCBWay turnkey, bare chips, nothing to solder',
    motors=1, power_button='press-and-hold on the knob (deep sleep, wake on ENC_SW)',
    battery='18650 in a holder on the rear', screen='Waveshare 2.42in OLED, SSD1309, 128x64, I2C, 7-pin cable',
    scale='load cell in the base under the jar; two inputs on the board',
)

# ESP32-S3-MINI-1 GPIO plan. Avoids strapping pins 0, 3, 45, 46 and USB pins 19, 20.
GPIO = {
    'BAT_SENSE': 1,    # ADC1, battery through a 2:1 divider
    'CHG_STAT': 2,     # charger /CHG, open drain, pull-up to 3V3
    'SCALE_DOUT': 4, 'SCALE_SCLK': 5, 'SCALE_SPEED': 6, 'SCALE_PDWN': 7, 'SCALE_A0': 15,
    'I2C_SDA': 8, 'I2C_SCL': 9, 'OLED_RST': 40,
    'ENC_A': 10, 'ENC_B': 11, 'ENC_SW': 12,   # ENC_SW is an RTC pin: wakes the board from deep sleep
    'STEP': 13, 'DIR': 14, 'DRV_EN': 16, 'DRV_UART_TX': 17, 'DRV_UART_RX': 18, 'DRV_DIAG': 21,
    'BOOST_EN': 38,    # 12 V motor supply on only while dosing
    'USB_PGOOD': 39,   # charger /PGOOD: USB power present
    'USB_DM': 19, 'USB_DP': 20,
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
    dict(ref='BT1', mpn='Keystone 1042 or 1043', mfr='Keystone', role='18650 holder', stock='2026-12-01: 1043 (through-hole) Arrow 5100, Newark 3375; 1042 (SMD) Arrow 1600; no Digi-Key/Mouser row on Octopart'),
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
    'VBAT':   ['BT1.+ through protection (DW01A + FS8205A, or protected cell)', 'U4.BAT', 'BAT_SENSE divider top'],
    'VSYS':   ['U4.OUT', 'U5.VIN', 'U6.VIN', 'bulk cap'],
    '+3V3':   ['U6.VOUT', 'U1.3V3', 'U2.VCC_IO', 'U3.DVDD', 'U7.IN', 'J5.VCC', 'pull-ups'],
    '+3V0A':  ['U7.OUT', 'U3.AVDD', 'U3.REFP', 'J3.E+', 'J4.E+'],
    '+12V':   ['U5 output via inductor + Schottky', 'U2.VS', '100uF + 100nF at U2'],
    'GND':    ['everything; analog return joined to the plane under U3 only'],
    # charger straps (values from the BQ24074 datasheet tables)
    'CHG_STAT':  ['U4./CHG', 'U1.GPIO2', 'LED'], 'USB_PGOOD': ['U4./PGOOD', 'U1.GPIO39', 'LED'],
    # USB data
    'USB_DP': ['J1.DP1', 'J1.DP2', 'U8', 'U1.GPIO20'], 'USB_DM': ['J1.DN1', 'J1.DN2', 'U8', 'U1.GPIO19'],
    # motor
    'STEP': ['U1.GPIO13', 'U2.STEP'], 'DIR': ['U1.GPIO14', 'U2.DIR'],
    'DRV_EN': ['U1.GPIO16', 'U2.ENN', '10k pull-up: motor off at boot'],
    'DRV_UART': ['U2.PDN_UART', 'U1.GPIO18 direct', 'U1.GPIO17 through 1k'],
    'DRV_DIAG': ['U2.DIAG', 'U1.GPIO21'],
    'BOOST_EN': ['U1.GPIO38', 'U5.EN', 'pull-down: 12 V off at boot and in sleep'],
    'MOT_A1': ['U2.OA1', 'J2.1'], 'MOT_A2': ['U2.OA2', 'J2.2'], 'MOT_B1': ['U2.OB1', 'J2.3'], 'MOT_B2': ['U2.OB2', 'J2.4'],
    # scale
    'SCALE_DOUT': ['U3.DRDY/DOUT', 'U1.GPIO4'], 'SCALE_SCLK': ['U3.SCLK', 'U1.GPIO5'],
    'SCALE_SPEED': ['U3.SPEED', 'U1.GPIO6'], 'SCALE_PDWN': ['U3.PDWN', 'U1.GPIO7'], 'SCALE_A0': ['U3.A0', 'U1.GPIO15'],
    'LC1_P': ['J3.A+', 'RC filter', 'U3.AINP1'], 'LC1_N': ['J3.A-', 'RC filter', 'U3.AINN1'],
    'LC2_P': ['J4.A+', 'RC filter', 'U3.AINP2'], 'LC2_N': ['J4.A-', 'RC filter', 'U3.AINN2'],
    # screen and knob
    'I2C_SDA': ['U1.GPIO8', 'J5.DIN/SDA', '4.7k pull-up'], 'I2C_SCL': ['U1.GPIO9', 'J5.CLK/SCL', '4.7k pull-up'],
    'OLED_RST': ['U1.GPIO40', 'J5.RST'],
    'ENC_A': ['SW1.A', 'U1.GPIO10', 'RC'], 'ENC_B': ['SW1.B', 'U1.GPIO11', 'RC'], 'ENC_SW': ['SW1.SW', 'U1.GPIO12', 'RC'],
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
           'SPEED: GPIO6 (high = 80 SPS, low = 10 SPS)',
           'CLKIN to GND: internal oscillator; XTAL2 unconnected',
           'TEMP to GND; A0: GPIO15 (0 = cell 1, 1 = cell 2)',
           'CAP_A to CAP_B: 100nF C0G',
           'AVDD 100nF X7R, DVDD 100nF X7R, both tight to the pins',
           'REFP = +3V0A, REFN = AGND (ratiometric with the cell excitation)',
           'input RC filters optional; if fitted, matched time constants, C0G caps',
           'unused channel 2 inputs: 100k each to GND so an empty J4 does not float (CALC choice; the '
           'datasheet example grounds unused inputs)',
           'PDWN: hold low until supplies are stable +10us, then high 26us, low 26us, high. 10k pulldown.',
           'AVDD and DVDD 2.7 to 5.3 V: AVDD = 3.0 V, DVDD = 3.3 V'],
    'U4': ['ISET 1.78k 1%: 500 mA charge (CALC, K = 890, spread 797 to 975)',
           'ILIM 1.24k 1%: 1.3 A input limit (CALC, K = 1610)',
           'EN2 = high, EN1 = low: input limit set by ILIM. EN2 pull-up to IN-derived logic or 3V3, EN1 to GND.',
           'TMR unconnected: default timers (30 min precharge, 5 h charge)',
           'ITERM unconnected: terminate at 10 percent of charge current',
           'TS: 10k to VSS (no thermistor in an 18650 holder)',
           '/CE to GND: charging enabled',
           '/CHG and /PGOOD: open drain, 10k pull-ups to 3V3',
           'IN 1uF (1 to 10uF), OUT 4.7uF (4.7 to 47uF), BAT 4.7uF (4.7 to 47uF)',
           'OUT = 4.4 V typ on USB, battery voltage otherwise. IN works to 10.2 V, survives 28 V.'],
    'U5': ['12 V: R_top 86.6k, R_bottom 10k (Vref 1.229 V; gives 11.87 V CALC)',
           'FREQ 78.7k: 600 kHz',
           'SS 47nF; COMP 2.55k + 100nF in series, 100pF in parallel (the 24 V example values, RECHECK '
           'for 12 V out with eq. 30-39)',
           'L 10uH, Isat above 5.25 A (example part Wurth 74437368100)',
           'D Schottky 40 V, 3 A minimum',
           'C_out 3 x 4.7uF 50V X7R 1210 (the 100uF at U2 adds to it); C_in 10uF + 100nF',
           'SYNC to AGND; NC pins 10, 14 to AGND',
           'EN: GPIO38 with 100k pulldown (internal 950k pulldown too). On above 1.08 V typ.',
           'VIN 2.9 to 32 V: with a cell below about 3.0 V the boost is at its limit, firmware refuses to '
           'dose under 3.3 V'],
    'U6': ['3.3 V: R1 511k (VOUT-FB), R2 91k (FB-GND), Vfb 0.5 V',
           'L 0.47uH (0.37 to 0.57), e.g. Coilcraft XFL4015-471ME',
           'C_in 10uF 6.3V X5R, C_out 22uF 6.3V X5R',
           'EN to VIN; MODE to GND (power save) ; PG unconnected',
           'VIN 1.3 to 5.5 V, 2 A at 3.3 V out'],
    'U7': ['C_in 1uF, C_out 1uF X7R, C_in within 1 cm', 'EN to IN (or to a GPIO later to cut cell current in sleep)',
           'IN 2.2 to 5.5 V; fed from +3V3, 0.3 V headroom is fine at the few mA the ADC and cell draw',
           'ordering code LP5907MFX-3.0/NOPB seen only in a summary of the orderable table, VERIFY on ti.com'],
    'J6': ['pin 1 VBUS (before the polyfuse, same node as J1), 2 USB_DM, 3 USB_DP, 4 spare, 5 GND', 'a rear socket board carries its own 5.1k CC resistors', 'J1 and J6 are never used at the same time; stubs kept short, full-speed USB only'],
    'USB': ['CC1 and CC2: 5.1k each to GND', 'D+/D- direct to GPIO20/GPIO19 through U8'],
    'BAT_SENSE': ['2 x 100k divider from VBAT, 100nF at GPIO1'],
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
    'BT1': dict(symbol='Device:Battery_Cell', footprint='Battery:BatteryHolder_Keystone_1042_1x18650',
                note='only the 1042 (SMD) has a stock footprint, so BT1 is the Keystone 1042'),
    'U9': dict(symbol='Battery_Management:DW01A', footprint='Package_TO_SOT_SMD:SOT-23-6'),
    'Q1': dict(symbol='doso:FS8205A', footprint='Package_SO:TSSOP-8_4.4x3mm_P0.65mm',
               note='project symbol (gen_lib.py); the datasheet names the package TSSOP-8 but its outline '
                    'drawing could not be read, so the 4.4 x 3 mm body is the usual TSSOP-8, RECHECK'),
    'SW1': dict(symbol='Device:RotaryEncoder_Switch',
                footprint='Rotary_Encoder:RotaryEncoder_Bourns_Vertical_PEC12R-3x17F-Sxxxx',
                note='checked against the PEC11R drawing: pins identical; lug slots 2.0 x 3.1 cover the 1.8 x 2.6 lugs with no margin on the outer edge'),
}

# TPS63802 DLA0010A land pattern, TI drawing 4223750/D (datasheet page 36). mm from the package centre,
# top view, y up. Pin 1 top-left; 1-5 down the left side, 6-10 up the right side. Corners R0.05.
FOOTPRINT_DLA0010A = {
    1: dict(x=-0.9, y=1.0, w=0.6, h=0.25), 2: dict(x=-0.9, y=0.5, w=0.6, h=0.25),
    3: dict(x=-0.9, y=0.0, w=0.6, h=0.25), 4: dict(x=-0.9, y=-0.5, w=0.6, h=0.25),
    5: dict(x=-0.9, y=-1.0, w=0.6, h=0.25),
    6: dict(x=0.75, y=-1.0, w=0.9, h=0.25), 7: dict(x=0.75, y=-0.5, w=0.9, h=0.25),
    8: dict(x=0.55, y=0.0, w=1.3, h=0.25),   # GND, the one long pad
    9: dict(x=0.75, y=0.5, w=0.9, h=0.25), 10: dict(x=0.75, y=1.0, w=0.9, h=0.25),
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
    'L1 and L2: no footprint yet (no stock KiCad footprint); L1 part still to pick',
    'Generic passives, F1, D1, D2, D3, D4, C18: MPNs not assigned (specs are in COMPONENTS desc)',
    'J3/J4 pin order (E+, A+, A-, E-) and the load cell input filter values are choices, see COMPONENTS',
    'FS8205A package outline not read; mounting holes are not in the schematic (board outline step)',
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
# Net on GPIO18 and on PDN_UART (NETS calls the pair DRV_UART): RX is direct, TX goes through R24.
_MAIN = {p['ref']: p for p in PARTS}

COMPONENTS = []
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
P('F1', 'PTC 1.5A', 'Device:Polyfuse', 'Fuse:Fuse_1812_4532Metric', {1: 'VBUS_IN', 2: 'VBUS'}, G,
  desc='Resettable fuse, 1.5 A hold, at least 6 V, 1812',
  note='CHOICE: hold current sits just above the 1.3 A input limit set by R4; part and rating OPEN')
P('D1', 'TVS 5V', 'Device:D_TVS', 'Diode_SMD:D_SMA', {1: 'VBUS', 2: 'GND'}, G,
  desc='TVS diode, 5 V standoff, SMA (SMAJ5.0A class)', note='CHOICE: part class and package; MPN OPEN')
P('U8', 'USBLC6-2SC6', KICAD['U8']['symbol'], KICAD['U8']['footprint'],
  {1: 'USB_DM', 6: 'USB_DM', 3: 'USB_DP', 4: 'USB_DP', 2: 'GND', 5: 'VBUS'}, G,
  mpn='USBLC6-2SC6', mfr='STMicroelectronics', desc='USB ESD protection',
  note='pin numbers from the KiCad symbol (1, 6 = I/O1; 3, 4 = I/O2; 2 GND; 5 VBUS), not re-read from the ST datasheet')
R('R1', '5.1k', 'CC1', 'GND', G); R('R2', '5.1k', 'CC2', 'GND', G)

# ---- Charger and power path (BQ24074, VALUES[U4]) -----------------------------------------------
G = 'Charger and power path'
IC('U4', 'BQ24074RGT', {'IN': 'VBUS', 'OUT': 'VSYS', 'BAT': 'VBAT', 'VSS': 'GND', 'TS': 'CHG_TS', '/CE': 'GND',
                         'EN2': 'CHG_EN2', 'EN1': 'GND', '/PGOOD': 'USB_PGOOD', '/CHG': 'CHG_STAT',
                         'ILIM': 'CHG_ILIM', 'ISET': 'CHG_ISET'}, G, nc=['TMR', 'ITERM'],
   note='TMR and ITERM open = default timers and 10 percent termination (VALUES[U4])')
R('R3', '1.78k', 'CHG_ISET', 'GND', G, note='500 mA charge (CALC in VALUES[U4])')
R('R4', '1.24k', 'CHG_ILIM', 'GND', G, note='1.3 A input limit (CALC in VALUES[U4])')
R('R5', '10k', 'CHG_TS', 'GND', G, note='stands in for a thermistor')
R('R6', '10k', '+3V3', 'CHG_EN2', G, note='CHOICE: EN2 pulled to +3V3, not to an IN-derived level. Until +3V3 is '
  'up EN2 = EN1 = low, which is the 100 mA USB mode; RECHECK against BQ24074 Table 7-2')
R('R7', '10k', '+3V3', 'CHG_STAT', G); R('R8', '10k', '+3V3', 'USB_PGOOD', G)
R('R9', '1k', '+3V3', 'LED_CHG_A', G, note='CHOICE: about 1 mA through the LED')
R('R10', '1k', '+3V3', 'LED_PWR_A', G, note='CHOICE: about 1 mA through the LED')
P('D3', 'LED amber', 'Device:LED', 'LED_SMD:LED_0603_1608Metric', {2: 'LED_CHG_A', 1: 'CHG_STAT'}, G,
  desc='LED 0603, charging', note='CHOICE: colour and package; lit while /CHG is low')
P('D4', 'LED green', 'Device:LED', 'LED_SMD:LED_0603_1608Metric', {2: 'LED_PWR_A', 1: 'USB_PGOOD'}, G,
  desc='LED 0603, USB power present', note='CHOICE: colour and package; lit while /PGOOD is low')
C('C1', '1u', 'VBUS', 'GND', G, 'Cap 1uF 25V X5R 0603', fp=C0603, note='IN cap; 25 V rating is a CHOICE')
C('C2', '4.7u', 'VSYS', 'GND', G, 'Cap 4.7uF 10V X5R 0603', fp=C0603,
  note='OUT cap. No extra bulk cap on VSYS: C2 + C6 + C10 already total 24.7 uF and the datasheet range '
       'for OUT is 4.7 to 47 uF (VALUES[U4])')
C('C3', '4.7u', 'VBAT', 'GND', G, 'Cap 4.7uF 10V X5R 0603', fp=C0603, note='BAT cap')

# ---- Battery, protection, battery sense -----------------------------------------------------------
# DW01A typical application circuit, Fortune DW01A datasheet rev 1.0 p. 5: R1 100 ohm to VCC, C1 0.1 uF
# VCC to GND (cell minus), R2 1k from CS to pack minus, M1 gate on OD with its source at cell minus,
# M2 gate on OC with its source at pack minus. FS8205A pins from its datasheet rev 1.2 p. 3 (TSSOP-8):
# 1, 8 = D12 (common drain); 2, 3 = S1; 4 = G1; 5 = G2; 6, 7 = S2.
G = 'Battery, protection, battery sense'
P('BT1', '18650', KICAD['BT1']['symbol'], KICAD['BT1']['footprint'], {1: 'VBAT', 2: 'BAT_N'}, G,
  mpn='1042', mfr='Keystone', desc='18650 holder, SMD', note='nothing stops a cell put in backwards, see RISKS')
P('U9', 'DW01A', KICAD['U9']['symbol'], KICAD['U9']['footprint'],
  {1: 'PROT_OD', 2: 'PROT_CS', 3: 'PROT_OC', 5: 'PROT_VCC', 6: 'BAT_N'}, G, nc=[4],
  mpn='DW01A', mfr='Fortune Semiconductor', desc='one-cell Li-ion protection',
  note='pin numbers from the KiCad symbol; TD left open as in the datasheet circuit')
P('Q1', 'FS8205A', KICAD['Q1']['symbol'], KICAD['Q1']['footprint'],
  {2: 'BAT_N', 3: 'BAT_N', 4: 'PROT_OD', 1: 'PROT_D', 8: 'PROT_D', 5: 'PROT_OC', 6: 'GND', 7: 'GND'}, G,
  mpn='FS8205A', mfr='Fortune Semiconductor', desc='dual N-MOSFET, common drain, 20 V')
R('R11', '100R', 'VBAT', 'PROT_VCC', G); R('R12', '1k', 'PROT_CS', 'GND', G)
C('C4', '100n', 'PROT_VCC', 'BAT_N', G, 'Cap 100nF 16V X7R 0402')
R('R13', '100k', 'VBAT', 'BAT_SENSE', G); R('R14', '100k', 'BAT_SENSE', 'GND', G)
C('C5', '100n', 'BAT_SENSE', 'GND', G, 'Cap 100nF 16V X7R 0402')

# ---- 3.3 V buck-boost (TPS63802, VALUES[U6]) ------------------------------------------------------
G = '3.3 V buck-boost'
IC('U6', 'TPS63802DLA', {'VIN': 'VSYS', 'EN': 'VSYS', 'MODE': 'GND', 'AGND': 'GND', 'GND': 'GND', 'FB': 'FB_3V3',
                          'VOUT': '+3V3', 'L1': 'BB_L1', 'L2': 'BB_L2'}, G, nc=['PG'])
P('L1', '0.47uH', 'Device:L', '', {1: 'BB_L1', 2: 'BB_L2'}, G, desc='Inductor 0.47 uH (0.37 to 0.57), shielded',
  note='OPEN: part and footprint. Coilcraft XFL4015-471ME is the datasheet example but is short at Mouser')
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
IC('U5', 'TPS55340RTE', {'VIN': 'VSYS', 'EN': 'BOOST_EN', 'SS': 'BOOST_SS', 'SYNC': 'GND', 'AGND': 'GND',
                          'COMP': 'BOOST_COMP', 'FB': 'BOOST_FB', 'FREQ': 'BOOST_FREQ', 'NC': 'GND',
                          'PGND': 'GND', 'SW': 'BOOST_SW'}, G,
   note='with EN low the rail does not fall to 0 V: VSYS still reaches +12V through L2 and D2, see RISKS')
P('L2', '10uH', 'Device:L', '', {1: 'VSYS', 2: 'BOOST_SW'}, G, mpn='74437368100', mfr='Wurth',
  desc='Inductor 10 uH, Isat above 5.25 A', note='OPEN: footprint (no stock KiCad footprint for this part)')
P('D2', 'Schottky 40V 3A', 'Device:D_Schottky', 'Diode_SMD:D_SMA', {2: 'BOOST_SW', 1: '+12V'}, G,
  desc='Schottky diode 40 V 3 A, SMA (SS34 class)', note='CHOICE: part class and package; MPN OPEN')
R('R17', '86.6k', '+12V', 'BOOST_FB', G); R('R18', '10k', 'BOOST_FB', 'GND', G)
R('R19', '78.7k', 'BOOST_FREQ', 'GND', G, note='600 kHz')
R('R20', '2.55k', 'BOOST_COMP', 'BOOST_COMP_RC', G, note='RECHECK: 24 V example value, not recalculated for 12 V')
R('R21', '100k', 'BOOST_EN', 'GND', G)
C('C10', '10u', 'VSYS', 'GND', G, 'Cap 10uF 10V X5R 0603', fp=C0603)
C('C11', '100n', 'VSYS', 'GND', G, 'Cap 100nF 16V X7R 0402')
C('C12', '47n', 'BOOST_SS', 'GND', G, 'Cap 47nF 16V X7R 0402')
C('C13', '100n', 'BOOST_COMP_RC', 'GND', G, 'Cap 100nF 16V X7R 0402', note='RECHECK with R20')
C('C14', '100p', 'BOOST_COMP', 'GND', G, 'Cap 100pF 50V C0G 0402', note='RECHECK with R20')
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
  desc='Cap 100uF 25V aluminium electrolytic, 6.3 x 7.7 mm', note='CHOICE: type, 25 V rating and can size')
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
C('C27', '100n', 'ADC_IN1_P', 'ADC_IN1_N', G, 'Cap 100nF 25V C0G 0805', fp=C0805, note='CHOICE: input filter value')
C('C28', '100n', 'ADC_IN2_P', 'ADC_IN2_N', G, 'Cap 100nF 25V C0G 0805', fp=C0805, note='CHOICE: input filter value')
R('R30', '100k', 'LC2_P', 'GND', G, note='keeps an empty J4 from floating (VALUES[U3])')
R('R31', '100k', 'LC2_N', 'GND', G, note='keeps an empty J4 from floating (VALUES[U3])')
R('R32', '10k', 'SCALE_PDWN', 'GND', G)
C('C24', '100n', 'ADC_CAP_A', 'ADC_CAP_B', G, 'Cap 100nF 25V C0G 0805', fp=C0805)
C('C25', '100n', '+3V0A', 'GND', G, 'Cap 100nF 16V X7R 0402', note='AVDD, tight to pin 18')
C('C26', '100n', '+3V3', 'GND', G, 'Cap 100nF 16V X7R 0402', note='DVDD, tight to pin 1')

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
R('R34', '4.7k', '+3V3', 'I2C_SDA', G); R('R35', '4.7k', '+3V3', 'I2C_SCL', G)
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
  {1: '+3V3', 2: 'GND', 3: 'I2C_SDA', 4: 'I2C_SCL', 5: 'GND', 6: 'GND', 7: 'OLED_RST'}, G,
  mpn=_MAIN['J5']['mpn'], mfr='Molex', desc='screen cable, 7 pin',
  note='1 VCC, 2 GND, 3 DIN/SDA, 4 CLK/SCL, 5 CS (to GND, CHOICE: wiki says NC), 6 DC (GND = address 0x3C), 7 RST. Pin 1 end OPEN')
P('SW1', 'PEC11R-4215F-S0024', KICAD['SW1']['symbol'], KICAD['SW1']['footprint'],
  {'A': 'ENC_A_RAW', 'B': 'ENC_B_RAW', 'C': 'GND', 'S1': 'ENC_SW_RAW', 'S2': 'GND'}, G,
  mpn=_MAIN['SW1']['mpn'], mfr='Bourns', desc='rotary encoder with push switch')
# Bourns PEC11R datasheet p. 3, "Suggested Filter Circuit": 10k pull-up, 10k in series, 0.01 uF to ground
# on terminals A and B. The same network on the push switch is a CHOICE. Pull-ups go to +3V3, not 5 V.
for _i, _n in enumerate(('ENC_A', 'ENC_B', 'ENC_SW')):
    R('R%d' % (36 + _i), '10k', '+3V3', _n + '_RAW', G)
    R('R%d' % (39 + _i), '10k', _n + '_RAW', _n, G)
    C('C%d' % (32 + _i), '10n', _n, 'GND', G, 'Cap 10nF 16V X7R 0402')

# Nets that need a PWR_FLAG in the schematic: fed through a connector, a fuse, a diode or a resistor.
# VBAT needs none: the KiCad symbol types U4.BAT as a power output.
POWER_FLAGS = ['GND', 'VBUS', 'BAT_N', 'PROT_VCC', '+12V']

# Things in the circuit that look wrong or risky (2026-12-01). Not fixed here: each needs a decision.
RISKS = [
    '12 V rail is never fully off: with U5 disabled, VSYS reaches +12V through L2 and D2 (about 3.3 to 4.2 V), '
    'below the TMC2209 5.5 V minimum. Standby drain through U2 and its behaviour there are not characterised.',
    'A cell inserted backwards in the Keystone holder is not blocked: DW01A/FS8205A do not protect against it.',
    'R4 sets a 1.3 A input limit, but a plain USB port behind 5.1k CC resistors is only good for 0.5 to 0.9 A '
    'unless the source advertises 1.5 A; CC is not read.',
    'BAT_SENSE divider (2 x 100k) draws about 20 uA from the cell all the time, including deep sleep.',
    'D3/D4 and the 10k pull-ups load /CHG and /PGOOD from +3V3 (about 1.3 mA each when low).',
    'LP5907 runs with 0.3 V headroom from +3V3; the ADC reference is ratiometric, so this is tolerable.',
    'J5 header type and pin 1 end are not confirmed against the Waveshare module (see the note above J5).',
]

def all_nets():
    s = set()
    for p in COMPONENTS: s.update(p['nets'].values())
    return sorted(s)

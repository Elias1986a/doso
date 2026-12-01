"""Doso main board v1: single source of truth (DRAFT, not yet a buildable KiCad project).

Follows the layout of PUSH/hardware/pushtype-button/board/generators/design.py.
Status 2026-12-01: nets are listed by pin function name; PINS maps each name to its pin number and
VALUES holds strap and passive values. Both were read from the manufacturers' datasheets on
2026-12-01 (document ids in SOURCES). Entries marked CALC are computed from a datasheet formula;
entries marked OPEN could not be read and must not be guessed. Footprints are not chosen yet.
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
    'U5': dict(symbol=None, footprint='Package_DFN_QFN:VQFN-16-1EP_3x3mm_P0.5mm_EP1.68x1.68mm_ThermalVias',
               note='custom symbol; thermal pad 1.68 x 1.68 per TI RTE0016C, page 42'),
    'U6': dict(symbol=None, footprint='custom:TI_DLA0010A_VSON-HR-10_3x2mm', note='custom symbol and footprint, see FOOTPRINT_DLA0010A'),
    'U7': dict(symbol='Regulator_Linear:LP5907MFX-3.3', footprint='Package_TO_SOT_SMD:SOT-23-5',
               note='use the 3.0 V variant of the symbol'),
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
    'Waveshare 2.42in module: confirm I2C mode needs its on-board resistor moved, and DC/CS pin handling',
    'USB-C socket orientation and the 90-degree plug pocket (housing step)',
    'Load cell adapter (snap-off): solder holes + lever clamps -> JST PH 4',
    'Holder, knob, screen header, USB ESD: in stock at Newark/Arrow/Avnet (PCBWay buys there too); check Digi-Key/Mouser pages directly',
    'Inductors: Wurth 74437368100 at Digi-Key 2693 / Mouser 1125; Coilcraft XFL4015-471MEC only 17 at Mouser, pick another 0.47uH',
    'KiCad 9 not installable in the cloud sandbox yet',
]

# Doso main board: PCBWay quote package

> **QUOTE ONLY. Do not place an order from this folder yet.**
> It exists to get PCBWay's real price for boards plus assembly. The items under
> "Settle before a real order" are still open and at least two of them can change the board.

Built 2026-12-01 on branch `claude/project-thread-71egg7`: four-layer board, KiCad DRC 0 errors,
0 unconnected, 6 cosmetic warnings. Regenerate with `board/generators/export_order.sh` (this file is not
overwritten by it).

## Files

| File | What it is |
|---|---|
| `doso-main-board-v1.0-gerbers.zip` | Gerbers (4 copper layers, paste, mask, silkscreen, outline) and two drill files (plated, non-plated) |
| `doso-main-board-v1.0-bom.csv` | Bill of materials, 58 board lines plus the load cell |
| `doso-main-board-v1.0-cpl.csv` | Pick-and-place: 110 placements. X/Y in mm from the board's bottom-left corner seen from the top (front), Y up |
| `assembly-top.pdf`, `assembly-bottom.pdf` | Assembly drawings, front and rear (rear is drawn as seen from the rear) |
| `doso-main-board-v1.0-schematic.pdf` | Schematic |

## 1. PCB quote form

| Field | Value |
|---|---|
| Size | 80 x 90 mm, one design, not panelised |
| Quantity | 5 |
| Layers | 4 |
| Material / thickness | FR-4, 1.6 mm |
| Min track / spacing | 0.15 / 0.15 mm (6/6 mil) |
| Min hole | 0.2 mm (only the thermal vias under U2, U4, U5; every other via is 0.3 mm in a 0.6 mm pad) |
| Via process | Tenting vias. No blind or buried vias |
| Surface finish | ENIG (immersion gold): fine-pitch QFN and the module's pads |
| Copper | 1 oz outer, standard inner |
| Solder mask / silkscreen | any colour; silkscreen on both sides |
| Layer order | F.Cu (top) / In1.Cu (ground plane) / In2.Cu (signals + 3.3 V pour) / B.Cu (bottom, parts) |
| Edge | one 2.5 mm deep notch in the right-hand edge (cable slot), four 3.2 mm mounting holes, routed slots for the knob lugs |

Bare-board prices read from PCBWay's instant quote on 2026-12-01 for 5 pieces at 80 x 90 mm with the default
finish: **4 layers 32.20 USD, 6 layers 172.11 USD**. ENIG and assembly are extra and not in those figures.

## 2. Assembly quote form

- Turnkey (PCBWay buys the parts), 5 boards.
- Parts on both sides: every SMD part and six through-hole parts are on the **bottom**; one through-hole
  part (the knob, SW1) is on the **top**.
- 110 placements, 58 BOM lines: 103 SMD, 7 through-hole (BT1, J2, J3, J4, J5, J6, SW1).
- Smallest parts: 0402 passives; finest pitch 0.5 mm (QFN-28, QFN-16, USB-C, VSON-10); one module with a
  pad grid underneath (U1, ESP32-S3-MINI-1).

### Assembly notes for the form (506 characters, limit 600)

```
Turnkey, 5 pcs. All SMD parts are on the BOTTOM side. Through-hole: BT1, J2, J3, J4, J5, J6 on the bottom; SW1 (knob) on the TOP, soldered from the bottom. Do NOT fit R34, R35 (not in BOM/CPL). TP1-TP4 are bare test pads. Polarity: D1, D2, D3, D4, C18 per silkscreen and assembly PDF. U1 antenna end is at the board edge. BT1: plus end at the '+' mark. Fit BT1 last, it covers no parts. Load cell (BOM last line) is a loose part: do not solder, ship in the bag. Please confirm any substitute before buying.
```

### Fuller notes, to send when PCBWay reviews the order

1. **Sides.** The board's top (F.Cu) is the side that faces the screen. Only the knob SW1 is fitted there;
   its pins and two mounting lugs are soldered on the bottom. Everything else is on the bottom.
2. **Not fitted.** R34 and R35 have footprints but no part (they are left out of the BOM and the CPL).
   TP1 to TP4 are bare test pads.
3. **Polarity.** D1 (TVS) cathode and D2 (Schottky) cathode are marked on the silkscreen; D3 is the orange
   LED and D4 the green one, cathodes marked; C18 is a polarised aluminium capacitor.
4. **U1** is an ESP32-S3-MINI-1-N8 (the footprint name in the files says ESP32-S2-MINI-1: same land
   pattern). Its antenna end overhangs a copper-free strip at the left edge. It has ground pads underneath.
5. **U6** (TPS63802, VSON-HR 3 x 2 mm) has no exposed pad; U2, U4 and U5 have exposed pads with thermal vias.
6. **BT1** is a Keystone 1043 18650 holder with two contact pins and three plastic posts. Fit it last. The
   plus end is at the `+` on the silkscreen. No cell is to be fitted.
7. **J2 and SW1.** The body of J2 (JST XH, bottom) ends level with the solder pad of one of the knob's
   mounting lugs. Keep that lug's solder fillet small, or fit J2 before SW1.
8. **Load cell** (last BOM line, SparkFun SEN-14728): please buy it with the other parts and ship it loose
   in the bag. It is not soldered to the board.
9. **Substitutes.** Passives may be replaced by an equal part from another mainstream maker with the same
   value, tolerance, size, dielectric and at least the same voltage; please list any substitute. Do not
   substitute the ICs, inductors, connectors or the battery-protection parts without asking.
10. **C24, C27, C28** must be C0G/NP0 100 nF 0805. If the listed TDK part cannot be bought, ask before
    using anything else.
11. Programming and test are done by us over USB; no firmware is supplied for the quote.

## 3. Settle before a real order

1. **Screen connector J5.** Waveshare lists the module's connector as "MX1.25 7Pin", which matches J5
   (Molex 53047-0710), and the pin order as VCC, GND, DIN, CLK, CS, DC, RES. Which physical end is pin 1 is
   not stated anywhere, and no module is in hand. Check J5's pin 1 end and the cable's wiring (pin 1 to pin 1
   or reversed) against a real module first. A wrong end puts 3.3 V and ground on the wrong pins.
2. **Load cell wiring.** J3 is a 4-pin JST PH header: 1 E+, 2 A+, 3 A-, 4 E-. The SEN-14728's wire colours
   were not confirmed from its datasheet, and this board has no snap-off adapter, so the cell's bare leads
   need a PH plug crimped on (JST PHR-4 with SPH-002T-P0.5S contacts) or an adapter board. Decide who does that.
3. **C24, C27, C28** (100 nF C0G, 0805): no part was in stock at Mouser on 2026-12-01. Either PCBWay finds
   one, or the three footprints change to 1206 (Murata GRM31C5C1H104JA01K was in stock).
4. **J2 against the knob lug** (note 7 above): zero clearance on paper. Moving J2 about 1 mm towards the
   board edge would clear it and means re-laying the four motor tracks.
5. **TVS D1** is now ST SMAJ5.0A-TR for stock; its own datasheet was not read (values assumed equal to the
   Bourns part it replaces).
6. **Digi-Key stock** could not be read by script; every stock figure is Mouser's on 2026-12-01. U1, U2, U3,
   U4, U5, U6, U7, U8, U9, Q1, J1, J5 and SW1 rely on the earlier snapshot in `design.py` (PARTS).
7. **Not verified on hardware:** nothing here has been built. The boost converter's compensation, the
   battery-protection thresholds and the USB pair (not length-matched, full-speed only) are calculated or
   reasoned, not measured.
8. **USB-C socket orientation** and the housing fit are still open (see OPEN in `design.py`).

## 4. Parts bought outside PCBWay

| Part | Maker and number | Note |
|---|---|---|
| Stepper motor | StepperOnline 17HS08-1004S (NEMA 17, 20 mm, 1.0 A) | Confirmed 2026-12-01. Needs a JST XH 4-pin plug for J2; coil pairs are pins 1-2 and 3-4 |
| Screen | Waveshare 2.42 inch OLED module (SSD1309, 128 x 64) | Used in 4-wire SPI, as shipped. Not in hand yet |
| Screen cable | Molex 15134-0701 (PicoBlade, 7 circuits, socket to socket, 100 mm) | Mouser stock 2026-12-01: 2,294; the 150 mm version is 15134-0702 (1,981). Check its pin 1 wiring against the module. The cable that ships with the module ends in loose jumper sockets and does not fit J5 |
| Battery | one 18650 Li-ion cell | Not chosen. The board has its own protection (DW01A) |
| Load cell | SparkFun SEN-14728 (TAL221, 500 g) | On the BOM as a loose part (Mouser stock 2026-12-01: 69). A 1 kg cell of the same family would plug into the same board; its part number was not confirmed |

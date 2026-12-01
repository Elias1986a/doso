# Build guide

Everything needed to build a Doso: what to buy, what to print, and how it goes together. Wiring has its own page: [wiring.md](wiring.md). Flashing and calibration are in the [firmware README](../firmware/README.md).

- [Parts to buy](#parts-to-buy)
- [Printed parts](#printed-parts)
- [Check before printing](#check-before-printing)
- [Assembly](#assembly)
- [First start](#first-start)
- [Optional parts](#optional-parts)
- [Troubleshooting](#troubleshooting)

## Parts to buy

The first unit was built from parts bought at TinyTronics (NL) and Amazon; the same modules are sold by most electronics shops.

| Part | What to look for | Size the model assumes |
| --- | --- | --- |
| Controller | ESP32-C3 SuperMini, headers soldered | 22.5 × 18 mm |
| Screen and knob | 0.96″ OLED (SSD1306) + EC11 rotary encoder on one board, 9-pin header | 64.9 × 35.0 mm, four M3 holes |
| Motor | NEMA 17 "pancake" stepper, about 1 A | body no longer than 25 mm, 5 mm D-shaft at least 15 mm long |
| Motor cable | 4-wire, to fit your motor's plug | thin, flexible wire (28 AWG silicone is ideal) |
| Motor driver | BigTreeTech TMC2209 V1.3 | 20.3 × 15.2 mm |
| Load cell | 1 kg bar type | 75 × 12.7 × 12.7 mm, M4 holes 5 and 15 mm from each end |
| Load cell amplifier | HX711 board | 34 to 35 × 21 mm |
| Battery | 3.7 V Li-Po, 1200 mAh (LP503562) | 65 × 36 × 5.3 mm maximum |
| Charger | TP4056 USB-C board with protection | 29 × 17 mm |
| 5 V supply | Step-up (boost) converter, 5 V out, 2 A | up to 38 × 18 mm |
| Switch | Small slide switch, SS12D00 type | body about 8.6 × 4.4 mm |
| Capacitor | 100 µF, 16 V | |
| Resistors | 2 × 220 kΩ (battery gauge, optional) | |
| Jumper wires | About 25 female-female Dupont jumpers, 20 cm | |

Screws and small hardware:

| Use | Screw | Count |
| --- | --- | --- |
| Screen board into the pod | M3 × 6 | 4 |
| Load cell to base, carrier to load cell | M4 cap screws, 12 and 16 mm | 4 |
| Motor to hopper plate | M3 × 6 countersunk | 4 |
| Dish to carrier | M3 × 10 countersunk, self-tapping | 3 |
| Shell to base | M3 × 10 countersunk, into the shell's lugs (or heat-set inserts, 4.6 mm OD × 5.7 mm) | 4 |
| Cellar tray to base | M3 × 10 or 12 | 3 |
| Disc hub | M3 grub screws | 2 |
| Grinder adapter (optional) | 6 × 2 mm disc magnets | 4 |

## Printed parts

Nine parts, in `print/`. The STL files are already turned to their print orientation.

Settings used for the first unit: PETG, 0.2 mm layers, 3 walls, 15 % infill. Every part fits a 256 mm bed.

| File | Prints | Notes |
| --- | --- | --- |
| `01_base` | floor down, no supports | Deck with the control pod, board bays, battery brackets and load cell seat |
| `02_shell` | upside down, no supports | Fluted outer shell. Touches nothing that is weighed |
| `03_trim_ring` | flat top on the bed, skirt up | Twist-locks into the shell. Use at least 4 walls so the skirt is solid |
| `04_lid` | upside down | Rests on the trim ring, never on the hopper |
| `05_carrier` | upside down | Chute, nozzle and the block that bolts to the load cell |
| `06_dish` | upright | The hopper sits in it |
| `07_disc` | flat, hub up | 12 notch pockets, 5 mm thick, 5.2 mm bore with two grub screw holes |
| `08_hopper` | upright, supports on the build plate only | Tilted plate, motor mount, drop hole and cable path. If a thin loose ring prints round the bottom, it is a support: peel it off |
| `09_cellar_tray` | floor down, no supports | Closes the wiring cellar under the base |

<p align="center">
  <img src="img/base-deck.png" alt="Base with boards, load cell and battery in place" width="48%">
  <img src="img/cellar-tray.png" alt="Cellar tray" width="48%">
</p>

## Check before printing

Module sizes vary between sellers. Measure yours against these before printing the base.

- **Load cell.** The base and carrier are drawn for the 75 mm cell with M4 holes 5 and 15 mm from each end. Some shops ship an 80 mm cell with different hole spacing.
- **Header pins.** The bays assume the header pins point away from the component side of each board (the usual way), so the boards sit with their pins down.
- **Screen board.** Outline, holes, glass and knob positions come from the seller's drawing of the 64.9 × 35.0 mm board.
- **Motor.** Body no longer than 25 mm and a shaft of at least 15 mm.
- **Disc bore.** 5.2 mm. If it prints too tight, open it with a 5 mm drill turned by hand.

## Assembly

Build from the base up. The shell goes on near the end, so everything is wired in the open.

<p align="center">
  <img src="img/base-plan.png" alt="Base seen from above" width="48%">
  <img src="img/base-underside.png" alt="Base seen from below, with the board pins coming through" width="48%">
</p>

### Base

1. **Flash the controller first** over its own USB-C port. That port is not reachable once the unit is closed. (Later updates can go over Wi-Fi.)
2. **Screen and knob board.** Fit it before anything else goes into the base, while a screwdriver can still reach: screen to the left and knob to the right seen from the front, four M3 × 6 screws from behind into the printed pads. Do not overtighten; they cut their own thread. The lower screw on the load cell side is in line with the load cell, which is why the load cell goes in afterwards.
3. **Load cell.** Bolt its fixed end onto the seat with two M4 screws from underneath, cable toward the back.
4. **Charger, switch and battery.** Press the charger into its cradle with the USB-C socket in the rear opening, press the slide switch into its slot, and stand the battery in its brackets.
5. **Boards.** Press the ESP32, the motor driver (heatsink and trimmer up) and the HX711 into their bays, pins down.
6. **Wire from below.** Turn the base over. Plug each jumper onto its pin from underneath, holding the board down with a finger from the other side. Follow [wiring.md](wiring.md). Lay the boost converter between its two rails on the tray floor. Leave the four motor wires free for now.

### Weighed core

7. **Carrier.** Bolt the carrier onto the free end of the load cell with two M4 screws down the deep holes. The nozzle must sit centred in the base opening and touch nothing.
8. **Dish.** Screw the dish onto the carrier with three countersunk screws, heads flush or just below the floor.
9. **Motor.** From below, tilted, shaft through the round hole in the hopper plate, plug side toward the front (the knob side). Four M3 countersunk screws from above, through the plate.
10. **Disc.** Onto the shaft from above, hub up. Lay a strip of thin card (0.5 mm) under it, press the disc flat, tighten the grub screw on the flat of the shaft first, then the second, and pull the card out.
11. **Motor cable.** Out through the slot low in the hopper wall, round the outside in the groove (push the wires in behind the three small fences one at a time), then down the groove in the dish. Use thin wires laid flat side by side, never a round bundle, and leave a slack loop where they pass into the base.
12. **Hopper onto the dish**, key lined up. Plug the motor wires into the driver.

### Closing up

13. **Shell.** Slide it down over the base, its slots over the control pod and the rear tab. Turn the unit over (hopper empty) and fit the four screws from underneath.
14. **Cellar tray.** Lay the wires in the cellar so none is pinched, close the tray, three screws from underneath.
15. **Knob, trim ring, lid.** Push the knob onto the encoder shaft. Drop the trim ring into the shell and twist it to lock. Lid on.

## First start

1. Switch on. The screen shows the weight in the hopper.
2. Hold the knob for the menu and run **Purge**. The disc must carry beans up the **back** half of the plate (away from the knob). If it carries them up the front half, set `DIR_FORWARD` to 0 in the firmware and upload again.
3. **Calibrate** from the menu with any object whose weight you know. The first unit is calibrated with a 44 g weight; any weight from 20 to 500 g works: you dial in its value with the knob. Follow the two screens: empty hopper first, then the weight.
4. Pour beans in, set a dose, press.

The first dose or two can be off while the firmware learns what one pocket delivers.

## Optional parts

In `print/optional/`. None of these has been printed yet. The stand parts and the seat are drawn for the current base with its cellar tray by [`cad/optional/src/refit_optional.py`](../cad/optional/src/refit_optional.py). Numbers marked GUESS in that script have not been checked on real parts.

| File | What it is |
| --- | --- |
| `knob` | 20 mm fluted knob for the 6 mm knurled encoder shaft. The board's own knob also fits |
| `stand` | Open-front pedestal, 317 mm tall with the doser on it. With nothing fitted, beans fall straight down into a cup. The same frame serves any jar up to about 130 mm tall |
| `stand_slide_bean_vault` | Funnel on a plate that slides in from the front on two ledges, just under the doser's outlet, and stops when it is centred. Its spout ends just above the rim of a Bean Vault. Pull it out for an open drop. Print upside down, plate on the bed |
| `stand_slide_h100`, `_h080`, `_h060` | The same slide with a longer spout, for a cup or jar about 100, 80 or 60 mm tall, so beans do not bounce out |
| `stand_locator_bean_vault` | Horseshoe that drops into the stand's plate and centres the jar under the funnel. Open to the front so the jar slides in. One per jar type |
| `stand_locator_blank` | Flat disc that fills the plate socket when a cup stands there |
| `grinder_adapter_seat` | Universal seat the doser drops into, for dosing straight into a single-dose grinder. Two 6 × 2 mm magnets go in the seat and two in the cellar tray floor; they must attract, so check polarity before gluing |
| `grinder_adapter_neck_sample` | Sample neck with placeholder numbers (55 mm inlet, 10 degree tilt). Each grinder needs its own |

For another container, add a line with its name and height to `CONTAINERS` at the top of the script and run it. It writes a slide with the spout cut to that height, and a locator too if you give the outside diameter. The stand itself stays the same. The Bean Vault numbers (32.5 mm across, 125 mm tall) come from the maker's page and are not measured.

## Troubleshooting

| Symptom | Likely cause |
| --- | --- |
| Weight drifts or creeps | Something is touching the weighed core: the motor cable is tight, a wire leans on the load cell, or the trim ring rubs the hopper |
| Reading jumps when the motor runs | Normal. The firmware only reads the scale with the motor switched off |
| Reading goes down when weight is added | Swap the load cell's white and green wires |
| Loud hammering, disc not turning | The disc is jammed or the driver current is too low. Check that the disc sits flat with 0.5 mm under it and does not wobble |
| Disc turns but nothing comes out | Wrong direction (see First start), or a few beans left that the pockets cannot reach |
| Dose lands short or long by a gram or more | Recalibrate, and check for crumbs under the load cell. A bean fragment under the scale threw the first unit off |

# Doso firmware 0.22

For the ESP32-C3 SuperMini, wired as in [docs/wiring.md](../docs/wiring.md). One file: [`bean_doser/bean_doser.ino`](bean_doser/bean_doser.ino).

## Flashing

**Arduino IDE**

1. Install the ESP32 board package and the **U8g2** library (olikraus).
2. Board: `ESP32C3 Dev Module`. Set **USB CDC On Boot: Enabled**.
3. Open `bean_doser/bean_doser.ino`, plug the ESP32 in over USB-C with the doser's switch **off**, and upload.

**PlatformIO**

```
cd firmware
pio run -t upload
```

The first upload goes by cable. After that, updates can go over Wi-Fi (below), which matters because the USB port is not reachable once the unit is closed.

## Using it

| Knob | Does |
| --- | --- |
| Turn | Set the dose in 0.1 g steps |
| Press | Start, or stop a running dose |
| Double press | Next of three saved presets |
| Hold | Menu |
| Turn, right after a dose | Enter what your own scale shows for that dose (see Feedback) |

The idle screen shows the weight left in the hopper and how many doses of the current preset that is, with a battery symbol on top.

**Menu**

| Entry | Does |
| --- | --- |
| Calibrate | Sets the scale with a known weight (100 g by default, 20 to 500 g). See below |
| Check scale | Weighs the known weight and tells you how far off the scale is, with beans left in. Offers to recalibrate if it is off |
| Zero empty hopper | Re-zeroes with the hopper empty |
| Purge | Runs the disc to empty the hopper or check direction |
| Scale test | Live reading with the motor off. Tap the hopper: the number must come back |
| Speed test | Put a cup under it. Runs 24 pockets at 20, 30, 40, 50 and 60 rpm, weighs each, and shows the speed that delivers the most grams per second. Press to use that speed for bursts from now on, hold to keep the old one. Uses about 15 to 20 g of beans |
| Contact check | With the hopper empty: six turns of the disc, a weighing after each, and one more after 10 s. Shows the largest shift and OK, BORDERLINE or TOUCHING. See below |
| Clear feedback | Forgets the correction learned from your entries |
| Update (Wi-Fi) | Firmware update without a cable |
| Back | |

## Calibration and checking

A dose is the difference between two weights taken seconds apart, so only the scale factor (counts per gram) decides how accurate it is. Where zero sits does not matter for the dose, only for the "g left" line. That is why both routines below work with beans left in the hopper, except the very first calibration, which also sets zero and so wants the hopper empty.

**Calibrate.** Dial in the value of your weight and press with the weight out. Then follow the screen: put it in, take it out, put it in, take it out. Each move is noticed by itself; after each, keep your hands off for a couple of seconds while it waits for two steady one-second averages in a row. Every reading with the weight in is compared with the readings just before and after it without the weight, so slow creep cancels. If the two placements disagree by more than 0.1 g it asks for a third and keeps the two that agree. The result screen shows how closely they agreed and how much the scale factor changed from the last calibration. A press during any step takes the reading right away (for a weight too light to be noticed); a hold cancels and changes nothing.

**Check scale.** The same, once: out, in, out. It shows what the weight read, the error in percent, and what that error means for the current dose. Within 0.2% is OK (a 100 g weight reading 99.8 to 100.2 g, or about ±0.04 g on an 18 g dose). Outside that, a press goes straight on into a calibration that reuses the check as its first placement. If the reading without the weight did not come back to where it was, it says "zero moved" instead: that is something touching the scale, and calibrating would only hide it.

**Reminders.** The bottom line of the idle screen takes turns with a reminder when a check is due: after 250 doses since the last check or calibration, when the doser's chip temperature is 10 °C away from where it was at calibration, or until a failed check has been followed by a calibration.

Type `?` in the serial monitor for the calibration record: the weight used, how well it agreed, doses since, the last check's result, and the running mean and spread of counted dose minus target over recent doses.

## Feedback: telling it what really came out

The doser counts what leaves the hopper. It cannot see a bean that drops after its last weighing or one that stays in the chute, and its scale may not agree exactly with yours. So after a dose, while the DONE screen is up (8 seconds), you can weigh the cup on your own scale, turn the knob to that number and press. Hold, or leave it for 30 seconds, to drop the entry.

It keeps one number: how much more (or less) really comes out than it counts. The first two entries each move that number halfway; later ones a quarter, because doses arrive a bean at a time and a single dose scatters by about a bean. Every later dose aims that much the other way, and the screen shows the corrected weight. Asked 18.0, got 18.2 twice: the next doses are counted to about 17.85 and should land near 18.0.

An entry more than 2 g from what the doser showed is taken for a slip of the knob and ignored. The correction never exceeds 1 g. **Clear feedback** in the menu sets it back to zero; do that after changing the chute or anything else between the disc and the cup. If entries keep pulling the same way by more than a few tenths, run **Check scale** first: a wrong scale factor is better fixed by calibrating.

## How it doses

The hopper, disc and motor sit on the load cell, so the dose is the weight the hopper has lost.

1. Weigh the hopper at rest. If the scale was steady just before you pressed, that weight is used and the disc starts at once; otherwise it waits for the press to die away and weighs.
2. Turn the disc a planned number of pockets at full speed: as many as can go without passing the target, judged from what a pocket has been delivering. With known beans the first burst covers most of the dose in one go.
3. Stop, switch the motor off (its drive current disturbs the load cell), wait until the scale is steady, weigh. The dose is only ever counted from these weights at rest.
4. Repeat until the hopper has lost the dose to within half a bean.

**Stalls.** Only weights at rest decide. Only when four pockets in a row have delivered under a quarter of what they should does it act: back up a pocket and a half and carry on; if that keeps failing, back up further with a few shakes; only then turn round and dose the other way. A burst that delivers resets this. After six rescues in a row with nothing delivered it stops and asks for help. While the disc turns it may end a burst early to weigh, if weight stops leaving or the scale shakes hard, but that decides nothing on its own (`LIVE_CHECK`).

**Learning.** Grams per pocket, its spread and the weight of a bean are learned and kept across power cycles. New beans take a dose or two to settle.

## Update over Wi-Fi

Menu > **Update (Wi-Fi)**. The motor is switched off and the doser becomes its own Wi-Fi access point, `Doso-update`. Nothing about your home network is stored.

- **Change the password first.** `OTA_PASS` near the top of the sketch is a published default.
- **Browser:** in the Arduino IDE choose Sketch > Export Compiled Binary. Join `Doso-update`, open `http://192.168.4.1`, choose the plain `.bin` file (not `bootloader` or `partitions`), Upload. The doser restarts by itself.
- **Arduino IDE:** while joined to `Doso-update`, the port list shows a network port `doso`.
- **Leaving:** press the knob, or wait 10 minutes.
- If an upload fails, the old firmware stays in place.
- Needs a partition scheme with two app slots (the default "4MB with spiffs" has them).

This mode has had little testing on hardware. Keep the cable route available until it has worked once on your unit.

## Settings at the top of the sketch

| Setting | Default | Meaning |
| --- | --- | --- |
| `DIR_FORWARD` | 1 | Set to 0 if Purge carries beans up the front half of the disc |
| `BATTERY_SENSE` | 1 | 0 hides the battery symbol when no divider is fitted |
| `FAST_RPM` | 30 | Burst speed until **Speed test** has chosen one for your unit (that choice is stored and wins) |
| `SLOW_RPM` | 20 | Speed of short and rescue moves |
| `HX_SPS` | 10 | 80 if you set the HX711 RATE pin high: every weighing then takes half as long |
| `MAX_FIRST_BURST` | 132 | Longest first burst of a dose, in pockets. 48 gives the old behaviour |
| `LIVE_GUARD_G` | 1.5 | A long burst stops early when the running scale already shows the dose within this many grams |
| `TILTED_HOPPER` | 1 | Leave at 1 for the hopper in this repository |
| `BAFFLE` | 0 | Leave at 0: this hopper runs without a baffle |
| `OTA_PASS` | `dosoupdate` | Wi-Fi update password. Change it |

## Dose report

With a serial monitor open at 115200 baud, every dose ends with a block between `=== DOSE REPORT ===` and `=== END ===`: target and counted weight, time spent turning and weighing, bursts, pockets turned and grams per pocket, rescues, knocks on the scale, and what was learned. Type `?` while idle for the current status.

## Contact check

Anything that bridges the weighed core (hopper, disc, motor, chute) to the rest of the unit adds its own force to the reading. The motor cable always does a little; a trim ring that touches the hopper rim does a lot. Each turn of the disc shakes such a contact into a new position, so the weight at rest after a burst is off by a different amount each time, and the dose with it.

Menu > **Contact check**, with the hopper empty and the lid on:

1. It weighs the empty hopper (2 s).
2. Six times: one full turn of the disc, alternating direction, motor off, 1.5 s rest, weigh.
3. It waits 10 s and weighs once more, to catch a cable that keeps relaxing.

| Result | Largest shift from the first weight | What to do |
| --- | --- | --- |
| OK | 0.05 g or less | Nothing |
| BORDERLINE | 0.05 to 0.15 g | Doses will scatter by about that much. Check the cable and the trim ring |
| TOUCHING | more than 0.15 g | Something is touching. Lift the trim ring off and run it again: if the result is now OK, it was the ring; if not, it is the cable |

Over USB each weighing also prints a line `C,turn,grams off`. Press to cancel. If the hopper holds more than 4 g it refuses to start.

The dose report also counts **weighings that went up**: weights at rest that came out more than 0.1 g heavier than the one before, which beans leaving cannot do. A few of those in a dose usually mean something is touching.

## Speed, and the simulator

[docs/speed.md](../docs/speed.md) explains where the time of a dose goes, what 0.22 changed, and what to measure on your unit.

`sim/sim.cpp` runs the dosing logic of the sketch on a desktop computer against a made-up doser, to compare versions without hardware. Its physics are guesses: use it to compare, not to predict seconds.

```
g++ -O2 -std=c++17 -DSIM_HAS_FASTRPM -o sim firmware/sim/sim.cpp      # add -DHX_SPS=80 for the 80 SPS build
./sim --doses 200            # also: --target 30  --yield 0.10  --rpm 45  --cold  --speedtest  -v  -t
```

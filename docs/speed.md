# Dose speed

Notes for firmware 0.22. "0.20" below also stands for 0.21, which doses the same way. Nothing here has run on a real Doso yet: the numbers come from reading the firmware and from the desktop simulator in `firmware/sim`, whose bean and scale behaviour are guesses. Treat every figure as a comparison between versions, and see "What to measure" at the end.

## Where the time goes (18 g, firmware 0.20)

A dose is: wait for the press to die away and weigh, then repeat "turn a burst of pockets, stop, wait for a steady scale, weigh" until the dose is there.

| Part | 0.20, simulated | What sets it |
| --- | --- | --- |
| Start: press, settle, first weighing | 2.3 s | 0.35 s double-press window + 0.9 s settle + 1 s average |
| Turning | 21 s | pockets needed ÷ pockets per second. About 122 pockets at 0.147 g per pocket, 6 pockets per second at 30 rpm |
| Weighing between bursts | 4.6 s | 7 to 8 stops of about 0.6 s each (0.2 s blanking + 3 to 6 readings at 10 per second) |
| **Total** | **28 s** | |

Two things follow.

1. **Turning dominates.** At 30 rpm one pocket passes every 0.17 s and carries roughly one bean. No amount of clever weighing gets under pockets ÷ rate. The levers are disc speed and grams per pocket.
2. **The README of the first unit says "about a minute".** The simulator says 28 s with one 0.147 g bean per pocket. So on the real unit either pockets deliver well under one bean on average, or weighings often time out (2.5 s each), or stalls and rescues eat time. The dose report tells which (below).

## What 0.22 changes

| Change | Why it is safe for accuracy | Simulated gain |
| --- | --- | --- |
| **Start from the weight before the press.** While idle, the last 0.8 s of readings are kept; if they were steady when the knob went down, that is the start weight and the disc starts at once | Same quantity, measured before the press shook the scale. Falls back to the old wait-and-weigh if the scale was not steady | 1.9 s |
| **One long first burst** (up to 132 pockets) for known beans, instead of bursts of 48 with a weighing between | Sized by the same planner, with the same margins. The live stall check still runs during it | 0.6 to 1 s |
| **Early stop when nearly there**: a long burst ends if the running scale already shows the dose within 1.5 g | It can only shorten a burst. The dose is still counted from weights at rest | safety net for the long burst |
| **Plan from today's yield**: after 24 clean pockets in a dose, later bursts are sized from what a pocket gave in this dose, with a 6 % allowance instead of 15 % | The spread allowance (2 standard deviations) is unchanged | about one burst fewer |
| **Six-reading weighing only when it may end the dose**; four otherwise | The weighing that decides "done" is as long as before. Earlier ones only size the next burst | 0.4 s |
| **Speed test** in the menu, and a stored burst speed | Measures instead of guessing. Final pockets still go at 20 rpm | see below |
| **80 SPS support done properly**: weighings are judged on block averages (50 ms blocks at 80 SPS), live checks on 100 ms averages | At 10 SPS the logic is the same as 0.20. At 80 SPS each weighing takes half the time from three times the readings | 1 s, needs the hardware change |

Simulated, 300 doses of 18 g each (time is from the press to "DONE"):

| | Time | Bursts | Error (sd) |
| --- | --- | --- | --- |
| 0.20 | 28.2 s | 7.6 | 0.09 g |
| 0.22 | 25.0 s | 6.1 | 0.08 g |
| 0.22 + HX711 at 80 SPS | 24.1 s | 6.0 | 0.07 g |
| 0.22 at 45 rpm | 18.6 s | 6.2 | 0.06 g |
| 0.22 at 60 rpm | 15.2 s | 6.0 | 0.07 g |
| 0.22 at 60 rpm + 80 SPS | 14.3 s | 6.1 | 0.07 g |

The 45 and 60 rpm rows assume pockets fill as well at that speed as at 30 rpm. That is the big unknown, and the reason for the speed test.

## What to measure on your unit

1. **A dose report on 0.20 first** (serial monitor, 115200 baud, three 18 g doses). The lines `time ... turning ... weighing ...`, `bursts ...`, `pockets turned ... g per pocket` and `weighings that would not settle` say where your minute goes. If "would not settle" is not 0, the scale is the first thing to fix (cable or trim ring touching), not speed.
2. **Flash 0.22, same three doses.** Check the report says `start: weight from before the press`, and compare times. Check five doses against your coffee scale as before.
3. **Menu > Speed test** with a cup under the spout and at least 60 g in the hopper. Listen: hammering or a stalled disc at 50 or 60 rpm means the motor has run out of torque (driver current, see the build guide). The serial monitor prints the table of grams per pocket and grams per second for each speed. Press to use the best one. The test uses 24 pockets per speed, so two neighbouring speeds can swap places from run to run; run it twice if they are close.
4. **After a speed change, dose ten times and weigh each.** Faster discs may throw beans differently, jam more, or fill pockets less evenly. If the spread on your scale gets worse or rescues appear in the report, go one speed down.
5. **Optional, hardware: HX711 at 80 SPS.** On most HX711 boards the RATE pin (15) is tied to ground; lifting it to VCC gives 80 readings a second. Set `HX_SPS` to 80 and rebuild. Then run Scale test: the noise figure should stay near what it was. Worth about a second per dose, so do it last.

## Not done, and why

- **Counting the dose while the disc turns.** The motor current and vibration disturb the load cell; the original design weighs only at rest and 0.22 keeps that.
- **Shorter settle times** (`REST_MIN_MS`, the stability limits). They depend on how the real hopper rings on the load cell, which needs a log from a unit.
- **Bigger pockets.** Two beans per pocket would halve the turning time but double the size of the last step, so accuracy would suffer. A disc that mixes large and single-bean pockets could give both; that is a mechanical project.

## Seen in passing (not changed)

After a rescue the next burst is forced to at least "pockets backed up + 2". Close to the target that can overshoot by a few tenths of a gram (seen in one simulated dose of 300 on 0.22; that code is unchanged from 0.20). Sizing that burst as "pockets backed up + the planned number" would avoid it.

# Doso

DIY coffee bean doser: firmware, a custom main board, and printed parts. It's a hobby project that
others can build from this public repo, so keep solutions simple and keep personal details out.

## Checks
- Firmware builds for two sets of hardware, and CI builds both. After a firmware change run, in
  `firmware/`: `pio run -e doso_main` and `pio run -e esp32c3`.
- Dosing logic can be compared without hardware, from the repo root:
  - original build: `g++ -O2 -std=c++17 -o sim firmware/sim/sim.cpp && ./sim --doses 20`
  - main board: the same with `-DDOSO_BOARD=1 -DHX_SPS=80`
  - The simulator's physics are guesses. Use it to compare versions, not to quote seconds or grams.

## What the files don't show
- One sketch serves both boards, and they weigh in opposite directions: the main board's scale is
  under the cup (weight gained), the original's is under the hopper (weight lost). Check both paths
  when touching dosing.
- Main board pins come from the `GPIO` table in `hardware/doso-main-board/board/generators/design.py`;
  `PINMAP.md` beside it explains why. Change the table first, then the firmware.
- Housing v2 STL and STEP files are generated. Change `cad/housing-v2/src/build_housing.py`, then run
  `export_stl.json` and `orient_stl.py` (see `print/housing-v2/README.md`). It needs the SolidCraft app
  on a Mac, so in a cloud session edit the script and say the files still need rebuilding.
- Say whether something has been measured, printed, or run on hardware. The READMEs keep "not printed"
  and "not measured" notes for this reason; update them when that changes.
- Files in `hardware/doso-main-board/pcbway-order/` describe a real order. Ask before changing them,
  because a mismatch with what was quoted costs money.

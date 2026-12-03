# Housing v2 print files

Current print files for the tower housing around the Doso main board. Every file opens in the slicer lying on its print side, so do not rotate them.

They are written by `cad/housing-v2/src/build_housing.py`, then `export_stl.json` and `orient_stl.py` in the same folder. Change the script, not the STL files.

## Parts

| File | Part | How it prints | Supports |
| --- | --- | --- | --- |
| `h01_stand` | Base and column in one piece | Floor down, 162 mm tall, 5 walls | None |
| `h02_pad` | Scale pad | Top face down | None |
| `h03_head` | Head: holds the board and the hopper piece | Floor down, 122 mm tall, 5 walls | Slicer's automatic supports: under the floor between the rails, the top of the screen window, the four peg pockets |
| `h04_hopper` | Hopper piece: plate, disc recess, corner ramps, downpipe | Standing, as it sits in the machine | None |
| `h05_hood` | Hood over the top of the disc | Top face down, pegs up | None |
| `h06_board_cover` | Cover over the board | Top face down | None |
| `h07_lid` | Hopper lid | Top face down | None |
| `h08_screen_frame` | Carries the screen on the board | Board side down, pegs up | None |
| `h09_disc` | The original Doso disc, meshed fresh from `cad/07_disc.step` | Flat, hub up | None |
| `h10_slide_bean_vault` | Slide-on insert for a dose tube | Plate down, spout up | None |

Material used so far: PETG, 0.2 mm layers.

## Screws and magnets

All M3. Screws into plastic go into a 2.6 mm pilot hole and cut their own thread.

| Where | Screw | Count | Goes in from |
| --- | --- | --- | --- |
| Load cell fixed end to the stand | M3 x 8 | 2 | Under the base, into the cell's threads |
| Pad to the load cell's free end | M3 x 10 | 2 | Under the base through the access holes, through the cell into the pad |
| Head to the stand | M3 x 8 | 2 | The head's rear face, into the two rear pegs |
| Motor to the hopper piece | M3 x 6 countersunk | 4 | The disc side, into the motor. The heads sit under the disc, so countersink the four holes by hand first (the plate is 3 mm) |
| Screen frame to the board | M3 x 6 | 2 | The back of the board, through its two top holes into the frame |
| Disc hub to the shaft | M3 grub screws, 4 mm | 2 | The side of the hub |
| Lid and board cover | 6 x 2 mm disc magnets | 8 | Pressed into their seats |

## The insert changes with the cup or tube

`h10_slide_bean_vault` is cut for one container: a tube 125 mm tall (the Craiglyn Bean Vault, from the maker's page, not measured). Its spout ends 3 mm above the tube's rim.

For a different tube, cup or jar, set `TUBE_H` in `build_housing.py` to its height in mm and rebuild. Only the insert changes. The head, the rails and the outlet stay the same, so one housing takes any number of inserts.

The gap between the head's rails is 52 mm, so an insert's plate is 51.4 mm wide. An insert from the earlier stand design (100 mm wide) does not fit.

## Alternative: rear USB through a coupler

`alt/h10_slide_bean_vault_no_hole.stl` is the slide-on insert with its 20.6 mm hole filled in (plate and spout solid), for cutting the hole in the slicer with a negative part. The hole's centre is at the part's x = 0, y = 0 as the file opens, and it runs the full 14.1 mm height. Made by closing the hole in the STL, not by the build script.

`alt/h01_stand_usb_coupler.stl` is a second version of the stand, not a replacement. Its rear port is a 90 degree USB-C female-to-female coupler (11.5 mm wide, 14.1 mm short leg, 19.9 mm long leg). The short leg points out of the back and the long leg points up the column.

The coupler comes up through the opening under the column, slides back between two spring arms and snaps in. Build it with `build_housing.py --usb-coupler`. The coupler's leg thickness is drawn as 7 mm and has not been measured. Not printed.

The standard `h01_stand` has a plain 16 x 7 mm hole through the rear wall for a USB-C cable, with nothing behind it.

## Alternative: no battery

For a plug-in-only build with the same board and no cell in the holder. Two files in `alt/`, used in place of their standard versions:

| File | Replaces | Change |
| --- | --- | --- |
| `alt/h03_head_no_battery` | `h03_head` | 124.5 mm deep instead of 129. The front wall and the board sit 4.5 mm nearer the pipe |
| `alt/h06_board_cover_no_battery` | `h06_board_cover` | 42.7 mm deep instead of 47.2, to match |

Every other part is the standard one, including the insert: it stops against the column, so its spout lines up under the outlet with either head, and with this head its finger tab sticks out 4.5 mm further. Build with `build_housing.py --no-battery`.

That 4.5 mm is all there is to gain with this board. The motor plug behind the board needs 16 mm, and it now reaches the pipe. The footprint on the counter does not change, because the base is set by the scale pad. Height and width do not change either. Not printed.

## Print status

| Part | Status |
| --- | --- |
| Hopper piece | Printed 2026-12-02, no supports, came out clean. Magnets press into its seats and hold |
| Disc, hood, stand | Printed 2026-12-02, fit not yet reported |
| Head, insert, pad, covers, screen frame | Not printed yet |

## Not checked yet

- The rear USB hole in the stand is 16 x 7 mm. The stand printed on 2026-12-02 is the earlier version, which had a 9.2 x 3.4 mm slot behind the hole that stopped a USB-C cable. The file here has that slot removed and has not been reprinted.
- The motor shaft is drawn 20 mm long. The disc's grub screws sit 14.5 mm up from the motor's face.
- The motor holes in the hopper piece are plain 3.4 mm holes with no countersink in the model.

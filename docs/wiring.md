# Wiring

Every connection, one row each. The pin numbers match firmware 0.20.

<p align="center">
  <img src="img/wiring-map.png" alt="Doso wiring map" width="560">
</p>

Three rails run round the edge of the map: ground (black), 3.3 V (orange) and 5 V (red). A dot is a joint; lines that cross without a dot are not connected.

## How power flows

```
Battery 3.7 V  ->  Charger (USB-C)  ->  Switch  ->  Boost to 5 V  ->  ESP32 5V pin and driver VM
ESP32 3V3 pin  ->  screen board, HX711, driver logic
```

Two things to know first:

- 3.3 V and ground each go to three boards from a single ESP32 pin. Join each set at one point: a strip of perfboard, or one soldered splice under heat-shrink.
- Slide the switch **off** before plugging a USB cable into the ESP32 itself. Otherwise the computer's 5 V and the boost converter's 5 V are tied together.

## 1. Power

Use your thickest wire here.

| From | To |
| --- | --- |
| Battery + | Charger B+ |
| Battery − | Charger B− |
| Charger OUT+ | Switch, middle pin |
| Switch, outer pin | Boost IN+ |
| Charger OUT− | Boost IN− |
| Boost OUT+ (5 V) | ESP32 5V |
| Boost OUT+ (5 V) | Driver VM |
| Boost OUT− | ESP32 GND |
| Boost OUT− | Driver GND (the one next to VM) |

- If the boost board has a trimmer, set it to 5.0 to 5.1 V with a multimeter **before** connecting the ESP32 or the driver.
- Solder a 100 µF capacitor across the driver's VM and GND (stripe or short leg to GND).

## 2. Screen and knob board

The 9-pin header, in the order printed on the board.

| Board pin | To | Note |
| --- | --- | --- |
| CON | not connected | |
| SDA | GPIO 4 | |
| SCL | GPIO 5 | |
| PSH | GPIO 8 | knob press |
| TRA | GPIO 20 | |
| TRB | GPIO 21 | |
| BAK | not connected | |
| GND | ESP32 GND | |
| VCC | ESP32 3V3 | 3.3 V, not 5 V |

If turning the knob clockwise makes the grams go down, swap TRA and TRB.

## 3. Scale

| From | To | Note |
| --- | --- | --- |
| Load cell red | HX711 E+ | |
| Load cell black | HX711 E− | |
| Load cell white | HX711 A− | |
| Load cell green | HX711 A+ | |
| HX711 VCC | ESP32 3V3 | |
| HX711 GND | ESP32 GND | |
| HX711 DT (DOUT) | GPIO 0 | |
| HX711 SCK | GPIO 1 | |

- B+ and B− on the HX711 stay empty.
- Keep the load cell wires away from the motor wires, and leave them slack so they do not tug on the cell.
- If the reading goes down when you add weight, swap white and green.

## 4. Motor driver and motor

TMC2209 module. Pin names vary a little between makers.

| Driver pin | To | Note |
| --- | --- | --- |
| VIO (VDD) | ESP32 3V3 | |
| GND (next to VIO) | ESP32 GND | |
| STEP | GPIO 6 | |
| DIR | GPIO 7 | |
| EN | GPIO 10 | high = motor off |
| VM | Boost OUT+ (5 V) | same wire as in section 1 |
| GND (next to VM) | Boost OUT− | |
| MS1, MS2, PDN, UART | not connected | |

- **Motor:** its four wires are two coils. One coil goes to the two A pins, the other to the two B pins. Colours differ between motors, so find the pairs with a multimeter: two wires that show a few ohms between them are one coil.
- If the disc turns the wrong way, swap the two wires of one coil, or set `DIR_FORWARD` to 0 in the firmware.
- Never plug or unplug the motor while the power is on. It can destroy the driver.

## 5. Battery gauge (optional)

Two 220 kΩ resistors make a divider for the battery symbol.

| From | To |
| --- | --- |
| Boost IN+ | Resistor 1, then GPIO 3 |
| GPIO 3 | Resistor 2, then GND |

Both resistors meet at GPIO 3. Never connect the battery to a pin without them. No resistors? Leave GPIO 3 empty and set `BATTERY_SENSE 0` in the firmware.

## Before you switch on

1. Multimeter on continuity: no beep between 5 V and ground, and none between 3.3 V and ground.
2. Motor unplugged, switch on: 5.0 to 5.1 V at the ESP32 5V pin and about 3.3 V at the 3V3 pin.
3. Switch off, plug the motor in, switch on again. Set the driver current low with its trimmer (about 0.4 A to start).
4. Flash the firmware, then run **Purge** from the menu to check the disc turns.

## Where the wires go in the base

The three boards sit on the deck with their pins pointing **down** through openings. Every jumper plugs in from underneath, and all the wire lives in the 15 mm cellar closed by the tray, so nothing can lean on the load cell.

The motor cable is the only thing that bridges the weighed hopper and the base. Lay it loosely, with a slack loop. On the first unit, a tight motor cable was the main cause of a drifting scale.

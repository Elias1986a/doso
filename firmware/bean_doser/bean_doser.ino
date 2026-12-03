/*
  Bean Doser firmware 0.25. One sketch, two builds (DOSO_BOARD, chosen by itself from the chip):

  1  Doso main board: ESP32-S3-MINI-1, ADS1232 + 500 g load cell UNDER THE CUP, Waveshare 2.42" SSD1309 OLED on SPI
     (mounted upside down, turned in firmware), TMC2209 set up over its UART, 12 V motor supply switched by the board,
     18650 with charger, no power switch (hold the knob 3 s = off, press = on).
     Pins follow hardware/doso-main-board/board/PINMAP.md.
  0  The original build: ESP32-C3 SuperMini, 0.96" SSD1306 or 1.3" SH1106 OLED on I2C, HX711 + 1 kg load cell UNDER THE
     HOPPER, TMC2209 module (STEP/DIR/EN).
  Both: EC11 push-knob, pancake NEMA 17 on a 12-pocket disc.

  How it doses. On the main board the cup stands on the scale and the dose is the weight the cup has gained; on the
  original build the hopper, disc and motor sit on the scale and the dose is the weight the hopper has lost. Everything
  else is the same (the comments below say "hopper" and "leaving" for both):
  1. Weigh at rest.
  2. Turn the disc a planned number of pockets, at full speed: as many as can go without passing the target, from what
     a pocket has been delivering (learned).
  3. Stop, switch the motor off (its drive current disturbs the load cell), wait until the scale is steady, weigh.
     The dose is only ever counted from these weights at rest.
  4. Repeat until the dose is there to within half a bean.

  Stalls: only weights at rest decide. Only when DRY_LIMIT pockets in a row have delivered less than DRY_FRACTION of what
  they should does it act: back up a pocket and a half and carry on the same way; if that keeps failing, back up further
  with a few shakes; only then turn round and dose the other way, far enough for the beans to reach the hole. A burst that
  delivers resets this. While the disc turns, LIVE_CHECK may end a burst early so it can weigh, but decides nothing.

  Main board only: AUTO mode starts the dose by itself when a cup it knows is put on the empty pad (three presses switch
  between MANUAL and AUTO; a cup becomes known by starting a dose into it with a press). In both modes a press during a
  dose pauses it and a press carries on, a cup lifted during a dose pauses it and putting it back carries on, and a
  hopper that runs empty pauses for a refill instead of ending the dose.

  Controls: turn = set dose (0.1 g), press = start (main board: pause / carry on; original: stop), hold = stop a dose,
            double press = next preset,
            hold = menu (Calibrate, Check scale, Zero, Purge, Scale test, Speed test, Contact check (original build),
                   Clear feedback, Forget cups (main board), Update (Wi-Fi), Power off (main board), Back).
            After a dose: turn = enter what your own scale says, so later doses are corrected.
  It learns and remembers: grams per pocket and its spread, and the weight of a bean.

  Libraries: U8g2 (olikraus). Arduino IDE board: "ESP32S3 Dev Module" (main board) or "ESP32C3 Dev Module" (original),
  USB CDC On Boot: Enabled.

  The ADS1232 is read the way its datasheet describes (figures 8-2 and 8-6). Decent Espresso's open scale
  (github.com/decentespresso/openscale and its ADS1232_ADC library) runs the same chip and screen and was the reference
  for the power-up sequence and the 80 readings per second setting.
*/
#ifndef HOST_SIM
#include <Arduino.h>
#include <Wire.h>
#include <U8g2lib.h>
#include <Preferences.h>
#include "esp_timer.h"
#include <math.h>
#if defined(CONFIG_IDF_TARGET_ESP32S3)
#include <SPI.h>
#include "esp_sleep.h"
#include "driver/rtc_io.h"
#endif
#endif
// ------------------------------------------------------------------ firmware update without a cable (menu: "Update (Wi-Fi)")
// The doser becomes its own Wi-Fi access point; nothing about your home network is stored. Join it with a laptop or phone
// and open http://192.168.4.1 to upload the .bin file (Arduino IDE: Sketch > Export Compiled Binary).
// The same mode also shows up in the Arduino IDE as a network port called "doso". Change the password before the first upload.
#define FW_VERSION "0.25"
#ifndef OTA_UPDATE
#define OTA_UPDATE 1
#endif
#define OTA_SSID "Doso-update"
#define OTA_PASS "dosoupdate"              // at least 8 characters: Wi-Fi password, and the password the Arduino IDE asks for
#define OTA_TIMEOUT_MS 600000UL            // back to normal after 10 minutes without an upload
#if !defined(HOST_SIM) && OTA_UPDATE
#include <WiFi.h>
#include <WebServer.h>
#include <Update.h>
#include <ArduinoOTA.h>
#endif
#include <stdarg.h>
#include <stdio.h>
#include <string.h>

// Kept up here on purpose: the Arduino IDE writes its own function declarations near the top of the file,
// and they must come after this type.
enum State { IDLE, PREP, BURST, UNJAM, REST, DONE, FAULT, MENU, PURGE, CAL_SET, CAL_MEASURE, CAL_RESULT, FEEDBACK, ZERO_WAIT, SCALE_TEST, SPEED_TEST, CONTACT, PAUSED };

// ------------------------------------------------------------------ which hardware
#ifndef DOSO_BOARD
#if defined(CONFIG_IDF_TARGET_ESP32S3)
#define DOSO_BOARD 1                       // Doso main board
#else
#define DOSO_BOARD 0                       // original build (also what the desktop simulator runs unless told otherwise)
#endif
#endif
// Where the scale sits. Under the cup, weight arriving is the dose; under the hopper, weight leaving is.
#define SCALE_UNDER_CUP (DOSO_BOARD == 1)
const float FLOW = SCALE_UNDER_CUP ? -1.0f : 1.0f;   // grams dosed = FLOW x (reading at the start - reading now) / counts per gram

// ------------------------------------------------------------------ pins
#if DOSO_BOARD == 1
// Doso main board, ESP32-S3-MINI-1. From hardware/doso-main-board/board/PINMAP.md (pin plan of 2026-12-01).
const int PIN_OLED_MOSI = 2, PIN_OLED_SCK = 4, PIN_OLED_DC = 47, PIN_OLED_RST = 9;   // screen, 4-wire SPI; its CS is tied to ground on the board
const int PIN_HX_DT = 38, PIN_HX_SCK = 39;          // ADS1232 DRDY/DOUT and SCLK (names kept from the HX711: same two-wire reading)
const int PIN_SCALE_PDWN = 40, PIN_SCALE_SPEED = 41, PIN_SCALE_A0 = 42;   // ADS1232 power-down (low = off), 80/10 readings per second, cell 1/2
const int PIN_STEP = 12, PIN_DIR = 11, PIN_EN = 16; // TMC2209 (EN is active low)
const int PIN_DRV_TX = 13, PIN_DRV_RX = 14, PIN_DRV_DIAG = 15;   // TMC2209 one-wire UART (TX through 1k on the board) and DIAG
const int PIN_SCALE_PWR = -1;                       // load cell supply switch (high = on). -1 = not on this board: the supply is always on.
                                                    // A planned board change puts it on GPIO37: set 37 here once PINMAP.md says it landed
const int PIN_BOOST_EN = 10;                        // high = 12 V motor supply on
const int PIN_ENC_A = 17, PIN_ENC_B = 18, PIN_ENC_SW = 21;   // knob; the push also wakes the board from power-off
const int PIN_VBAT = 1;                             // battery voltage through two equal resistors
const int PIN_CHG_STAT = 5, PIN_USB_PGOOD = 6;      // charger: low = charging, low = USB power present
const int PIN_CHG_EN1 = 7, PIN_CHG_EN2 = 8;         // charger input limit. Left alone: the board's resistors choose 500 mA, safe on any USB port
#else
// Original build, ESP32-C3 SuperMini (see the build guide)
const int PIN_SDA = 4, PIN_SCL = 5;        // OLED
const int PIN_HX_DT = 0, PIN_HX_SCK = 1;   // HX711
const int PIN_STEP = 6, PIN_DIR = 7, PIN_EN = 10;   // TMC2209 (EN is active low)
const int PIN_ENC_A = 20, PIN_ENC_B = 21, PIN_ENC_SW = 8;   // TRA, TRB, PSH on the screen + knob board
const int PIN_VBAT = 3;                    // battery voltage through two equal resistors (see README)
#endif
#define BATTERY_SENSE 1                    // 0 = no divider fitted, hides the battery symbol
const float VBAT_DIVIDER = 2.0f;           // (R1 + R2) / R2
const int   VBAT_EMPTY_MV = 3300, VBAT_FULL_MV = 4150;
const int   ENC_REVERSE = 0;               // 1 = the knob counts the wrong way round
#if DOSO_BOARD == 1
// ---- main board only
#define OLED_ROTATION U8G2_R2              // the screen is mounted upside down: R2 = turned 180 degrees, R0 = as printed on the module
// Motor current, set in the driver over its UART: IRUN 0 to 31. With the board's 0.22 ohm sense resistors
// RMS amps = (IRUN + 1) / 32 x 0.96. 16 = about 0.5 A, half of what the 17HS08-1004S may take. On battery the board can
// only promise the motor 0.4 A at 12 V (the cell's protection trips above that), so do not raise this without measuring.
const int   MOTOR_IRUN = 16;
const int   MOTOR_IHOLD = 8;               // current at standstill between the moves of a rescue (the driver is off while weighing)
const uint32_t BOOST_START_MS = 40;        // 12 V supply: time to come up before the driver is spoken to
const uint32_t BOOST_HOLD_MS = 4000;       // and it is switched off again when the motor has been off this long
const int   VBAT_MIN_DOSE_MV = 3300;       // on battery, below this the 12 V supply cannot be relied on: no dosing
const uint32_t POWER_OFF_MS = 600000;      // untouched this long while idle: power off (press the knob to wake)
const float PAD_MAX_G       = 450.0f;      // the cell is good for 500 g: refuse a dose that would take the pad past this
const float CUP_GONE_G      = 5.0f;        // the pad got lighter by this much during a dose: the cup was taken away or shifted
const uint32_t CUP_WAIT_MS  = 60000;       // a dose paused for a lifted cup waits this long for it to come back, then ends
const float PAUSE_SAME_G    = 1.5f;        // back on the pad within this of what was counted: it is the same cup, weigh it afresh
const uint32_t REFILL_WAIT_MS = 300000;    // a dose paused for an empty hopper waits this long for a refill and a press
// ---- AUTO mode: the dose starts when a cup is put on the empty pad
const float AUTO_MIN_G      = 5.0f;        // lighter than this is not a cup
const float AUTO_MAX_G      = 300.0f;      // heavier than this is not a cup either
const float AUTO_EMPTY_G    = 1.5f;        // the pad counts as empty below this; only an emptied pad makes it ready for the next cup
const float ZERO_TRACK_G    = 1.0f;        // an empty pad within this of zero is slowly pulled to zero, so drift cannot look like a cup
const uint32_t AUTO_SETTLE_MS = 500;       // a cup (new, or put back) must show the same steady weight for this long: the hand has let go
const float AUTO_SETTLE_G   = 0.3f;
#endif
const int   CUPS_MAX        = 4;           // cups remembered. A fifth replaces the one remembered longest ago
const float CUP_MATCH_G     = 2.0f;        // AUTO starts only for something within this of a remembered cup's empty weight
const uint32_t PURGE_IDLE_MS = 3000;       // Purge ends by itself when nothing has landed on the pad for this long
const float PURGE_GAIN_G    = 0.15f;       // "something landed" = the pad got heavier by this much

// ------------------------------------------------------------------ machine constants
const int   MICROSTEPS      = 8;            // TMC2209 with MS1/MS2 left low
const float STEPS_PER_REV   = 200.0f * MICROSTEPS;
const int   POCKETS         = 12;
#ifndef TILTED_HOPPER
#define TILTED_HOPPER 1                     // 1 = second hopper (tilted disc, drop hole at the back); 0 = first hopper (flat disc under a cover)
#endif
#ifndef BAFFLE
#define BAFFLE 0                            // tilted hopper only: 1 = with the baffle over the disc, 0 = without it (cap only)
#endif
const int   DIR_FORWARD     = 1;            // Tilted hopper: Purge must carry the beans up the BACK half of the disc (the drop hole's side).
                                            // If Purge carries them up the front half, set this to 0. Flat hopper: either way works.
#ifndef HX_SPS
#if DOSO_BOARD == 1
#define HX_SPS 80                           // ADS1232: 80 or 10 (the firmware sets the chip's SPEED pin to match)
#else
#define HX_SPS 10                           // 10 as delivered; 80 if you set the HX711 RATE pin high (faster weighing)
#endif
#endif

// ------------------------------------------------------------------ tuning
const float FAST_RPM        = 30.0f;        // speed of a burst: about 6 pockets per second. Menu > Speed test measures a better one
                                            // for your unit and keeps it; this is only the starting value
const float SLOW_RPM        = 20.0f;        // speed of one- and two-pocket moves and of rescue moves
const float RAMP_START_RPM  = 8.0f;         // every move starts this slow and speeds up, so a loaded disc does not stall at the start
const float RAMP_RPM_PER_S  = 200.0f;
const uint32_t MOTOR_WAKE_MS = 30;          // the motor is switched off for every weighing: wait this long after switching it back on
const int   N_PRESETS       = 3;
const uint32_t DOUBLE_MS    = 350;          // two presses within this time = next preset
const float HALF_BEAN_G     = 0.07f;        // finish when closer than this to the target (before a bean weight is learned)
// ---- bursts
const int   MAX_BURST_POCKETS = 48;         // longest burst: four turns of the disc, eight seconds
const int   MAX_FIRST_BURST = 132;          // the first burst of a dose with known beans may go this far (11 turns): most of the dose
                                            // in one go instead of three bursts with a weighing between each
const int   PROBE_POCKETS   = 6;            // first burst of a dose while the yield is still unknown: short, to see what a pocket delivers
const int   KNOWN_AFTER     = 60;           // once this many pockets have been learned from, a dose starts with a full-size burst
const float PLAN_SIGMAS     = 2.0f;         // a burst is sized to stay this many standard deviations short of the target
const float PLAN_SYSTEMATIC = 0.15f;        // and to allow for the learned yield being this far off
const float PLAN_SYSTEMATIC_DOSE = 0.06f;   // once this dose has shown what a pocket gives today (DOSE_KNOWN_AFTER pockets), allow only this
const int   DOSE_KNOWN_AFTER = 24;
const float LIVE_GUARD_G    = 1.5f;         // during a burst, stop early if the scale (rough, motor running) already shows the dose within this
const int   YIELD_MEMORY    = 150;          // grams per pocket is the average over about this many recent pockets (roughly one dose)
// ---- weighing at rest
#if SCALE_UNDER_CUP
const uint32_t REST_MIN_MS  = 350;          // after the motor stops, ignore the scale for this long: the last beans are still falling
                                            // into the cup (a guess until measured on a unit; the hopper build sees a bean the moment it leaves)
#else
const uint32_t REST_MIN_MS  = 200;          // after the motor stops, ignore the scale for this long
#endif
const uint32_t REST_MAX_MS  = 2500;         // give up waiting for a steady scale after this long and take the middle reading
const float STABLE_SPREAD_G = 0.20f;        // "steady" = this many readings in a row within this spread
// Weights at rest are judged on short block averages: one reading (100 ms) at 10 SPS, four readings (50 ms) at 80 SPS.
// So at 80 SPS every weighing takes half as long, from three times as many readings.
const int   BLOCK_N         = HX_SPS >= 40 ? HX_SPS / 20 : 1;   // readings in one block
const int   REST_BLOCKS     = 4;            // blocks averaged for a weight at rest
const int   REST_BLOCKS_COARSE = 3;         // while more than COARSE_ABOVE_G is still missing: fewer, shorter pause
const float COARSE_ABOVE_G  = 2.0f;
const int   REST_BLOCKS_FINE = 6;           // and for the weighing that may end the dose: closer than FINE_MARGIN_G to stopping
const float FINE_MARGIN_G   = 0.10f;
const int   PRE_BLOCKS      = 8;            // a dose starts from the weight the hopper had just before the press, if it was steady this long
// ---- stalls. One rule: over at least this many pockets (not counting pockets known to be empty), less than DRY_FRACTION of
// what they should have delivered has left the hopper. Judged from the weight at the start of the stretch to the weight now,
// so the wobble of single readings neither adds up nor hides a stall.
const float DRY_LIMIT       = 4.0f;
const float DRY_FRACTION    = 0.25f;
// While it turns it watches for two signs of a stall: weight not leaving, and the scale shaking much harder than it did at
// the start of the same burst. Either one only ends the burst early so it can weigh; neither decides anything by itself.
// If such a stop turns out to have been a false alarm three times in one dose, the watching is switched off for the rest
// of that dose. Set LIVE_CHECK to false to switch it off altogether (the disc then always finishes its burst).
const bool  LIVE_CHECK      = true;
const float LIVE_MIN_G      = 0.7f;         // look back over a stretch that should have delivered this much ...
const float LIVE_FRACTION   = 0.20f;        // ... and stop to weigh if less than this share of it left the scale, twice in a row
const float LIVE_SHAKE_X    = 3.0f;         // shaking: this many times rougher than the start of a burst usually is in this dose, three readings in a row
const int   LIVE_FALSE_MAX  = 3;
const float JOLT_NEG_G      = 0.50f;        // the hopper cannot get heavier during a burst: more than this = the scale was knocked
const float RISE_G          = 0.10f;        // heavier by more than this but less than a knock: something touching the hopper let go or pressed (counted for the report)
// What it does about it, one rung per time it happens in a row: back up this far (tenths of a pocket), shake this often,
// or turn round and dose the other way. After the last rung it stops and asks for help.
const int   RESCUE_STEPS    = 6;
const int   RESCUE_BACK[RESCUE_STEPS]   = { 15, 15, 30, 0, 30, 0 };
const int   RESCUE_SHAKES[RESCUE_STEPS] = {  0,  0,  2, 0,  2, 0 };
const bool  RESCUE_TURN[RESCUE_STEPS]   = { false, false, false, true, false, true };
// After the disc turns round, the pockets on their way to the drop hole are empty: this much travel (tenths of a pocket) drops nothing.
// The first burst after a turn-round always goes at least this far plus two pockets.
#if TILTED_HOPPER && BAFFLE
// The drop hole sits to one side of the disc, so the two directions differ: forward, a pocket leaves the pool and reaches
// the hole 1.4 pockets later; backward it goes the long way, over the top, 5.9 pockets.
const int   FLIP_DEAD_FWD = 14, FLIP_DEAD_BACK = 59;
#elif TILTED_HOPPER
const int   FLIP_DEAD_FWD = 5, FLIP_DEAD_BACK = 5;     // no baffle: beans lie on the whole disc, every pocket arrives full from either side
#else
const int   FLIP_DEAD_FWD = 12, FLIP_DEAD_BACK = 12;   // flat disc: the pockets under the cover, the same both ways
#endif
const int   MAX_JAMS_PER_DOSE = 30;         // a dose that needs more rescues than this stops anyway
const uint32_t DOSE_TIMEOUT_MS = 150000;    // and so does one that takes longer than this
const int   SHAKE_TENTHS    = 4;            // size of one shake, in tenths of a pocket
const uint32_t PRESS_SETTLE_MS = 900;       // after a press of the knob, wait this long before weighing: the press itself shakes the scale
const uint32_t RECOVERY_REST_MS = 150;      // pause after a rescue move
const float EMPTY_BELOW_G   = 4.0f;         // with less than this in the hopper a dry disc means "empty", not "jammed"
const float DOSE_MIN_G = 1.0f, DOSE_MAX_G = 60.0f;
#if DOSO_BOARD == 1
const float DEFAULT_COUNTS_PER_G = 4300.0f; // rough value for a 500 g, 1 mV/V cell on the ADS1232 at gain 128; calibrate once
#else
const float DEFAULT_COUNTS_PER_G = 2100.0f; // rough value for a 1 kg, 1 mV/V cell; calibrate once
#endif
const uint32_t DISPLAY_SLEEP_MS = 120000;
// ---- calibration and scale check with a reference weight (menu: Calibrate, Check scale)
// The dose is a difference between two weights taken seconds apart, so only the scale factor (counts per gram) decides
// how accurate it is; where zero sits does not matter. Both routines therefore work with beans in the hopper, take every
// number as a steady average with the weight off before and after it (so slow creep cancels), and notice by themselves
// when the weight goes on and comes off. A press does the same as noticing, for a weight too light to be seen.
const float CAL_REF_DEFAULT  = 100.0f;      // the reference weight offered first (grams); the last one used is remembered
const float CAL_STEADY_G     = 0.03f;       // steady = two one-second averages in a row within this of each other
const uint32_t CAL_STEADY_MAX_MS = 20000;   // give up if the scale will not settle for this long
const float CAL_AGREE_G      = 0.10f;       // calibration: two placements of the weight must agree this closely, or it takes a third
const float CHECK_TOL_PCT    = 0.20f;       // check: the weight must read within this share of its value (0.2% = 100 g reads 99.8 to 100.2)
const float CHECK_BASE_G     = 0.15f;       // check: the empty-of-weight reading before and after must agree this closely
const int   CHECK_EVERY_DOSES = 250;        // idle screen suggests a check after this many doses since the last check or calibration
const float CHECK_TEMP_C     = 10.0f;       // ... or when the chip temperature is this far from where it was at calibration
const float ERR_EMA          = 0.1f;        // dose error statistics follow roughly the last ten doses
// ---- feedback: after a dose, turn the knob to the weight your own scale shows and press. The doser cannot see beans that
// fall after its last weighing, or stay behind in the chute; this is how it finds out. It keeps one number, the usual
// difference between what really came out and what it counted, and aims every later dose that much the other way.
const float FB_MAX_ENTRY_G   = 2.0f;        // an entry further than this from what was counted is taken for a slip of the knob and ignored
const float FB_MAX_G         = 1.0f;        // the correction never grows beyond this
const float FB_GAIN_FIRST    = 0.5f;        // how much of a new entry is believed: the first two entries ...
const float FB_GAIN          = 0.25f;       // ... and every one after (beans come one at a time, so single doses scatter)
const uint32_t FB_TIMEOUT_MS = 30000;       // an entry left alone this long is dropped
// Contact check (menu): with the hopper empty, turn the disc a full turn, switch the motor off, weigh, and repeat. With nothing
// touching the weighed core every weight lands on the first one. A motor cable that is tight or rubs, or a trim ring that
// touches the hopper, gets shaken into a new position by every turn, and the weight jumps by a different amount each time.
const int   CONTACT_CYCLES  = 6;
const uint32_t CONTACT_REST_MS  = 1500;    // motor off this long before each weighing
const uint32_t CONTACT_CREEP_MS = 10000;   // after the last turn, wait this long and weigh once more: a cable that is still relaxing shows here
const float CONTACT_OK_G    = 0.05f;       // every weight within this of the first one: nothing is touching
const float CONTACT_BAD_G   = 0.15f;       // any weight further off than this: something is touching. In between: borderline

struct Settings {
  float target; float cal; long empty; bool calibrated; float preset[3]; int active;
  float beanG;                      // weight of one bean (learned from single-pocket moves)
  float pocketG, pocketVar;         // grams one pocket delivers on average, and the variance of that
  int   learned;                    // pockets of evidence behind pocketG (up to YIELD_MEMORY)
  // calibration record
  float calRef;                     // reference weight last used (grams)
  float calRep;                     // how closely the placements agreed at the last calibration (grams on the reference)
  float calTemp;                    // chip temperature at the last calibration (NAN if unknown)
  long  doses;                      // doses completed, ever
  long  calDoses, chkDoses;         // the dose count at the last calibration, and at the last check or calibration
  float chkPct;                     // result of the last check: error in percent of the reference
  bool  chkFail;                    // the last check was outside CHECK_TOL_PCT and no calibration has followed
  float errMean, errSq;             // finished doses: running mean of (counted - aimed for) and of its square
  float fbBias;                     // learned from feedback: grams that really come out beyond what is counted
  int   fbN;                        // feedback entries behind it
  float fastRpm;                    // burst speed (FAST_RPM until a speed test chooses another)
  bool  autoMode;                   // main board: true = AUTO (a cup on the pad starts the dose), false = MANUAL (a press does)
  float cup[4];                     // main board: empty weights of the cups it knows (0 = free slot), learned from doses started with a press
  int   cupNext;                    // the slot the next new cup goes into
};
static Settings S = { 18.0f, DEFAULT_COUNTS_PER_G, 0, false, { 18.0f, 15.0f, 30.0f }, 0, 0.14f, 0.14f, 0.01f, 0,
                      CAL_REF_DEFAULT, 0.0f, NAN, 0, 0, 0, 0.0f, false, 0.0f, 0.0f, 0.0f, 0, FAST_RPM, false, { 0, 0, 0, 0 }, 0 };
// ---- the menu: which entries this build has, in order
enum MenuId { M_CAL, M_CHECK, M_ZERO, M_PURGE, M_SCALE, M_SPEED, M_CONTACT, M_CLEARFB, M_CUPS, M_OTA, M_OFF, M_BACK };
static const uint8_t MENU_IDS[] = { M_CAL, M_CHECK, M_ZERO, M_PURGE, M_SCALE, M_SPEED,
#if !SCALE_UNDER_CUP
  M_CONTACT,                                // only means something with the hopper on the scale
#endif
  M_CLEARFB,
#if SCALE_UNDER_CUP
  M_CUPS,
#endif
  M_OTA,
#if DOSO_BOARD == 1
  M_OFF,
#endif
  M_BACK };
#define MENU_N ((int)(sizeof MENU_IDS / sizeof MENU_IDS[0]))
static int dirNow = DIR_FORWARD;            // the way the disc is dosing right now
static int jams = 0;                        // rescues in the current dose (shown on the done screen)
static int jolts = 0;                       // times the scale was knocked in the current dose (shown on the done screen)

// ================================================================== hardware layer
#ifndef HOST_SIM
static Preferences prefs;
#if DOSO_BOARD == 1
// Waveshare 2.42" OLED, SSD1309, 4-wire SPI as the module ships. No CS pin: it is tied to ground on the board.
// If the picture sits two pixels to one side, the panel wants the NONAME2 variant instead of NONAME0.
static U8G2_SSD1309_128X64_NONAME0_F_4W_HW_SPI oled(OLED_ROTATION, U8X8_PIN_NONE, PIN_OLED_DC, PIN_OLED_RST);
#else
// Screen type: 1 = 0.96" SSD1306 (the combined OLED + EC11 board), 0 = 1.3" SH1106
#define OLED_SSD1306 1
#if OLED_SSD1306
static U8G2_SSD1306_128X64_NONAME_F_HW_I2C oled(U8G2_R0, U8X8_PIN_NONE);
#else
static U8G2_SH1106_128X64_NONAME_F_HW_I2C oled(U8G2_R0, U8X8_PIN_NONE);
#endif
#endif

// ---- scale. HX711 and ADS1232 are read the same way: DOUT low = a reading is waiting, 24 clock pulses shift it out,
// and a 25th finishes it (HX711: selects channel A at gain 128 for the next one; ADS1232: puts DOUT back high).
#if DOSO_BOARD == 1
static void scaleBegin() {                   // ADS1232 datasheet figure 8-6: PDWN low, high for 26 us, low for 26 us, high
  pinMode(PIN_SCALE_PDWN, OUTPUT);  digitalWrite(PIN_SCALE_PDWN, LOW);
  pinMode(PIN_SCALE_SPEED, OUTPUT); digitalWrite(PIN_SCALE_SPEED, HX_SPS >= 40 ? HIGH : LOW);
  pinMode(PIN_SCALE_A0, OUTPUT);    digitalWrite(PIN_SCALE_A0, LOW);      // cell 1 (the plug marked CELL 1)
  if (PIN_SCALE_PWR >= 0) { pinMode(PIN_SCALE_PWR, OUTPUT); digitalWrite(PIN_SCALE_PWR, HIGH); delay(5); }   // cell supply first, then the chip
  delay(2);
  digitalWrite(PIN_SCALE_PDWN, HIGH); delayMicroseconds(40);
  digitalWrite(PIN_SCALE_PDWN, LOW);  delayMicroseconds(40);
  digitalWrite(PIN_SCALE_PDWN, HIGH);
}
#endif
bool scaleReady() { return digitalRead(PIN_HX_DT) == LOW; }
long scaleRead() {
  long v = 0;
  noInterrupts();
  for (int i = 0; i < 24; i++) {
    digitalWrite(PIN_HX_SCK, HIGH); delayMicroseconds(1);
    v = (v << 1) | (digitalRead(PIN_HX_DT) ? 1 : 0);
    digitalWrite(PIN_HX_SCK, LOW);  delayMicroseconds(1);
  }
  digitalWrite(PIN_HX_SCK, HIGH); delayMicroseconds(1);   // 25th pulse
  digitalWrite(PIN_HX_SCK, LOW);
  interrupts();
  if (v & 0x800000L) v -= 0x1000000L;
  return v;
}

// ---- motor: step pulses come from a timer, so the display never stalls them. Every move starts slowly and speeds up.
static esp_timer_handle_t stepTimer = nullptr;
static volatile long stepsLeft = 0;          // > 0 finite move, -1 continuous, 0 stopped
static volatile float stepRpm = 0, stepRpmTarget = 0;
static bool motorOn = false;
#if DOSO_BOARD == 1
// ---- main board: the 12 V supply and the driver's settings.
// The TMC2209 forgets everything when its 12 V goes, so it is set up again each time the supply comes on: current by
// register (its VREF pin is open), 8 microsteps from its MS pins (both grounded), quiet stealthChop as it powers up.
// One-wire UART, datasheet chapter 4: sync 0x05, address 0, register (+0x80 to write), four data bytes, CRC.
static bool boostOn = false, drvOk = false; static uint32_t tMotorOff = 0;
static uint8_t tmcCrc(const uint8_t *d, int n) {
  uint8_t crc = 0;
  for (int i = 0; i < n; i++) {
    uint8_t b = d[i];
    for (int j = 0; j < 8; j++) { crc = ((crc >> 7) ^ (b & 1)) ? (uint8_t)((crc << 1) ^ 0x07) : (uint8_t)(crc << 1); b >>= 1; }
  }
  return crc;
}
static void tmcWrite(uint8_t reg, uint32_t v) {
  uint8_t d[8] = { 0x05, 0x00, (uint8_t)(reg | 0x80), (uint8_t)(v >> 24), (uint8_t)(v >> 16), (uint8_t)(v >> 8), (uint8_t)v, 0 };
  d[7] = tmcCrc(d, 7);
  Serial1.write(d, 8); Serial1.flush();
}
static bool tmcRead(uint8_t reg, uint32_t *v) {
  while (Serial1.available()) Serial1.read();
  uint8_t q[4] = { 0x05, 0x00, reg, 0 }; q[3] = tmcCrc(q, 3);
  Serial1.write(q, 4); Serial1.flush();
  uint8_t r[16]; int n = 0; uint32_t t0 = millis();          // our own four bytes come back first (one wire), then eight from the driver
  while (n < 12 && millis() - t0 < 12) { if (Serial1.available()) r[n++] = (uint8_t)Serial1.read(); else delayMicroseconds(200); }
  for (int i = 0; i + 8 <= n; i++)
    if (r[i] == 0x05 && r[i + 1] == 0xFF && r[i + 2] == reg && tmcCrc(r + i, 7) == r[i + 7]) {
      *v = ((uint32_t)r[i + 3] << 24) | ((uint32_t)r[i + 4] << 16) | ((uint32_t)r[i + 5] << 8) | r[i + 6];
      return true;
    }
  return false;
}
static void drvPowerOn() {
  digitalWrite(PIN_EN, HIGH);                               // outputs off until the current is set
  digitalWrite(PIN_BOOST_EN, HIGH); boostOn = true;
  delay(BOOST_START_MS);
  Serial1.begin(115200, SERIAL_8N1, PIN_DRV_RX, PIN_DRV_TX);
  delay(2);                                                 // the line idles high for a few bit times before the first byte
  uint32_t n0 = 0, n1 = 0;
  bool a = tmcRead(0x02, &n0);                              // IFCNT: counts the writes the driver accepted
  tmcWrite(0x00, 0x00000140UL);                             // GCONF: current from IRUN (not VREF), UART on the PDN pin, microsteps from the MS pins
  tmcWrite(0x10, ((uint32_t)2 << 16) | ((uint32_t)(MOTOR_IRUN & 31) << 8) | (uint32_t)(MOTOR_IHOLD & 31));   // IHOLD_IRUN
  bool b = tmcRead(0x02, &n1);
  drvOk = a && b && (uint8_t)(n1 - n0) == 2;                // told to "?" on the serial monitor; a move is not refused over it
}
static void drvPowerOff() {                                 // nothing may hold a driver pin high while its supply is off
  Serial1.end();
  pinMode(PIN_DRV_TX, OUTPUT); digitalWrite(PIN_DRV_TX, LOW);
  digitalWrite(PIN_STEP, LOW); digitalWrite(PIN_DIR, LOW); digitalWrite(PIN_EN, LOW);
  digitalWrite(PIN_BOOST_EN, LOW); boostOn = false;
}
#endif
static void stepCallback(void *) {
  if (stepsLeft == 0) return;
  digitalWrite(PIN_STEP, HIGH); delayMicroseconds(3); digitalWrite(PIN_STEP, LOW);
  if (stepsLeft > 0) stepsLeft = stepsLeft - 1;
  if (stepsLeft == 0) return;
  float us = 60e6f / (stepRpm * STEPS_PER_REV);
  if (stepRpm < stepRpmTarget) {
    float r = stepRpm + RAMP_RPM_PER_S * us * 1e-6f;
    stepRpm = r > stepRpmTarget ? stepRpmTarget : r;
    us = 60e6f / (stepRpm * STEPS_PER_REV);
  }
  esp_timer_start_once(stepTimer, (uint64_t)us);
}
static void motorStart(float rpm, int dir, long steps) {
  stepsLeft = 0;
  esp_timer_stop(stepTimer);
  bool wasOn = motorOn;
#if DOSO_BOARD == 1
  if (!boostOn) drvPowerOn();
#endif
  digitalWrite(PIN_EN, LOW); motorOn = true;
  digitalWrite(PIN_DIR, dir ? HIGH : LOW);
  stepRpmTarget = rpm; stepRpm = rpm < RAMP_START_RPM ? rpm : RAMP_START_RPM;
  stepsLeft = steps;
  esp_timer_start_once(stepTimer, wasOn ? 2000 : MOTOR_WAKE_MS * 1000);   // time for the direction to settle, or for the driver to wake up
}
void motorRun(float rpm, int dir)              { motorStart(rpm, dir, -1); }
void motorMove(long steps, float rpm, int dir) { if (steps > 0) motorStart(rpm, dir, steps); }
void motorStop()                               { stepsLeft = 0; esp_timer_stop(stepTimer); }
bool motorBusy()                               { return stepsLeft != 0; }
long motorStepsLeft()                          { long n = stepsLeft; return n < 0 ? 0 : n; }
#if DOSO_BOARD == 1
void motorEnable(bool on) {
  if (!on && motorOn) tMotorOff = millis();
  if (on && !boostOn) drvPowerOn();
  if (boostOn) digitalWrite(PIN_EN, on ? LOW : HIGH);       // with the supply off the pin stays low (see drvPowerOff)
  motorOn = on;
}
#else
void motorEnable(bool on)                      { digitalWrite(PIN_EN, on ? LOW : HIGH); motorOn = on; }
#endif

// ---- knob
static volatile int encAcc = 0;
static volatile uint8_t encState = 0;
static void IRAM_ATTR encIsr() {
  static const int8_t T[16] = { 0, -1, 1, 0, 1, 0, 0, -1, -1, 0, 0, 1, 0, 1, -1, 0 };
  uint8_t s = ENC_REVERSE ? (uint8_t)((digitalRead(PIN_ENC_B) << 1) | digitalRead(PIN_ENC_A))
                          : (uint8_t)((digitalRead(PIN_ENC_A) << 1) | digitalRead(PIN_ENC_B));
  encState = ((encState << 2) | s) & 0x0F;
  encAcc = encAcc + T[encState];
}
int encoderTake() {                          // whole detents since the last call
  noInterrupts(); int d = encAcc / 4; encAcc -= d * 4; interrupts();
  return d;
}
bool buttonDown() { return digitalRead(PIN_ENC_SW) == LOW; }

// ---- storage
static float okf(float v, float lo, float hi, float def) { return (v >= lo && v <= hi) ? v : def; }   // also rejects NaN
void storeLoad() {
  prefs.begin("doser", true);
  S.target = prefs.getFloat("target", S.target);
  S.cal = prefs.getFloat("cal", S.cal);
  S.empty = prefs.getLong("empty", S.empty);
  S.calibrated = prefs.getBool("calok", false);
  S.preset[0] = prefs.getFloat("p0", S.preset[0]); S.preset[1] = prefs.getFloat("p1", S.preset[1]); S.preset[2] = prefs.getFloat("p2", S.preset[2]);
  S.active = prefs.getInt("act", 0); if (S.active < 0 || S.active >= N_PRESETS) S.active = 0;
  S.beanG      = okf(prefs.getFloat("bean", S.beanG), 0.05f, 0.40f, 0.14f);
  S.learned = prefs.getInt("lrn", 0); if (S.learned < 0 || S.learned > YIELD_MEMORY) S.learned = 0;
  S.pocketG    = okf(prefs.getFloat("pkg", S.pocketG), 0.03f, 1.5f, 0.14f);
  S.pocketVar  = okf(prefs.getFloat("pkv", S.pocketVar), 0.0005f, 0.5f, 0.01f);
  S.fastRpm    = okf(prefs.getFloat("frpm", FAST_RPM), 10.0f, 120.0f, FAST_RPM);
  S.calRef     = okf(prefs.getFloat("calref", S.calRef), 20.0f, 500.0f, CAL_REF_DEFAULT);
  S.calRep     = prefs.getFloat("calrep", 0.0f);
  S.calTemp    = prefs.getFloat("calT", NAN);
  S.doses      = prefs.getLong("doses", 0);
  S.calDoses   = prefs.getLong("cald", 0);
  S.chkDoses   = prefs.getLong("chkd", 0);
  S.chkPct     = prefs.getFloat("chkpct", 0.0f);
  S.chkFail    = prefs.getBool("chkfail", false);
  S.errMean    = okf(prefs.getFloat("errm", 0.0f), -5.0f, 5.0f, 0.0f);
  S.errSq      = okf(prefs.getFloat("errs", 0.0f), 0.0f, 25.0f, 0.0f);
  S.fbBias     = okf(prefs.getFloat("fbb", 0.0f), -FB_MAX_G, FB_MAX_G, 0.0f);
  S.fbN        = prefs.getInt("fbn", 0); if (S.fbN < 0) S.fbN = 0;
  S.autoMode   = SCALE_UNDER_CUP && prefs.getBool("auto", false);
  S.cup[0] = okf(prefs.getFloat("c0", 0), 1.0f, 500.0f, 0.0f); S.cup[1] = okf(prefs.getFloat("c1", 0), 1.0f, 500.0f, 0.0f);
  S.cup[2] = okf(prefs.getFloat("c2", 0), 1.0f, 500.0f, 0.0f); S.cup[3] = okf(prefs.getFloat("c3", 0), 1.0f, 500.0f, 0.0f);
  S.cupNext = prefs.getInt("cn", 0); if (S.cupNext < 0 || S.cupNext > 3) S.cupNext = 0;
  S.target = S.preset[S.active];
  prefs.end();
}
void storeSave() {
  prefs.begin("doser", false);
  prefs.putFloat("target", S.target); prefs.putFloat("cal", S.cal);
  prefs.putLong("empty", S.empty);    prefs.putBool("calok", S.calibrated);
  prefs.putFloat("p0", S.preset[0]); prefs.putFloat("p1", S.preset[1]); prefs.putFloat("p2", S.preset[2]); prefs.putInt("act", S.active);
  prefs.putFloat("bean", S.beanG); prefs.putInt("lrn", S.learned);
  prefs.putFloat("pkg", S.pocketG); prefs.putFloat("pkv", S.pocketVar);
  prefs.putFloat("calref", S.calRef); prefs.putFloat("calrep", S.calRep); prefs.putFloat("calT", S.calTemp);
  prefs.putLong("doses", S.doses); prefs.putLong("cald", S.calDoses); prefs.putLong("chkd", S.chkDoses);
  prefs.putFloat("chkpct", S.chkPct); prefs.putBool("chkfail", S.chkFail);
  prefs.putFloat("errm", S.errMean); prefs.putFloat("errs", S.errSq);
  prefs.putFloat("fbb", S.fbBias); prefs.putInt("fbn", S.fbN);
  prefs.putFloat("frpm", S.fastRpm); prefs.putBool("auto", S.autoMode);
  prefs.putFloat("c0", S.cup[0]); prefs.putFloat("c1", S.cup[1]); prefs.putFloat("c2", S.cup[2]); prefs.putFloat("c3", S.cup[3]); prefs.putInt("cn", S.cupNext);
  prefs.end();
}
// Chip temperature, read only while idle. It runs a few degrees above the room, but it follows the room, which is all
// that is needed to notice that the doser now sits somewhere warmer or colder than where it was calibrated.
float chipTempC() { return temperatureRead(); }

// ---- display
// coffee bean outline, 20 x 26 pixels. It stays in one place; the weight is right-aligned so nothing shifts
// between one and two digits.
static const unsigned char BEAN_XBM[] PROGMEM = {
  0x00, 0x00, 0x00, 0x00, 0x38, 0x00, 0x00, 0xFF, 0x00, 0x80, 0xB9, 0x01,
  0xC0, 0x0C, 0x03, 0x60, 0x06, 0x02, 0x30, 0x06, 0x06, 0x18, 0x02, 0x04,
  0x08, 0x02, 0x04, 0x0C, 0x02, 0x04, 0x04, 0x02, 0x04, 0x04, 0x02, 0x04,
  0x06, 0x06, 0x04, 0x06, 0x06, 0x06, 0x02, 0x04, 0x06, 0x02, 0x04, 0x02,
  0x02, 0x0C, 0x03, 0x02, 0x0C, 0x01, 0x02, 0x84, 0x01, 0x06, 0xC4, 0x00,
  0x04, 0x66, 0x00, 0x0C, 0x33, 0x00, 0xD8, 0x19, 0x00, 0xF0, 0x0F, 0x00,
  0xE0, 0x03, 0x00, 0x00, 0x00, 0x00 };
const int BEAN_X = 8, NUM_RIGHT = 112;
static void bigNumber(float g, int y) {
  char b[12]; snprintf(b, sizeof b, "%.1f", g);
  oled.drawXBMP(BEAN_X, y - 27, 20, 26, BEAN_XBM);
  oled.setFont(u8g2_font_logisoso28_tn);
  oled.drawStr(NUM_RIGHT - oled.getStrWidth(b), y, b);
  oled.setFont(u8g2_font_6x12_tf); oled.drawStr(NUM_RIGHT + 3, y, "g");
}
static void line(int y, const char *s) { oled.setFont(u8g2_font_6x12_tf); oled.drawStr(0, y, s); }
// ---- battery: sampled only while idle (the motor pulls the voltage down), shown top right on every screen
static int battPct = -1;
static float battMv = 0;
#if DOSO_BOARD == 1
static bool usbPresent() { return digitalRead(PIN_USB_PGOOD) == LOW; }
static bool charging()   { return digitalRead(PIN_CHG_STAT) == LOW; }
#endif
static void battSample() {
#if BATTERY_SENSE
  static uint32_t last = 0; static float &mv = battMv;
  uint32_t now = millis();
  if (battPct >= 0 && now - last < 2000) return;
  last = now;
  float v = analogReadMilliVolts(PIN_VBAT) * VBAT_DIVIDER;
  mv = (mv == 0) ? v : mv + 0.2f * (v - mv);
  int p = (int)(100.0f * (mv - VBAT_EMPTY_MV) / (VBAT_FULL_MV - VBAT_EMPTY_MV) + 0.5f);
  battPct = p < 0 ? 0 : (p > 100 ? 100 : p);
#endif
}
static void drawBattery() {
  if (battPct < 0) return;
  oled.drawFrame(107, 1, 18, 9); oled.drawBox(125, 3, 2, 5);
  int w = (14 * battPct + 50) / 100;
  if (w > 0) oled.drawBox(109, 3, w, 5);
#if DOSO_BOARD == 1
  if (charging()) { oled.drawLine(103, 1, 100, 5); oled.drawLine(100, 5, 103, 5); oled.drawLine(103, 5, 100, 9); return; }   // a small flash left of the battery
  if (usbPresent()) { oled.drawBox(100, 3, 4, 5); oled.drawLine(98, 4, 99, 4); oled.drawLine(98, 6, 99, 6); return; }         // a small plug: on USB, charged
#endif
  if (battPct <= 10) { oled.setFont(u8g2_font_6x12_tf); oled.drawStr(82, 10, "LOW"); }
}
static void header(const char *s) { line(10, s); drawBattery(); }
static void bar(float f) {
  if (f < 0) f = 0; if (f > 1) f = 1;
  oled.drawFrame(4, 55, 120, 7); oled.drawBox(6, 57, (int)(116 * f + 0.5f), 3);
}
const char *calDue();
bool scaleSilent();
bool autoReady();
bool cupKnown(float g);
void uiIdle(float target, float hopper, bool calibrated) {
  char b[28];
  battSample();
  oled.clearBuffer();
#if SCALE_UNDER_CUP
  snprintf(b, sizeof b, "DOSE %d  %s", S.active + 1, S.autoMode ? "AUTO" : "MANUAL"); header(b);
  if (S.autoMode) { oled.drawFrame(84, 2, 8, 8); oled.drawLine(92, 4, 94, 4); oled.drawLine(94, 4, 94, 7); oled.drawLine(92, 7, 94, 7); }   // a small cup
#else
  snprintf(b, sizeof b, "DOSE %d", S.active + 1); header(b);
#endif
  bigNumber(target, 45);
  if (hopper < 0) hopper = 0;
  int left = (int)(hopper / target);
  const char *due = calibrated ? calDue() : nullptr;
  if (scaleSilent())          snprintf(b, sizeof b, "SCALE NOT ANSWERING");   // no reading for a second: chip, cable or power
  else if (!calibrated)       snprintf(b, sizeof b, "hold knob: calibrate");
  else if (due && (millis() / 3000) % 2) snprintf(b, sizeof b, "%s", due);     // a reminder takes turns with the hopper line
#if SCALE_UNDER_CUP
  else if (hopper < AUTO_EMPTY_G) snprintf(b, sizeof b, S.autoMode ? "cup on = start" : "pad empty: cup on");   // here "hopper" is what stands on the pad
  else if (S.autoMode && !autoReady()) snprintf(b, sizeof b, "%.1f g: lift cup off", hopper);
  else if (S.autoMode && !cupKnown(hopper)) snprintf(b, sizeof b, "new cup %.0f g: press", hopper);
  else                        snprintf(b, sizeof b, "on the pad: %.1f g", hopper);
  (void)left;
#else
  else if (left < 1)          snprintf(b, sizeof b, "%.1f g left  REFILL", hopper);
  else                        snprintf(b, sizeof b, "%.1f g left %d dose%s", hopper, left, left == 1 ? "" : "s");
#endif
  line(63, b);
  oled.sendBuffer();
}
void uiDosing(float target, float done) {
  char b[28];
  oled.clearBuffer();
  snprintf(b, sizeof b, "DOSING  of %.1f", target); header(b);
  bigNumber(done < 0 ? 0 : done, 45);
  bar(done / target);
  oled.sendBuffer();
}
void uiDone(float target, float done) {
  char b[28];
  oled.clearBuffer();
  if (jolts)     snprintf(b, sizeof b, "DONE? check weight");    // the scale was disturbed during the dose: the number may be off
  else if (jams) snprintf(b, sizeof b, "DONE  jams: %d", jams);
  else           snprintf(b, sizeof b, "DONE  of %.1f", target);
  header(b);
  bigNumber(done, 45);
  line(63, "turn: my scale says..");
  oled.sendBuffer();
}
void uiFeedback(float counted, float entry) {
  char b[28];
  oled.clearBuffer();
  header("MY SCALE SAYS");
  bigNumber(entry, 45);
  snprintf(b, sizeof b, "doser: %.1f press=ok", counted);
  line(63, b);
  oled.sendBuffer();
}
void uiMessage(const char *title, const char *l1, const char *l2) {
  oled.clearBuffer();
  header(title); line(32, l1); line(48, l2);
  oled.sendBuffer();
}
void uiLines(const char *title, const char *l1, const char *l2, const char *l3) {
  oled.clearBuffer();
  header(title); line(26, l1); line(40, l2); line(62, l3);
  oled.sendBuffer();
}
void uiMenu(int sel) {
  static const char *items[] = { "Calibrate", "Check scale", SCALE_UNDER_CUP ? "Zero empty pad" : "Zero empty hopper", "Purge", "Scale test", "Speed test",
                                 "Contact check", "Clear feedback", "Forget cups", "Update (Wi-Fi)", "Power off", "Back" };   // in the order of MenuId
  int first = sel - 2; if (first < 0) first = 0; if (first > MENU_N - 5) first = MENU_N - 5;      // five lines fit: the list scrolls
  oled.clearBuffer();
  header("MENU");
  for (int r = 0; r < 5; r++) {
    int i = first + r;
    oled.setFont(u8g2_font_6x12_tf);
    oled.drawStr(10, 22 + r * 10, items[MENU_IDS[i]]);
    if (i == sel) oled.drawStr(0, 22 + r * 10, ">");
  }
  oled.sendBuffer();
}
// Scale test: weight since the last zero to 0.01 g (a one-second average), and how much the readings wander
void uiScale(float g, float noise) {
  char b[28];
  oled.clearBuffer();
  header("SCALE TEST");
  snprintf(b, sizeof b, "%.2f", g);
  oled.setFont(u8g2_font_logisoso24_tn);
  oled.drawStr(NUM_RIGHT - oled.getStrWidth(b), 39, b);
  oled.setFont(u8g2_font_6x12_tf); oled.drawStr(NUM_RIGHT + 3, 39, "g");
  if (noise < 0) line(51, "zeroing: hands off"); else { snprintf(b, sizeof b, "noise %.2f g", noise); line(51, b); }
  line(62, "press=zero  hold=exit");
  oled.sendBuffer();
}
// Contact check: progress while it runs, then the largest shift and a verdict
void uiContact(int cycle, int cycles, bool creep, bool finished, float worst, float creepG) {
  char b[28];
  oled.clearBuffer();
  header("CONTACT CHECK");
  if (!finished) {
    if (cycle < 0)  line(30, "empty hopper, hands off");
    else if (creep) line(30, "waiting 10 s ...");
    else { snprintf(b, sizeof b, "turn %d of %d", cycle + 1, cycles); line(30, b); }
    if (cycle >= 0) { snprintf(b, sizeof b, "largest shift %.2f g", worst); line(44, b); }
    line(62, "press = cancel");
  } else {
    snprintf(b, sizeof b, "largest shift %.2f g", worst); line(26, b);
    snprintf(b, sizeof b, "after 10 s    %+.2f g", creepG); line(38, b);
    float w = worst > fabsf(creepG) ? worst : fabsf(creepG);
    line(52, w <= CONTACT_OK_G ? "OK: nothing touching" : (w <= CONTACT_BAD_G ? "BORDERLINE: check" : "TOUCHING: cable/ring"));
    line(63, "press = done");
  }
  oled.sendBuffer();
}
void uiSleep(bool off) { oled.setPowerSave(off ? 1 : 0); }

// The serial log only runs over USB ("USB CDC On Boot: Enabled"). With that option off, Serial would use GPIO 20 and 21,
// which are the knob's pins, so it is left alone.
#if defined(ARDUINO_USB_CDC_ON_BOOT) && ARDUINO_USB_CDC_ON_BOOT
#define SERIAL_LOG 1
#else
#define SERIAL_LOG 0
#endif
void halBegin() {
#if SERIAL_LOG
  Serial.begin(115200);
  Serial.setTxTimeoutMs(0);      // never wait for the computer: with no serial monitor open, waiting froze everything else
#endif
#if DOSO_BOARD == 1
  pinMode(PIN_BOOST_EN, OUTPUT); digitalWrite(PIN_BOOST_EN, LOW);          // 12 V off until the motor is wanted
  pinMode(PIN_EN, OUTPUT); digitalWrite(PIN_EN, LOW);                      // and no driver pin high while it is off
  pinMode(PIN_STEP, OUTPUT); digitalWrite(PIN_STEP, LOW);
  pinMode(PIN_DIR, OUTPUT); digitalWrite(PIN_DIR, LOW);
  pinMode(PIN_DRV_TX, OUTPUT); digitalWrite(PIN_DRV_TX, LOW);
  pinMode(PIN_DRV_RX, INPUT); pinMode(PIN_DRV_DIAG, INPUT);
  pinMode(PIN_CHG_STAT, INPUT); pinMode(PIN_USB_PGOOD, INPUT);             // pulled up on the board
  pinMode(PIN_CHG_EN1, INPUT); pinMode(PIN_CHG_EN2, INPUT);                // left to the board's resistors: 500 mA from USB
  rtc_gpio_deinit((gpio_num_t)PIN_ENC_SW);                                 // after a wake from power-off the knob's pin is ours again
  scaleBegin();
#else
  pinMode(PIN_EN, OUTPUT); digitalWrite(PIN_EN, HIGH);
  pinMode(PIN_STEP, OUTPUT); digitalWrite(PIN_STEP, LOW);
  pinMode(PIN_DIR, OUTPUT);
#endif
  pinMode(PIN_HX_SCK, OUTPUT); digitalWrite(PIN_HX_SCK, LOW);
  pinMode(PIN_HX_DT, INPUT);
#if BATTERY_SENSE
  pinMode(PIN_VBAT, INPUT);
#endif
  pinMode(PIN_ENC_A, INPUT_PULLUP); pinMode(PIN_ENC_B, INPUT_PULLUP); pinMode(PIN_ENC_SW, INPUT_PULLUP);
  encState = (uint8_t)((digitalRead(PIN_ENC_A) << 1) | digitalRead(PIN_ENC_B));
  attachInterrupt(digitalPinToInterrupt(PIN_ENC_A), encIsr, CHANGE);
  attachInterrupt(digitalPinToInterrupt(PIN_ENC_B), encIsr, CHANGE);
  esp_timer_create_args_t a = {};
  a.callback = &stepCallback; a.name = "step";
  esp_timer_create(&a, &stepTimer);
#if DOSO_BOARD == 1
  SPI.begin(PIN_OLED_SCK, -1, PIN_OLED_MOSI, -1);                          // the screen's own pins; nothing is read back
#else
  Wire.begin(PIN_SDA, PIN_SCL);
  oled.setBusClock(400000);
#endif
  oled.begin();
}
#if DOSO_BOARD == 1
// Called on every pass of loop(): the 12 V supply goes off again once the motor has been idle for a while.
void halTick(uint32_t now) { if (boostOn && !motorOn && now - tMotorOff > BOOST_HOLD_MS) drvPowerOff(); }
// A reason not to run the motor now, or nullptr
const char *powerBlock() {
  if (BATTERY_SENSE && battMv > 0 && battMv < VBAT_MIN_DOSE_MV && !usbPresent()) return "Battery low: charge";
  return nullptr;
}
// Power off: everything down, the chip into deep sleep. A press of the knob starts it again (as after a reset).
void powerOff() {
  stepsLeft = 0; esp_timer_stop(stepTimer); motorOn = false;
  if (boostOn) drvPowerOff();
  oled.clearBuffer(); oled.setFont(u8g2_font_6x12_tf); oled.drawStr(0, 36, "off: press knob = on"); oled.sendBuffer();
  uint32_t t0 = millis();
  while (digitalRead(PIN_ENC_SW) == LOW || millis() - t0 < 800) delay(10);   // let go first, or it would wake at once
  oled.setPowerSave(1);
  digitalWrite(PIN_SCALE_PDWN, LOW);                                       // ADS1232 off (the pin is also pulled low on the board)
  if (PIN_SCALE_PWR >= 0) digitalWrite(PIN_SCALE_PWR, LOW);                // then the cell's supply
  rtc_gpio_pullup_en((gpio_num_t)PIN_ENC_SW); rtc_gpio_pulldown_dis((gpio_num_t)PIN_ENC_SW);
  esp_sleep_enable_ext0_wakeup((gpio_num_t)PIN_ENC_SW, 0);
  esp_deep_sleep_start();
}
// For the "?" report
bool drvAnswered() { return drvOk; }
#endif

#if OTA_UPDATE
static WebServer otaWeb(80);
static int  otaPct = -1;                   // -1 waiting, 0..100 receiving
static bool otaFail = false, otaDone = false;
static void otaScreen(const char *l1, const char *l2, const char *l3) {
  oled.clearBuffer();
  oled.setFont(u8g2_font_6x12_tf);
  oled.drawStr(0, 10, "UPDATE  fw " FW_VERSION);
  oled.drawStr(0, 26, l1); oled.drawStr(0, 38, l2); oled.drawStr(0, 50, l3);
  oled.drawStr(0, 63, "press: cancel");
  oled.sendBuffer();
}
static void otaShow() {
  char b[24];
  if (otaFail)          otaScreen("Upload FAILED", "old firmware kept", "try again");
  else if (otaPct >= 0) { snprintf(b, sizeof b, "receiving %d%%", otaPct); otaScreen(b, "do not switch off", ""); }
  else                  otaScreen("Wi-Fi: " OTA_SSID, "pass:  " OTA_PASS, "http://192.168.4.1");
}
static const char OTA_PAGE[] PROGMEM =
  "<!doctype html><meta name=viewport content='width=device-width,initial-scale=1'><title>Doso update</title>"
  "<body style='font-family:sans-serif;max-width:28em;margin:2em auto;padding:0 1em'><h2>Doso firmware " FW_VERSION "</h2>"
  "<p>Choose the .bin file made by Arduino IDE (Sketch &gt; Export Compiled Binary), not the bootloader or partitions file.</p>"
  "<form method=POST action=/update enctype=multipart/form-data><input type=file name=f accept=.bin required> "
  "<p><button>Upload</button></form><p>The doser restarts by itself when the upload has finished.</body>";
void otaRun() {
#if DOSO_BOARD == 1
  if (boostOn) drvPowerOff();                            // no 12 V while the radio is on
#endif
  WiFi.mode(WIFI_AP);
  if (!WiFi.softAP(OTA_SSID, OTA_PASS)) { WiFi.mode(WIFI_OFF); return; }
  otaPct = -1; otaFail = otaDone = false;
  otaWeb.on("/", HTTP_GET, []() { otaWeb.send_P(200, "text/html", OTA_PAGE); });
  otaWeb.on("/update", HTTP_POST,
    []() {                                               // the whole file has arrived
      otaDone = !Update.hasError();
      otaWeb.send(200, "text/plain", otaDone ? "Done. The doser is restarting." : "FAILED. The old firmware is still in place: try again.");
    },
    []() {                                               // called for every piece of the file
      HTTPUpload &u = otaWeb.upload();
      if (u.status == UPLOAD_FILE_START)      { otaFail = false; otaPct = 0; if (!Update.begin(UPDATE_SIZE_UNKNOWN)) otaFail = true; }
      else if (u.status == UPLOAD_FILE_WRITE) { if (Update.write(u.buf, u.currentSize) != u.currentSize) otaFail = true;
                                                int pc = (int)(u.totalSize / 12000); otaPct = pc > 99 ? 99 : pc; }   // rough: the size is not known in advance
      else if (u.status == UPLOAD_FILE_END)   { if (Update.end(true)) otaPct = 100; else otaFail = true; }
      else if (u.status == UPLOAD_FILE_ABORTED) { Update.abort(); otaFail = true; }
    });
  otaWeb.begin();
  ArduinoOTA.setHostname("doso");
  ArduinoOTA.setPassword(OTA_PASS);
  ArduinoOTA.onStart([]() { otaPct = 0; otaFail = false; });
  ArduinoOTA.onProgress([](unsigned int done, unsigned int total) { otaPct = total ? (int)(100UL * done / total) : 0; otaShow(); });
  ArduinoOTA.onError([](ota_error_t) { otaFail = true; });
  ArduinoOTA.begin();
  uint32_t t0 = millis(), tDraw = 0, tDown = 0;
  bool wasUp = false;                                    // the press that chose the menu item must be released first
  for (;;) {
    otaWeb.handleClient();
    ArduinoOTA.handle();
    uint32_t now = millis();
    if (now - tDraw > 250) { tDraw = now; otaShow(); }
    if (otaDone) { otaShow(); delay(800); ESP.restart(); }
    if (otaPct >= 0 && !otaFail) t0 = now;               // never time out in the middle of an upload
    bool down = digitalRead(PIN_ENC_SW) == LOW;
    if (!down) { wasUp = true; tDown = 0; }
    else if (wasUp) { if (!tDown) tDown = now; else if (now - tDown > 60 && (otaPct < 0 || otaFail)) break; }   // a press cancels, but not during an upload
    if (now - t0 > OTA_TIMEOUT_MS) break;
    delay(2);
  }
  ESP.restart();                                         // the cleanest way to switch the radio off and get everything back as it was
}
#else
void otaRun() {}
#endif
#endif  // HOST_SIM

// ================================================================== logic (hardware independent)
#if DOSO_BOARD == 1 && !defined(HOST_SIM)
#define HAS_POWER 1                               // the board can switch itself off, and knows when the motor must not run
#else
#define HAS_POWER 0
#endif
static State state = IDLE;

// ---- scale bookkeeping
static long   lastRaw = 0;
static float  emaRaw = 0;  static bool emaInit = false;
static double avgSum = 0;  static int avgCount = 0, avgWant = 0;
static float  gramsOf(double raw) { return (float)((raw - S.empty) / S.cal); }
static void   avgStart(int n) { avgSum = 0; avgCount = 0; avgWant = n; }
static bool   avgDone() { return avgWant > 0 && avgCount >= avgWant; }
static double avgValue() { return avgSum / (avgCount ? avgCount : 1); }
static bool   newSample = false;                 // true for the one pass of loop() in which a reading arrived
static uint32_t tSample = 0;                     // when the last reading arrived
bool scaleSilent() { return (uint32_t)(millis() - tSample) > 1000; }
static void pollScale() {
  newSample = false;
  if (!scaleReady()) return;
  lastRaw = scaleRead(); newSample = true; tSample = millis();
  if (!emaInit) { emaRaw = (float)lastRaw; emaInit = true; }
  emaRaw += 0.3f * ((float)lastRaw - emaRaw);
  if (avgCount < avgWant) { avgSum += lastRaw; avgCount++; }
}

// ---- knob bookkeeping
static bool btnPrev = false, btnLongSent = false, btnOffSent = false, evClick = false, evLong = false, evOff = false;
static uint32_t btnT = 0, lastInput = 0, lastTurn = 0;
static int evTurn = 0;
static bool asleep = false;
static void pollInput(uint32_t now) {
  evClick = evLong = evOff = false;
  evTurn = encoderTake();
  bool b = buttonDown();
  if (b != btnPrev && now - btnT > 30) {
    if (!b && !btnLongSent) evClick = true;
    btnPrev = b; btnT = now; btnLongSent = btnOffSent = false;
  }
  if (b && btnPrev && !btnLongSent && now - btnT > 800) { evLong = true; btnLongSent = true; }
  if (b && btnPrev && btnLongSent && !btnOffSent && now - btnT > 3000) { evOff = true; btnOffSent = true; }   // still held: power off (main board)
  if (evTurn || evClick || evLong) {
    lastInput = now;
    if (asleep) { asleep = false; uiSleep(false); evTurn = 0; evClick = evLong = false; }   // first touch only wakes
  }
}

// ---- dosing bookkeeping
static double w0 = 0;                 // scale reading before the dose (raw counts). Moved only when the scale was knocked.
static float  dosedOf(double raw) { return FLOW * (float)((w0 - raw) / S.cal); }   // grams dosed at this reading
static float  dispensed = 0;          // grams out so far, from the last weight taken at rest
static float  liveDisp = 0;           // what the screen shows during a burst: a smoothed estimate that never runs backwards
static float  before = 0;             // "dispensed" when the current burst started
static uint32_t tState = 0, tDraw = 0, tDose = 0;
static int    recLevel = 0, menuSel = 0;
static uint32_t tRest = 0;
static float  stepErr = 0;
static float  aim = 0;                // what this dose counts up to: the target less the learned correction
static float  fbEntry = 0, fbShown = 0;   // feedback: the weight being dialled in, and what the doser showed for that dose
// What to show for "d" grams counted: the correction is blended in as the dose fills, so the number ends on what should be in the cup
static float  shownG(float d) { float f = aim > 0.0f ? d / aim : 1.0f; return d + S.fbBias * (f < 0.0f ? 0.0f : (f > 1.0f ? 1.0f : f)); }
static bool   aborted = false, clickPending = false;
static uint32_t tClick = 0;
static int    clickN = 0;                         // presses in a row so far: 1 start, 2 next preset, 3 MANUAL / AUTO
// AUTO mode and pausing (main board)
static bool   autoArmed = false;                  // the pad has been seen empty since the last dose: the next cup starts one
bool autoReady() { return autoArmed; }
// The cups it knows, by their empty weight
bool cupKnown(float g) {
  for (int i = 0; i < CUPS_MAX; i++) if (S.cup[i] > 0.0f && fabsf(g - S.cup[i]) <= CUP_MATCH_G) return true;
  return false;
}
static void cupLearn(float g) {                   // a dose was started with a press: remember what stood on the pad
#if SCALE_UNDER_CUP
  if (!S.calibrated || g < AUTO_MIN_G || g > AUTO_MAX_G) return;
  for (int i = 0; i < CUPS_MAX; i++) if (S.cup[i] > 0.0f && fabsf(g - S.cup[i]) <= CUP_MATCH_G) { S.cup[i] += 0.3f * (g - S.cup[i]); return; }   // known: follow it a little
  S.cup[S.cupNext] = g; S.cupNext = (S.cupNext + 1) % CUPS_MAX;
#else
  (void)g;
#endif
}
static bool   pauseAsk = false;                   // pressed during a dose: pause after the weighing that follows
static double purgeRef = 0; static uint32_t tPurgeGain = 0;   // Purge: the pad's reading when something last landed, and when
static double candW = 0; static uint32_t tCand = 0;
static bool   settledAt(double m, uint32_t now) { // has the pad shown this same steady weight for AUTO_SETTLE_MS?
#if SCALE_UNDER_CUP
  if (tCand == 0 || fabs(m - candW) > AUTO_SETTLE_G * fabs(S.cal)) { candW = m; tCand = now | 1; return false; }
  return now - tCand >= AUTO_SETTLE_MS;
#else
  (void)m; (void)now; return true;
#endif
}
static int    pauseWhy = 0;                       // 0 = the cup was lifted, 1 = no beans are coming
static double pauseRaw = 0;                       // the scale's reading when the dose was paused
static bool   pauseGo = false;                    // pressed while paused: carry on as soon as the scale is steady
// the burst under way
static long   burstTotal = 0;
static float  burstRpm = 0, pocketsDone = 0;
static int    burstReason = 0;                    // why it ended: 0 complete, 1 shaking, 2 weight was not leaving, 3 nearly there already, 4 stop pressed
static int    probeNext = 0;                      // > 0: the next burst is at most this many pockets
static bool   checking = false;                   // the burst under way is the short one that follows an early stop
static int    minNext = 0;                        // > 0: the next burst is at least this many pockets (after a rescue: far enough for beans to reach the hole)
static float  deadLeft = 0;                       // pockets still to pass that are known to be empty (after backing up or turning round)
static float  dryPockets = 0, dryBase = 0;        // the stretch being judged for a stall: pockets turned, and "dispensed" at its start
static float  rawG[5]; static int rawN = 0;       // last readings of the burst, as grams dispensed
static const int RING_N = 32;
static float  doseRef = 0;                        // usual roughness of the first second of a burst in this dose
static float  roughE = 0, refSum = 0; static int refN = 0, shakeHits = 0, burstSamples = 0, falseStops = 0;   // how rough the readings are, now and at the start of the burst
static float  medG[RING_N]; static int medN = 0, liveHits = 0;   // the middle of each five in a row: the trend, without the jitter
static int    unjamQ[8], unjamN = 0, unjamI = 0;  // the moves of a rescue, in tenths of a pocket: + the dosing direction, - against it
static bool   unjamRest = false;
static const int REST_BUF = 8 * BLOCK_N;          // room for eight blocks (32 readings at 80 SPS)
static double restV[64]; static int restN = 0;    // readings while resting, newest last
static double idleV[64]; static int idleN = 0;    // readings while idle and untouched, newest last: the weight before a press
static bool   idleHeld = false, preOk = false; static double preW0 = 0;
static bool   firstBurst = false;                 // the burst about to start is the first of the dose
static float  doseP = 0, doseGot = 0;             // pockets and grams of this dose's clean bursts: what a pocket gives today
static float  liveEst = 0;                        // trend of the scale during a burst (motor running: rough), grams dispensed
static double liveAcc = 0; static int liveAccN = 0;   // readings gathered into 100 ms blocks during a burst
static const int LIVE_HZ = 10;                    // the live checks work on 100 ms averages whatever the HX711 rate
static const int LIVE_N = HX_SPS >= 20 ? HX_SPS / 10 : 1;
// speed test
static const float SPEED_TEST_RPM[] = { 20, 30, 40, 50, 60 };
static const int   SPEED_TEST_N = 5, SPEED_TEST_POCKETS = 24;
static int    spI = 0, spPhase = 0, spBest = -1; static double spA = 0;
static float  spYield[SPEED_TEST_N], spRate[SPEED_TEST_N];
static int    unsteady = 0;
static int    rises = 0;                         // weighings at rest that came out heavier than the last one by more than RISE_G
static const char *faultText = "";
// contact check: -1 = taking the first weight, 0..CONTACT_CYCLES-1 = turn under way, CONTACT_CYCLES = the 10 s wait for creep
static int    ctCycle = -1, ctPhase = 0; static bool ctDone = false; static double ctRef = 0; static float ctWorst = 0, ctCreep = 0; static uint32_t ctT = 0;
static double stTare = 0, stVal = 0; static long stMin = 0, stMax = 0, stLo = 0, stHi = 0; static int stSeen = 0; static bool stPending = false; static uint32_t tPend = 0;   // scale test

static float  fmaxf2(float a, float b) { return a > b ? a : b; }
static float  fminf2(float a, float b) { return a < b ? a : b; }
static float  halfBean()   { float h = S.beanG * 0.5f; return h < 0.05f ? 0.05f : (h > 0.12f ? 0.12f : h); }
static float  stopWithin() { return fmaxf2(halfBean(), fminf2(0.45f * S.pocketG, 0.20f)); }   // closer than this: another pocket would more likely hurt than help
static float  aBean()      { return fmaxf2(0.08f, 0.5f * S.beanG); }                          // a burst that put out more than this delivered something
static long   pocketSteps(int pockets) {          // 133.33 steps per pocket: carry the fraction
  float want = pockets * STEPS_PER_REV / POCKETS + stepErr;
  long n = (long)(want + 0.5f);
  stepErr = want - n;
  return n;
}
static long   tenthSteps(int tenths) { return (long)((MICROSTEPS * 200L * tenths) / (10L * POCKETS)); }
// ---- the report printed over USB at the end of every dose (and whenever "?" is sent): what happened and what was learned
struct DoseRep {
  bool active, pre; int bursts, complete, stopShake, stopFlow, stopNear, turns, learnt; float pockets, counted, biggest, lastPockets, lastG, gFwd, gBack;
  uint32_t moveMs, restMs; float pg0, sd0; int mem0;
};
static DoseRep R;
static char repBuf[1100]; static int repLen = 0, repPos = 0;
static void repAdd(const char *fmt, ...) {
  va_list ap; va_start(ap, fmt);
  if (repLen < (int)sizeof repBuf - 1) { int n = vsnprintf(repBuf + repLen, sizeof repBuf - repLen, fmt, ap); if (n > 0) repLen += n; if (repLen > (int)sizeof repBuf - 1) repLen = sizeof repBuf - 1; }
  va_end(ap);
}
static void repLearned() {
  repAdd("settings: board %d (scale under the %s), tilted %d, baffle %d, forward %d, fast %.0f rpm, slow %.0f rpm, %d readings/s, scale %.1f counts/g%s\n",
         (int)DOSO_BOARD, SCALE_UNDER_CUP ? "cup" : "hopper", (int)TILTED_HOPPER, (int)BAFFLE, (int)DIR_FORWARD,
         S.fastRpm, (float)SLOW_RPM, (int)HX_SPS, S.cal, S.calibrated ? "" : " (NOT calibrated)");
}
static float chipT = NAN;                       // chip temperature, sampled while idle
static void repCal() {
  if (!S.calibrated) { repAdd("calibration: none yet\n"); return; }
  repAdd("calibration: with %.1f g, placements agreed to %.3f g, %ld doses ago, chip %.1f C then, %.1f C now\n",
         S.calRef, S.calRep, S.doses - S.calDoses, S.calTemp, chipT);
  repAdd("last check: %ld doses ago, %+.3f%% (%+.3f g at a %.1f g dose)%s\n", S.doses - S.chkDoses, S.chkPct,
         S.chkPct / 100.0f * S.target, S.target, S.chkFail ? "  OUTSIDE TOLERANCE" : "");
  repAdd("feedback: %d entries, correction %+.3f g (doses aim that much lower)\n", S.fbN, S.fbBias);
  repAdd("doses: %ld in all; recent counted minus target: mean %+.3f g, spread %.3f g\n", S.doses, S.errMean,
         sqrtf(fmaxf(0.0f, S.errSq - S.errMean * S.errMean)));
}
static void repStatus() {                       // answer to "?"
  repLen = repPos = 0;
  repAdd("=== DOSO STATUS  fw " FW_VERSION " ===\n");
  repAdd("learned: %.3f g per pocket, spread %.2f g, one bean %.2f g, from %d of %d pockets\n", S.pocketG, sqrtf(S.pocketVar), S.beanG, S.learned, (int)YIELD_MEMORY);
  repAdd("target %.1f g, %s now %.1f g%s\n", S.target, SCALE_UNDER_CUP ? "on the pad" : "hopper", gramsOf(lastRaw),
         scaleSilent() ? "  SCALE NOT ANSWERING" : "");
#if HAS_POWER
  repAdd("battery %.0f mV, USB %s, charging %s; motor driver %s\n", battMv, usbPresent() ? "yes" : "no", charging() ? "yes" : "no",
         drvAnswered() ? "answered when last switched on" : "has not answered (normal before the first move since power-on)");
#endif
  repLearned();
  repCal();
  repAdd("=== END ===\n");
}
static void repDose(const char *result, uint32_t now) {
  if (!R.active) return;
  R.active = false;
  float total = (now - tDose) / 1000.0f, mv = R.moveMs / 1000.0f, rs = R.restMs / 1000.0f;
  repLen = repPos = 0;
  repAdd("=== DOSE REPORT  fw " FW_VERSION " ===\n");
  repAdd("result: %s\n", result);
  repAdd("target %.1f g, feedback correction %+.2f g, aimed for %.2f g, counted %.2f g, difference %+.2f g\n", S.target, S.fbBias, aim, dispensed, dispensed - aim);
  repAdd("time %.1f s: turning %.1f s, weighing %.1f s\n", total, mv, rs);
  repAdd("start: %s\n", R.pre ? "weight from before the press (no wait)" : "weighed after the press (scale was not steady before it)");
  repAdd("bursts %d: %d ran to the end, %d cut short for shaking, %d cut short for no flow, %d of those were false alarms, %d stopped early as nearly there\n", R.bursts, R.complete, R.stopShake, R.stopFlow, falseStops, R.stopNear);
  repAdd("pockets turned %.1f, of which %.1f could carry beans: %.3f g per pocket in this dose\n", R.pockets, R.counted, R.counted > 0.5f ? dispensed / R.counted : 0.0f);
  repAdd("longest burst %.0f pockets; last burst %.1f pockets gave %.2f g\n", R.biggest, R.lastPockets, R.lastG);
  repAdd("rescues %d, changes of direction %d, scale knocked %d, weighings that would not settle %d, weighings that went up %d\n", jams, R.turns, jolts, unsteady, rises);
  repAdd("dropped while turning forward %.2f g, backward %.2f g\n", R.gFwd, R.gBack);
  repAdd("learned: %.3f -> %.3f g per pocket, spread %.2f -> %.2f g, one bean %.2f g, memory %d -> %d of %d pockets, %d bursts used for learning\n",
         R.pg0, S.pocketG, R.sd0, sqrtf(S.pocketVar), S.beanG, R.mem0, S.learned, (int)YIELD_MEMORY, R.learnt);
  repLearned();
  repAdd("=== END ===\n");
}
static void   go(State s, uint32_t now) {
  if (state == BURST || state == UNJAM) R.moveMs += now - tState; else if (state == REST) R.restMs += now - tState;
  state = s; tState = now;
  if (s == IDLE) { idleN = 0; idleHeld = false; tCand = 0; }
}
static void   fault(const char *msg, uint32_t now) {
  motorStop(); motorEnable(false); faultText = msg;
  go(FAULT, now);
  char b[48]; snprintf(b, sizeof b, "STOPPED: %s", msg); repDose(b, now);
}
static float  median5(const float *a, int n) {    // median of the last n (up to 5) values
  float t[5]; int m = n > 5 ? 5 : n;
  for (int i = 0; i < m; i++) t[i] = a[i];
  for (int i = 1; i < m; i++) { float v = t[i]; int j = i - 1; while (j >= 0 && t[j] > v) { t[j + 1] = t[j]; j--; } t[j + 1] = v; }
  return m ? t[m / 2] : 0.0f;
}

static void   pushV(double *v, int &n, long x) {    // keep the last REST_BUF readings, newest last
  for (int i = 0; i < REST_BUF - 1; i++) v[i] = v[i + 1];
  v[REST_BUF - 1] = (double)x; if (n < REST_BUF) n++;
}
// Steady over the last nb blocks in v (newest last)? Small spread between block averages and not still creeping
// one way. Gives the average over those blocks.
static bool   steadyBlocks(const double *v, int nb, double *mean) {
  double b[8], lo = 0, hi = 0, sum = 0;
  int first = REST_BUF - nb * BLOCK_N;
  for (int i = 0; i < nb; i++) {
    double t = 0;
    for (int j = 0; j < BLOCK_N; j++) t += v[first + i * BLOCK_N + j];
    sum += t; b[i] = t / BLOCK_N;
    if (i == 0 || b[i] < lo) lo = b[i];
    if (i == 0 || b[i] > hi) hi = b[i];
  }
  *mean = sum / (nb * BLOCK_N);
  int half = nb / 2; double early = 0, late = 0;
  for (int i = 0; i < half; i++) early += b[i];
  for (int i = nb - half; i < nb; i++) late += b[i];
  double creep = (late - early) / half; if (creep < 0) creep = -creep;
  double lim = STABLE_SPREAD_G * fabsf(S.cal);
  return (hi - lo) <= lim && creep <= 0.5 * lim;
}

// How many pockets to send: the most that still leaves the expected delivery, plus its uncertainty, short of the target.
// Once this dose has shown what a pocket gives today, that is used, with a smaller allowance for being off.
static int planPockets(float missing, int cap) {
  bool today = doseP >= DOSE_KNOWN_AFTER;
  float g = today ? doseGot / doseP : S.pocketG, sys = today ? PLAN_SYSTEMATIC_DOSE : PLAN_SYSTEMATIC;
  if (g < 0.03f) g = 0.03f;
  int n = 0;
  for (int k = 1; k <= cap; k++) {
    float worst = k * g * (1.0f + sys) + PLAN_SIGMAS * sqrtf(k * S.pocketVar) + 0.5f * S.beanG;
    if (worst <= missing) n = k; else break;
  }
  return n < 1 ? 1 : n;
}
static void startBurst(float missing, uint32_t now) {
  int cap = jams ? MAX_BURST_POCKETS / 2 : (firstBurst ? MAX_FIRST_BURST : MAX_BURST_POCKETS);   // once it has stalled in this dose: shorter bursts, so a stall is noticed sooner
  firstBurst = false;
  if (probeNext > 0 && probeNext < cap) cap = probeNext;
  int n = planPockets(missing, cap);
  if (minNext > n) n = minNext;                  // after a rescue: turn far enough for beans to reach the hole, whatever the plan says
  probeNext = 0; minNext = 0;
  burstTotal = pocketSteps(n);
  burstRpm = (n <= 2) ? SLOW_RPM : S.fastRpm;    // one or two pockets: gently
  liveAcc = 0; liveAccN = 0; liveEst = dispensed;
  before = liveDisp = dispensed; burstReason = 0; pocketsDone = 0; rawN = medN = liveHits = 0; roughE = refSum = 0; refN = shakeHits = burstSamples = 0;
  motorMove(burstTotal, burstRpm, dirNow);
  go(BURST, now);
}
static void endBurst(int reason, uint32_t now) {
  long rem = motorStepsLeft();
  motorStop(); motorEnable(false);                    // off while weighing: the drive current disturbs the load cell
  long done = burstTotal - rem;
  pocketsDone = done > 0 ? done * (float)POCKETS / STEPS_PER_REV : 0.0f;
  burstReason = reason; restN = 0;
  if (refN >= 6) {                                    // keep the yardstick: the usual roughness of a burst's first second
    float r = refSum / refN;
    if (doseRef <= 0.0f) doseRef = r;
    else if (r < doseRef) doseRef = 0.5f * (doseRef + r);          // calmer than thought: move halfway
    else if (r < 2.0f * doseRef) doseRef += 0.2f * (r - doseRef);  // a little rougher: drift up slowly; much rougher was a stall, ignore it
  }
  go(REST, now);
}
// One scale reading during a burst: keep the trend (the middle of the last five) for the screen and for the live check.
static void burstSample(double raw) {
  float g = dosedOf(raw);
  for (int i = 0; i < 4; i++) rawG[i] = rawG[i + 1];
  rawG[4] = g; if (rawN < 5) rawN++;
  burstSamples++;
  if (rawN >= 3 && burstSamples > 3) {            // roughness: how far a reading is off the line through its two neighbours
    float r = fabsf(rawG[4] - 2.0f * rawG[3] + rawG[2]);
    roughE = (burstSamples == 4) ? r : roughE + 0.4f * (r - roughE);
    if (burstSamples <= LIVE_HZ + 4) { refSum += r; refN++; }                     // the first second of each burst is measured ...
    float ref = doseRef > 0.0f ? doseRef : ((burstSamples > LIVE_HZ + 4 && refN >= 6) ? refSum / refN : 0.0f);   // ... and their usual level in this dose is the yardstick
    if (ref > 0.0f && roughE > fmaxf2(LIVE_SHAKE_X * ref, ref + 0.4f)) shakeHits++; else shakeHits = 0;
  }
  if (rawN >= 5) {
    float e = median5(rawG, 5);
    for (int i = 0; i < RING_N - 1; i++) medG[i] = medG[i + 1];
    medG[RING_N - 1] = e; if (medN < RING_N) medN++;
    liveEst = e;
    if (e > aim) e = aim;
    if (e > liveDisp) liveDisp = e;
  }
}
#if SCALE_UNDER_CUP
static void finish(uint32_t now);
static void startBurst(float missing, uint32_t now);
// Pause a dose: the count so far is kept. It carries on from resumeDose().
static void pauseDose(int why, double raw, uint32_t now) {
  motorStop(); motorEnable(false);
  pauseWhy = why; pauseRaw = raw; pauseGo = pauseAsk = false; restN = 0; tCand = 0;
  if (liveDisp > dispensed) dispensed = liveDisp;    // lifted in the middle of a burst: the running estimate is the best count there is
  go(PAUSED, now);
}
// Carry on with whatever stands on the pad now (steady reading m): it holds what has been counted so far.
static void resumeDose(double m, uint32_t now) {
  tDose += now - tState;                             // the pause does not count towards the dose's time limit
  float d = dosedOf(m);
  if (fabsf(d - dispensed) <= PAUSE_SAME_G) dispensed = d;   // the same cup with the same beans: the scale says exactly what is in it
  else w0 = m + (double)(FLOW * dispensed) * S.cal;          // another cup, or some taken out: carry on from the count
  before = liveDisp = dispensed; dryPockets = 0; dryBase = dispensed; recLevel = 0; checking = false; deadLeft = 0;
  float missing = aim - dispensed;
  if (missing <= stopWithin()) { finish(now); return; }
  startBurst(missing, now);
}
#endif
// Nothing has dropped for DRY_LIMIT pockets: a bean is wedged, or the hopper is empty.
// First answers: back up a little and carry on the same way. Then back up further with a few shakes. Only then turn round
// and dose the other way. A burst that delivers puts the ladder back to its first rung.
static bool rescue(uint32_t now) {
  bool low = !SCALE_UNDER_CUP && S.calibrated && gramsOf(lastRaw) < EMPTY_BELOW_G;   // only a scale under the hopper can tell empty from jammed
  if (recLevel >= (low ? 2 : RESCUE_STEPS) || jams >= MAX_JAMS_PER_DOSE) {
#if SCALE_UNDER_CUP
    if (jams < MAX_JAMS_PER_DOSE) { pauseDose(1, (double)lastRaw, now); return false; }   // most likely the hopper is empty: wait for a refill, keep the count
#endif
    fault((SCALE_UNDER_CUP || !S.calibrated) ? "No beans or jammed" : (low ? "Hopper empty" : "Jammed: clear the disc"), now); return false;
  }
  int back = RESCUE_BACK[recLevel], shakes = RESCUE_SHAKES[recLevel]; bool turn = RESCUE_TURN[recLevel];
  recLevel++; jams++; dryPockets = 0; dryBase = dispensed; unjamN = unjamI = 0;
  if (turn) {
    R.turns++;
    dirNow = dirNow ? 0 : 1;
    deadLeft = (dirNow == DIR_FORWARD ? FLIP_DEAD_FWD : FLIP_DEAD_BACK) / 10.0f;
  } else {
    unjamQ[unjamN++] = -back;
    for (int i = 0; i < shakes && unjamN < 7; i++) { unjamQ[unjamN++] = SHAKE_TENTHS; unjamQ[unjamN++] = -SHAKE_TENTHS; }
    deadLeft = back / 10.0f;                           // the pockets that went back have to come forward again before anything drops
  }
  minNext = (int)(deadLeft + 0.999f) + 2;
  unjamRest = false;
  go(UNJAM, now);
  return true;
}
static void finish(uint32_t now) {
  motorStop(); motorEnable(false);
  if (dispensed < 0) dispensed = 0;
  if (!aborted) {
    S.doses++;
    if (jolts == 0) {                              // how far the counted dose lands from the target, over recent doses
      float e = dispensed - aim;
      S.errMean += ERR_EMA * (e - S.errMean);
      S.errSq   += ERR_EMA * (e * e - S.errSq);
    }
  }
  storeSave(); go(DONE, now);
  repDose(aborted ? "stopped by a press" : "done", now);
}
static void logBurst(float expd, float delta, bool jolt);
// A weight taken at rest after a burst: count it, learn from it, and choose what to do next.
static void evaluate(double value, uint32_t now) {
  float d = dosedOf(value), delta = d - before;
#if DOSO_BOARD == 1
  if (delta < -CUP_GONE_G) {                    // the cup was lifted or shifted: beans would land on the bare pad
    if (aborted) finish(now); else pauseDose(0, value, now);
    return;
  }
#endif
  float deadUsed = deadLeft < pocketsDone ? deadLeft : pocketsDone;          // pockets of this burst that were known to be empty
  float eff = pocketsDone - deadUsed;
  deadLeft -= deadUsed;
  float expd = eff * S.pocketG;
  bool jolt = false, stalled = false;
  if (delta < -JOLT_NEG_G) {
    // The hopper got clearly heavier: the scale was knocked or something is touching it. That reading cannot be used.
    // Nothing is counted for this burst and weighing carries on from the new level.
    jolt = true; jolts++; delta = 0.0f;
    w0 = value + (double)(FLOW * before) * S.cal; d = before;
  } else if (delta < -RISE_G) rises++;          // heavier, but not by enough to call it a knock: counted, and used as it is
  bool delivered = delta > fmaxf2(aBean(), DRY_FRACTION * expd);
  if (delivered) deadLeft = 0;                           // beans are dropping: no more pockets are known to be empty
  if (jolt) { dryPockets = 0; dryBase = d; }
  else {
    dryPockets += eff;
    float got = d - dryBase, should = dryPockets * S.pocketG;
    stalled = dryPockets >= DRY_LIMIT && got < fmaxf2(aBean(), DRY_FRACTION * should);
    if (!stalled && dryPockets >= DRY_LIMIT && (got >= 0.6f * should || dryPockets > 16.0f)) { dryPockets = 0; dryBase = d; }   // flowing: judge afresh from here
    if (got > 2.5f * S.beanG && got >= 0.6f * should) recLevel = 0;                                                              // and the rescue ladder starts over
  }
  // learn what a pocket delivers, from bursts that ran as planned over pockets that could be full
  if (!jolt && (burstReason == 0 || burstReason == 3) && deadUsed <= 0.0f && pocketsDone >= 1.0f && !stalled && (pocketsDone < DRY_LIMIT || delta >= 0.5f * expd)) {   // not from a burst that came up far short: that one stalled part-way
    float n = pocketsDone, a = n / (S.learned + n), err = delta - n * S.pocketG;   // a running average: every pocket counts the same
    S.learned += (int)(n + 0.5f); if (S.learned > YIELD_MEMORY) S.learned = YIELD_MEMORY;
    S.pocketVar += (a < 0.2f ? a : 0.2f) * (err * err / n - S.pocketVar);
    if (S.pocketVar < 0.0005f) S.pocketVar = 0.0005f;
    if (S.pocketVar > 0.5f) S.pocketVar = 0.5f;
    S.pocketG += a * (delta / n - S.pocketG);
    if (S.pocketG < 0.03f) S.pocketG = 0.03f;
    if (S.pocketG > 1.5f) S.pocketG = 1.5f;
    if (n < 1.5f && delta > 0.05f && delta < 0.40f) S.beanG += 0.2f * (delta - S.beanG);
    doseP += n; doseGot += delta;                        // and what a pocket gives in this dose
    R.learnt++;
  }
  if (pocketsDone > 0.0f) {                              // for the report
    R.bursts++; R.pockets += pocketsDone; R.counted += eff;
    if (burstReason == 0) R.complete++; else if (burstReason == 1) R.stopShake++; else if (burstReason == 2) R.stopFlow++; else if (burstReason == 3) R.stopNear++;
    if (pocketsDone > R.biggest) R.biggest = pocketsDone;
    R.lastPockets = pocketsDone; R.lastG = delta;
    if (dirNow == DIR_FORWARD) R.gFwd += delta; else R.gBack += delta;
  }
  logBurst(expd, delta, jolt);
  dispensed = liveDisp = d;
  float missing = aim - dispensed;
  if (aborted || missing <= stopWithin()) { finish(now); return; }
#if SCALE_UNDER_CUP
  if (pauseAsk) { pauseDose(2, value, now); return; }
#endif
  if ((uint32_t)(now - tDose) > DOSE_TIMEOUT_MS) { fault("Too slow: check beans", now); return; }
  if (stalled) { rescue(now); return; }
  if (checking && delivered) falseStops++;               // the short burst after an early stop delivered: that stop was a false alarm
  checking = (burstReason == 1 || burstReason == 2);
  if (checking) probeNext = (int)DRY_LIMIT;              // stopped early on suspicion: a short burst next settles whether it is stuck
  startBurst(missing, now);
}

// The hopper's weight before the dose is known (w0): set everything up and send the first burst.
static void startDose(bool pre, uint32_t now) {
  dispensed = liveDisp = before = 0; recLevel = 0; jams = jolts = unsteady = rises = 0; dryPockets = 0; dryBase = 0; deadLeft = 0; minNext = 0; falseStops = 0; checking = false; doseRef = 0;
  doseP = doseGot = 0; firstBurst = true; pauseAsk = false;
  tDose = now;
  memset(&R, 0, sizeof R); R.active = true; R.pre = pre; R.pg0 = S.pocketG; R.sd0 = sqrtf(S.pocketVar); R.mem0 = S.learned;
#if TILTED_HOPPER
  dirNow = DIR_FORWARD;                    // every dose starts the short way to the drop hole
#endif
  probeNext = (S.learned >= KNOWN_AFTER) ? 0 : PROBE_POCKETS;
  aim = S.target - S.fbBias; if (aim < 0.5f) aim = 0.5f;
  startBurst(aim, now);
}
// Speed test: 24 pockets at each speed in SPEED_TEST_RPM, weighed at rest before and after, then offers the fastest.
static void speedTestFinish() {
  spBest = -1;
  for (int i = 0; i < spI; i++) if (spRate[i] > 0.0f && (spBest < 0 || spRate[i] > spRate[spBest])) spBest = i;
  repLen = repPos = 0;
  repAdd("=== SPEED TEST  fw " FW_VERSION " ===\nrpm, g per pocket, g per second while turning\n");
  for (int i = 0; i < spI; i++) repAdd("%.0f, %.3f, %.2f\n", SPEED_TEST_RPM[i], spYield[i], spRate[i]);
  if (spBest >= 0) repAdd("fastest: %.0f rpm (now using %.0f rpm)\n", SPEED_TEST_RPM[spBest], S.fastRpm);
  repAdd("=== END ===\n");
  spPhase = 9;
}

// ---- calibration and scale check
// The steps, in order: weight off, on, off, on, off (and on, off once more if the two placements disagree).
// The check stops after the first off, on, off. Each step waits for the weight to go on or come off (or a press), then for
// two steady one-second averages in a row.
static bool   calCheck = false;                 // true: Check scale, false: Calibrate
static int    calStep = 0;                      // even = weight off, odd = weight on
static double calV[8];                          // the steady reading of each step (raw counts)
static bool   calWaitChange = false, calManual = false, calHavePrev = false;
static double calPrevWin = 0;
static uint32_t tCalPress = 0, tCalStart = 0;
static const char *calMsg[3] = { "", "", "" };  // the result screen
static char   calTxt[3][24];
static bool   calOfferFix = false;              // result screen of a failed check: a press continues into a calibration
static const char *resTitle = "";               // the result screen is shared with feedback
static uint32_t resTimeout = 0;                 // > 0: the result screen leaves by itself after this long
static float  calSpan(int r) { return (float)((calV[2 * r + 1] - 0.5 * (calV[2 * r] + calV[2 * r + 2])) / S.calRef); }   // counts per gram from placement r
static void   calStepBegin(uint32_t now) {
  calWaitChange = calStep > 0; calManual = false; calHavePrev = false; avgWant = 0; tCalStart = now;
  tCalPress = (calStep == 0) ? now : 0;          // the first step follows a press: let it die away
}
static void   calStart(bool check, uint32_t now) {
  calCheck = check; calStep = 0; calOfferFix = false;
  calStepBegin(now); go(CAL_MEASURE, now);
}
static void   calResult(const char *a, const char *b, const char *c, uint32_t now) {
  calMsg[0] = a; calMsg[1] = b; calMsg[2] = c; avgWant = 0; resTimeout = 0; go(CAL_RESULT, now);
}
static void   calFail(const char *why, uint32_t now) {
  repLen = repPos = 0; repAdd("=== %s FAILED: %s ===\n", calCheck ? "CHECK" : "CALIBRATION", why);
  calOfferFix = false; resTitle = calCheck ? "SCALE CHECK" : "CALIBRATION"; calResult(why, "nothing was changed", "press to continue", now);
}
static void   calFinish(uint32_t now) {
  int rounds = (calStep - 1) / 2;                 // 2 or 3 placements
  float a = calSpan(0), b = calSpan(1), c;
  float diff = fabsf(a - b) / fmaxf(1.0f, fabsf(0.5f * (a + b))) * S.calRef;   // disagreement, in grams on the reference
  if (rounds == 2) {
    if (diff > CAL_AGREE_G) { calStepBegin(now); return; }                     // a third placement settles it
    c = 0.5f * (a + b);
  } else {
    float s3 = calSpan(2), m = fabsf(0.5f * (a + b));
    float dAC = fabsf(a - s3) / fmaxf(1.0f, m) * S.calRef, dBC = fabsf(b - s3) / fmaxf(1.0f, m) * S.calRef;
    if (diff <= dAC && diff <= dBC) c = 0.5f * (a + b);
    else if (dAC <= dBC) { c = 0.5f * (a + s3); diff = dAC; }
    else { c = 0.5f * (b + s3); diff = dBC; }
    if (diff > CAL_AGREE_G) { calFail("readings disagree", now); return; }
  }
  if (c > -50 && c < 50) { calFail("weight not seen", now); return; }
  float change = S.calibrated ? (c - S.cal) / S.cal * 100.0f : 0.0f;
  bool first = !S.calibrated;
  if (first) S.empty = (long)calV[0];            // the first calibration starts with the hopper (or pad) empty: that is zero too
  S.cal = c; S.calibrated = true; S.calRep = diff; S.calTemp = chipT;
  S.calDoses = S.chkDoses = S.doses; S.chkFail = false; S.chkPct = 0.0f;
  storeSave();
  repLen = repPos = 0;
  repAdd("=== CALIBRATION  fw " FW_VERSION " ===\n%.1f counts/g from %d placements of %.1f g, agreeing to %.3f g; %s%+.3f%%\n",
         c, rounds, S.calRef, diff, first ? "first calibration " : "change from before ", change);
  repAdd("=== END ===\n");
  snprintf(calTxt[0], sizeof calTxt[0], "agreed to %.2f g", diff);
  if (first) snprintf(calTxt[1], sizeof calTxt[1], "first calibration");
  else       snprintf(calTxt[1], sizeof calTxt[1], "%+.2f%% vs before", change);
  calOfferFix = false; resTitle = "CALIBRATED";
  calResult(calTxt[0], calTxt[1], "press to continue", now);
}
static void   checkFinish(uint32_t now) {
  float g = (float)((calV[1] - 0.5 * (calV[0] + calV[2])) / S.cal);
  float pct = (g - S.calRef) / S.calRef * 100.0f;
  float baseMove = fabsf((float)((calV[2] - calV[0]) / S.cal));
  bool ok = fabsf(pct) <= CHECK_TOL_PCT && baseMove <= CHECK_BASE_G;
  S.chkPct = pct; S.chkFail = !ok; S.chkDoses = S.doses; storeSave();
  repLen = repPos = 0;
  repAdd("=== SCALE CHECK  fw " FW_VERSION " ===\n%.1f g reads %.3f g: %+.3f%%, %+.3f g at a %.1f g dose; zero moved %.3f g; %s\n",
         S.calRef, g, pct, pct / 100.0f * S.target, S.target, baseMove, ok ? "OK" : "OUTSIDE TOLERANCE");
  repAdd("=== END ===\n");
  snprintf(calTxt[0], sizeof calTxt[0], "%.2f g (%+.2f%%)", g, pct);
  if (baseMove > CHECK_BASE_G) snprintf(calTxt[1], sizeof calTxt[1], "zero moved %.2f g", baseMove);
  else                         snprintf(calTxt[1], sizeof calTxt[1], "%+.3f g at %.0f g dose", pct / 100.0f * S.target, S.target);
  calOfferFix = !ok && baseMove <= CHECK_BASE_G;  // a moving zero is a mechanical problem: calibrating would only hide it
  resTitle = "SCALE CHECK";
  calResult(calTxt[0], calTxt[1], ok ? "OK  press to continue" : (calOfferFix ? "press=recalibrate" : "check nothing touches"), now);
}
static void   calStepDone(uint32_t now) {
  calStep++;
  if (calCheck && calStep == 3) { checkFinish(now); return; }
  if (!calCheck && (calStep == 5 || calStep == 7)) { calFinish(now); return; }
  calStepBegin(now);
}
static void   calTick(uint32_t now) {
  if (evClick) { calWaitChange = false; calManual = true; calHavePrev = false; avgWant = 0; tCalPress = now; tCalStart = now; }
  double thr = 0.5 * S.calRef * fabs(S.cal);     // "on" or "off" = moved by at least half the reference since the last step
  if (calWaitChange) {
    if (fabs((double)emaRaw - calV[calStep - 1]) < thr) { tCalStart = now; return; }   // waiting for the weight: no time limit
    calWaitChange = false; calHavePrev = false; avgWant = 0; tCalStart = now;
  }
  if (tCalPress && now - tCalPress < PRESS_SETTLE_MS) return;
  if (avgWant == 0) avgStart(HX_SPS);
  if (!avgDone()) return;
  double m = avgValue(); avgStart(HX_SPS);
  if (calHavePrev && fabs(m - calPrevWin) <= CAL_STEADY_G * fabs(S.cal)) {
    double v = 0.5 * (m + calPrevWin);
    if (calStep > 0 && !calManual && fabs(v - calV[calStep - 1]) < thr) { calWaitChange = true; calHavePrev = false; avgWant = 0; return; }   // settled back where it was: a knock, not the weight
    avgWant = 0; calV[calStep] = v; calStepDone(now); return;
  }
  calPrevWin = m; calHavePrev = true;
  if (now - tCalStart > CAL_STEADY_MAX_MS) calFail("scale not steady", now);
}
// Feedback: the user's own scale showed "actual" for the dose just finished.
static void   feedbackApply(float actual, uint32_t now) {
  float sample = actual - dispensed;             // what really came out beyond what was counted
  calOfferFix = false; resTitle = "FEEDBACK";
  repLen = repPos = 0;
  if (fabsf(actual - fbShown) > FB_MAX_ENTRY_G) {
    repAdd("=== FEEDBACK ignored: %.1f g entered, %.2f g counted ===\n", actual, dispensed);
    calResult("too far off: ignored", "nothing was changed", "", now); resTimeout = 4000; return;
  }
  float was = S.fbBias;
  S.fbBias += (S.fbN < 2 ? FB_GAIN_FIRST : FB_GAIN) * (sample - S.fbBias);
  if (S.fbBias > FB_MAX_G) S.fbBias = FB_MAX_G;
  if (S.fbBias < -FB_MAX_G) S.fbBias = -FB_MAX_G;
  S.fbN++; storeSave();
  repAdd("=== FEEDBACK  fw " FW_VERSION " ===\ntarget %.1f g, counted %.2f g, your scale %.1f g: %+.2f g beyond the count; correction %+.3f -> %+.3f g from %d entries\n=== END ===\n",
         S.target, dispensed, actual, sample, was, S.fbBias, S.fbN);
  snprintf(calTxt[0], sizeof calTxt[0], "you: %.1f  doser: %.1f", actual, fbShown);
  snprintf(calTxt[1], sizeof calTxt[1], "correction %+.2f g", -S.fbBias);
  snprintf(calTxt[2], sizeof calTxt[2], "from %d entr%s", S.fbN, S.fbN == 1 ? "y" : "ies");
  calResult(calTxt[0], calTxt[1], calTxt[2], now); resTimeout = 4000;
}
// What the idle screen reminds of, or nullptr
const char *calDue() {
  if (S.chkFail) return "scale off: calibrate";
  if (S.doses - S.chkDoses >= CHECK_EVERY_DOSES) return "time to check scale";
  if (!isnan(chipT) && !isnan(S.calTemp) && fabsf(chipT - S.calTemp) >= CHECK_TEMP_C) return "temp changed: check";
  return nullptr;
}

void setup() {
  halBegin();
  storeLoad();
  lastInput = millis();
  if (buttonDown()) { btnPrev = btnLongSent = btnOffSent = true; btnT = lastInput; }   // the press that switched it on is not a command
}

void loop() {
  uint32_t now = millis();
  pollScale();
  pollInput(now);
#if HAS_POWER
  halTick(now);
  if (evOff && (state == IDLE || state == MENU)) powerOff();                                   // knob held for 3 s
  if (state == IDLE && asleep && now - lastInput > POWER_OFF_MS) powerOff();                   // left alone
#endif

  switch (state) {
    case IDLE:
      if (newSample) {                            // remember the last steady stretch before a press: the dose can start from it
        if (buttonDown() || btnPrev || clickPending) idleHeld = true;
        else { if (idleHeld) { idleN = 0; idleHeld = false; } pushV(idleV, idleN, lastRaw); }
      }
      {                                                         // chip temperature, every 10 s while idle
        static uint32_t tTemp = 0;
        if (tTemp == 0 || now - tTemp >= 10000) {
          tTemp = now | 1;
          float t = chipTempC();
          if (!isnan(t)) chipT = isnan(chipT) ? t : chipT + 0.2f * (t - chipT);
        }
      }
      if (evTurn) {
        float stepG = (now - lastTurn < 40) ? 0.5f : 0.1f;      // spin fast for bigger steps
        lastTurn = now;
        S.target += evTurn * stepG;
        if (S.target < DOSE_MIN_G) S.target = DOSE_MIN_G;
        if (S.target > DOSE_MAX_G) S.target = DOSE_MAX_G;
        S.target = (float)((long)(S.target * 10 + 0.5f)) / 10.0f;
        S.preset[S.active] = S.target;
      }
#if SCALE_UNDER_CUP
      // The pad while idle: keep an empty pad at zero, and in AUTO mode start when a cup has been put on it.
      if (newSample && !idleHeld && S.calibrated && idleN >= PRE_BLOCKS * BLOCK_N) {
        double m;
        if (steadyBlocks(idleV, PRE_BLOCKS, &m)) {
          float g = gramsOf(m);
          if (fabsf(g) < AUTO_EMPTY_G) {
            autoArmed = true; tCand = 0;
            if (fabsf(g) < ZERO_TRACK_G) S.empty += (long)(0.01 * (m - (double)S.empty));     // in memory only; "Zero empty pad" stores it
          } else if (S.autoMode && autoArmed && !clickPending && g >= AUTO_MIN_G && g <= AUTO_MAX_G && cupKnown(g) && settledAt(m, now)) {
            autoArmed = false; lastInput = now;
            if (asleep) { asleep = false; uiSleep(false); }
#if HAS_POWER
            if (const char *why = powerBlock()) { fault(why, now); break; }
#endif
            w0 = m; aborted = false; motorEnable(false); avgWant = 0; startDose(true, now);
            break;
          }
        } else tCand = 0;
      }
#endif
      if (evLong) { clickPending = false; clickN = 0; menuSel = 0; go(MENU, now); }
      else if (evClick) { clickPending = true; clickN++; tClick = now; }
      else if (clickPending && clickN >= 2 && now - tClick >= DOUBLE_MS) {
        if (clickN == 2) {                                        // two presses: next preset
          S.active = (S.active + 1) % N_PRESETS; S.target = S.preset[S.active]; storeSave();
        }
#if SCALE_UNDER_CUP
        else { S.autoMode = !S.autoMode; autoArmed = false; storeSave(); }   // three: MANUAL / AUTO. A cup already on the pad does not start a dose
#endif
        clickPending = false; clickN = 0;
      }
      else if (clickPending && now - tClick >= DOUBLE_MS) {       // single press: start
        clickPending = false; clickN = 0; autoArmed = false;
#if HAS_POWER
        if (const char *why = powerBlock()) { fault(why, now); break; }
#endif
        preOk = idleN >= PRE_BLOCKS * BLOCK_N && steadyBlocks(idleV, PRE_BLOCKS, &preW0);
        aborted = false; motorEnable(false); avgWant = 0; go(PREP, now);
      }
      break;

    case PREP:                                   // let the press die away, then weigh the hopper with the motor off
#if DOSO_BOARD == 1
      if ((preOk || avgDone()) && S.calibrated && gramsOf(preOk ? preW0 : avgValue()) + S.target > PAD_MAX_G) { preOk = false; avgWant = 0; fault("Too heavy for the pad", now); break; }
#endif
      if (preOk) { w0 = preW0; preOk = false; cupLearn(gramsOf(w0)); startDose(true, now); break; }      // the scale was steady just before the press: no need to wait
      if (evClick && now - tState > 400) { avgWant = 0; go(IDLE, now); break; }   // pressed again: cancel
      if (avgWant == 0 && now - tState >= PRESS_SETTLE_MS) avgStart(HX_SPS < 4 ? 4 : HX_SPS);
      if (avgDone()) { w0 = avgValue(); avgWant = 0; cupLearn(gramsOf(w0)); startDose(false, now); }
      break;

    case BURST:                                  // turning. Nothing is decided here: the weight is taken at rest
#if SCALE_UNDER_CUP
      if (evLong) { aborted = true; endBurst(4, now); break; }                  // hold: stop
      if (evClick) { pauseAsk = true; endBurst(4, now); break; }                // press: pause after weighing what has landed
#else
      if (evClick) { aborted = true; endBurst(4, now); break; }
#endif
      if (!motorBusy()) { endBurst(0, now); break; }
      if (newSample) { liveAcc += lastRaw; liveAccN++; }
      if (liveAccN >= LIVE_N) {                    // 100 ms of readings are complete
        burstSample(liveAcc / liveAccN); liveAcc = 0; liveAccN = 0;
#if DOSO_BOARD == 1
        if (medN > 0 && liveEst < before - CUP_GONE_G) { endBurst(1, now); break; }   // the pad got much lighter: stop at once, the weighing at rest decides
#endif
        // already nearly there (more beans than planned): stop and weigh rather than overshoot. Only ever shortens a burst.
        if (medN > 0 && aim - before > 2.0f * LIVE_GUARD_G && liveEst > aim - LIVE_GUARD_G && motorStepsLeft() > (long)(STEPS_PER_REV / POCKETS)) { endBurst(3, now); break; }
        if (LIVE_CHECK && falseStops < LIVE_FALSE_MAX) {
          if (shakeHits >= 3) { endBurst(1, now); break; }                     // shaking much harder than at the start of this burst
          // over a stretch that should have delivered LIVE_MIN_G, did anything like that leave?
          float perS = burstRpm * POCKETS / 60.0f;                              // pockets per second
          int w = (int)(LIVE_MIN_G / (perS * S.pocketG) * LIVE_HZ + 0.999f);
          if (w < (LIVE_HZ * 4) / 5) w = (LIVE_HZ * 4) / 5;
          float past = (burstTotal - motorStepsLeft()) * (float)POCKETS / STEPS_PER_REV - deadLeft;   // pockets turned that could have been full
          if (w < RING_N && medN > w && past > perS * ((float)w / LIVE_HZ + 0.3f)) {
            float got = medG[RING_N - 1] - medG[RING_N - 1 - w];
            if (got < LIVE_FRACTION * perS * S.pocketG * w / LIVE_HZ) liveHits++; else liveHits = 0;
            if (liveHits >= 2) { endBurst(2, now); break; }
          }
        }
      }
      break;

    case UNJAM:                                  // the moves of a rescue, a short rest, then dose again
      if (evClick || (SCALE_UNDER_CUP && evLong)) {
        if (SCALE_UNDER_CUP && !evLong) pauseAsk = true; else aborted = true;
        pocketsDone = 0; burstReason = 4; restN = 0; motorStop(); motorEnable(false); go(REST, now); break;
      }
      if (motorBusy()) break;
      if (unjamI < unjamN) {
        int t = unjamQ[unjamI++];
        motorMove(tenthSteps(t < 0 ? -t : t), SLOW_RPM, t > 0 ? dirNow : !dirNow);
        break;
      }
      if (!unjamRest) { unjamRest = true; tRest = now; break; }
      if (now - tRest < RECOVERY_REST_MS) break;
      before = dispensed;
      startBurst(aim - dispensed, now);
      break;

    case REST:                                   // motor stopped: wait for a steady scale, then weigh
#if SCALE_UNDER_CUP
      if (evLong) aborted = true;                // hold between bursts: stop after this weighing
      if (evClick) pauseAsk = true;              // press: pause after it
#else
      if (evClick) aborted = true;               // stop pressed between bursts: finish after this weighing
#endif
      if (now - tState < REST_MIN_MS) { restN = 0; break; }
      if (newSample) {
        pushV(restV, restN, lastRaw);
        float left = aim - dosedOf(lastRaw);
        int nb = left < stopWithin() + FINE_MARGIN_G ? REST_BLOCKS_FINE : (left > COARSE_ABOVE_G ? REST_BLOCKS_COARSE : REST_BLOCKS);
        double m;
        if (restN >= nb * BLOCK_N && steadyBlocks(restV, nb, &m)) { evaluate(m, now); break; }
      }
      if (now - tState > REST_MAX_MS) {          // never steady: take the middle of the last few blocks
        float t[5]; int m = restN / BLOCK_N; if (m > 5) m = 5;
        for (int i = 0; i < m; i++) {
          double b = 0;
          for (int j = 0; j < BLOCK_N; j++) b += restV[REST_BUF - (m - i) * BLOCK_N + j];
          t[i] = (float)(b / BLOCK_N - w0);
        }
        unsteady++;
        evaluate(m ? w0 + (double)median5(t, m) : (double)lastRaw, now);
      }
      break;

#if SCALE_UNDER_CUP
    case PAUSED: {                               // cup lifted: carries on when it is back. No beans: carries on at a press. Hold = end the dose here
      lastInput = now;
      if (evClick) pauseGo = true;
      if (evLong || now - tState > (pauseWhy ? REFILL_WAIT_MS : CUP_WAIT_MS)) { aborted = true; finish(now); break; }
      if (!newSample) break;
      pushV(restV, restN, lastRaw);
      double m;
      if (restN < REST_BLOCKS * BLOCK_N || !steadyBlocks(restV, REST_BLOCKS, &m)) { tCand = 0; break; }
      bool back = pauseWhy == 0 && (m - pauseRaw) / S.cal > 0.5f * CUP_GONE_G;   // clearly heavier than when it was lifted
      if ((back || pauseGo) && settledAt(m, now)) resumeDose(m, now);
      break;
    }
#else
    case PAUSED: break;                          // main board only
#endif

    case DONE:
      if (evTurn && !aborted) {                  // turning the knob: "my own scale says ..."
        fbShown = (float)((long)(shownG(dispensed) * 10 + 0.5f)) / 10.0f;
        fbEntry = fbShown + evTurn * 0.1f; go(FEEDBACK, now);
      }
      else if (evClick || evTurn || now - tState > 8000) go(IDLE, now);
      break;

    case FEEDBACK:                               // turn = the weight on your scale, press = learn from it, hold = never mind
      if (evTurn) {
        fbEntry += evTurn * 0.1f; if (fbEntry < 0) fbEntry = 0;
        fbEntry = (float)((long)(fbEntry * 10 + 0.5f)) / 10.0f; tState = now;
      }
      if (evLong || now - tState > FB_TIMEOUT_MS) { go(IDLE, now); break; }
      if (evClick) feedbackApply(fbEntry, now);
      break;

    case FAULT:
      if (evClick) go(IDLE, now);
      break;

    case MENU:
      if (evTurn) menuSel = (menuSel + evTurn % MENU_N + MENU_N) % MENU_N;
      if (evLong) go(IDLE, now);
      if (evClick) {
        int id = MENU_IDS[menuSel];
        if (id == M_CAL || (id == M_CHECK && !S.calibrated)) { calCheck = false; go(CAL_SET, now); }   // nothing to check before a first calibration
        else if (id == M_CHECK) { calCheck = true; go(CAL_SET, now); }
        else if (id == M_ZERO) { avgWant = 0; go(ZERO_WAIT, now); }
#if HAS_POWER
        else if ((id == M_PURGE || id == M_SPEED) && powerBlock()) fault(powerBlock(), now);
#endif
        else if (id == M_PURGE) { motorRun(FAST_RPM, DIR_FORWARD); purgeRef = emaRaw; tPurgeGain = now; go(PURGE, now); }
        else if (id == M_CUPS) {                 // Forget cups: AUTO then waits for cups to be shown again with a press
          for (int i = 0; i < CUPS_MAX; i++) S.cup[i] = 0.0f;
          S.cupNext = 0; storeSave(); calOfferFix = false; resTitle = "CUPS";
          calResult("cups forgotten", "press once per cup", "to teach it again", now); resTimeout = 3000;
        }
        else if (id == M_SCALE) { stPending = true; tPend = now; stTare = stVal = emaRaw; stMin = stMax = stLo = stHi = lastRaw; stSeen = 0; avgStart(HX_SPS); go(SCALE_TEST, now); }
        else if (id == M_SPEED) { spI = 0; spPhase = 0; spBest = -1; avgWant = 0; motorEnable(false); go(SPEED_TEST, now); }
        else if (id == M_CONTACT) { ctCycle = -1; ctPhase = 0; ctDone = false; ctWorst = ctCreep = 0; ctT = now; avgWant = 0; go(CONTACT, now); }
        else if (id == M_CLEARFB) {              // Clear feedback: forget the learned correction (new chute, new cup position, ...)
          S.fbBias = 0.0f; S.fbN = 0; storeSave(); calOfferFix = false; resTitle = "FEEDBACK";
          calResult("correction cleared", "", "", now); resTimeout = 2500;
        }
        else if (id == M_OTA) { motorStop(); motorEnable(false); otaRun(); go(IDLE, millis()); }   // returns only if it could not start; otherwise it restarts the doser
#if HAS_POWER
        else if (id == M_OFF) powerOff();
#endif
        else go(IDLE, now);
      }
      break;

    case SCALE_TEST:                             // live weight to 0.01 g: one-second averages, press to zero, hold to leave
      if (avgCount != stSeen) { stSeen = avgCount; if (lastRaw < stLo) stLo = lastRaw; if (lastRaw > stHi) stHi = lastRaw; }
      if (avgDone()) {
        stVal = avgValue(); stMin = stLo; stMax = stHi; stLo = stHi = lastRaw; stSeen = 0; avgStart(HX_SPS);
        if (stPending && now - tPend >= PRESS_SETTLE_MS + 1100) { stTare = stVal; stPending = false; }   // zero from a full second taken after the press has died away
      }
      if (evClick) { stPending = true; tPend = now; }
      if (evLong) { avgWant = 0; go(IDLE, now); }
      lastInput = now;                           // keep the screen awake
      break;

    case SPEED_TEST:                             // 0 settle, 1 turn, 2 turning, 3 settle and weigh, 9 results
      if (spPhase == 9) {
        if (evClick && spBest >= 0) {            // use the fastest speed, and start learning the beans afresh at it
          S.fastRpm = SPEED_TEST_RPM[spBest];
          if (spYield[spBest] >= 0.03f && spYield[spBest] <= 1.5f) S.pocketG = spYield[spBest];
          if (S.learned > DOSE_KNOWN_AFTER) S.learned = DOSE_KNOWN_AFTER;
          storeSave(); go(IDLE, now);
        } else if (evClick || evLong) go(IDLE, now);
        break;
      }
      if (evClick || evLong) { motorStop(); motorEnable(false); avgWant = 0; speedTestFinish(); break; }   // stop early: show what it has
      lastInput = now;
      if (spPhase == 0 || spPhase == 3) {
        if (avgWant == 0 && now - tState >= 600) avgStart(HX_SPS);           // let it settle, then a one-second average
        if (avgDone()) {
          double v = avgValue(); avgWant = 0;
          if (spPhase == 3) {
            float g = FLOW * (float)((spA - v) / S.cal);
            spYield[spI] = g / SPEED_TEST_POCKETS;
            spRate[spI] = spYield[spI] * SPEED_TEST_RPM[spI] * POCKETS / 60.0f;   // grams per second while turning
            spI++;
          }
          spA = v;
          if (spI >= SPEED_TEST_N || (!SCALE_UNDER_CUP && S.calibrated && gramsOf(v) < EMPTY_BELOW_G + 4.0f)) { speedTestFinish(); break; }
          motorMove(pocketSteps(SPEED_TEST_POCKETS), SPEED_TEST_RPM[spI], DIR_FORWARD);
          spPhase = 2; tState = now;
        }
      } else if (spPhase == 2 && !motorBusy()) { motorEnable(false); spPhase = 3; tState = now; }
      break;
    case CONTACT: {                              // see CONTACT_CYCLES. Phases: 0 wait, 1 averaging, 2 turning
      lastInput = now;                           // keep the screen awake
      if (ctDone) { if (evClick || evLong) go(IDLE, now); break; }
      if (evClick || evLong) { motorStop(); motorEnable(false); avgWant = 0; go(IDLE, now); break; }
      uint32_t wait = ctCycle < 0 ? PRESS_SETTLE_MS : (ctCycle >= CONTACT_CYCLES ? CONTACT_CREEP_MS : CONTACT_REST_MS);
      if (ctPhase == 0 && now - ctT >= wait) { avgStart(ctCycle < 0 ? HX_SPS * 2 : (HX_SPS * 3) / 2); ctPhase = 1; }
      else if (ctPhase == 1 && avgDone()) {
        double v = avgValue(); avgWant = 0;
        if (ctCycle < 0) {
          ctRef = v;
          if (S.calibrated && gramsOf(v) > EMPTY_BELOW_G) { fault("Empty the hopper first", now); break; }
        } else {
          float dev = (float)((v - ctRef) / S.cal);
          if (ctCycle >= CONTACT_CYCLES) { ctCreep = dev; ctDone = true; }
          else if (fabsf(dev) > ctWorst) ctWorst = fabsf(dev);
#if SERIAL_LOG && !defined(HOST_SIM)
          if (Serial && Serial.availableForWrite() >= 32) Serial.printf("C,%d,%.3f\n", ctCycle + 1, dev);
#endif
        }
        if (ctDone) break;
        ctCycle++;
        if (ctCycle < CONTACT_CYCLES) { motorMove((long)STEPS_PER_REV, FAST_RPM, (ctCycle & 1) ? !DIR_FORWARD : DIR_FORWARD); ctPhase = 2; }   // both ways, like a dose with rescues
        else { ctPhase = 0; ctT = now; }
      }
      else if (ctPhase == 2 && !motorBusy()) { motorEnable(false); ctPhase = 0; ctT = now; }
      break;
    }

    case PURGE:
#if SCALE_UNDER_CUP
      if (((double)emaRaw - purgeRef) / S.cal > PURGE_GAIN_G) { purgeRef = emaRaw; tPurgeGain = now; }   // beans are still landing
      if (now - tPurgeGain > PURGE_IDLE_MS) { motorStop(); motorEnable(false); go(IDLE, now); break; }    // nothing for 3 s: the hopper is empty
#endif
      if (evClick || now - tState > 60000) { motorStop(); motorEnable(false); go(IDLE, now); }
      break;

    case ZERO_WAIT:
      if (avgWant == 0 && now - tState >= PRESS_SETTLE_MS) avgStart(HX_SPS * 2);       // hands off first, then a 2 s average
      if (avgDone()) { S.empty = (long)avgValue(); avgWant = 0; storeSave(); go(IDLE, now); }
      break;

    case CAL_SET:                                // the reference weight: set its value, take it off the hopper, press
      if (evTurn) {                              // 0.1 g steps, 1 g steps when spun quickly
        S.calRef += evTurn * ((now - lastTurn < 40) ? 1.0f : 0.1f); lastTurn = now;
        if (S.calRef < 20) S.calRef = 20;
        if (S.calRef > 500) S.calRef = 500;
        S.calRef = (float)((long)(S.calRef * 10 + 0.5f)) / 10.0f;
      }
      if (evLong) go(IDLE, now);
      if (evClick) calStart(calCheck, now);
      break;
    case CAL_MEASURE:                            // hold = give up, nothing is changed
      if (evLong) { avgWant = 0; go(IDLE, now); break; }
      calTick(now);
      lastInput = now;                           // keep the screen awake
      break;
    case CAL_RESULT:
      if (evLong || (resTimeout && now - tState > resTimeout)) { go(IDLE, now); break; }
      if (evClick) {
        if (calOfferFix) {                       // the check was the first placement of a calibration: carry on from there
          calCheck = false; calOfferFix = false; calStep = 3; calStepBegin(now); go(CAL_MEASURE, now);
        } else go(IDLE, now);
      }
      break;
  }

  // ---- display, 10 times a second
  if (now - tDraw >= 100) {
    tDraw = now;
    if (state == IDLE && !asleep && now - lastInput > DISPLAY_SLEEP_MS) { asleep = true; uiSleep(true); }
    if (!asleep) {
      char b[28];
      switch (state) {
        case IDLE:      uiIdle(S.target, gramsOf(emaRaw), S.calibrated); break;
        case PREP: case BURST: case UNJAM: case REST: uiDosing(S.target, shownG(state == BURST ? liveDisp : dispensed)); break;
        case DONE:      uiDone(S.target, shownG(dispensed)); break;
        case FEEDBACK:  uiFeedback(fbShown, fbEntry); break;
        case FAULT:     uiMessage("STOPPED", faultText, "press to continue"); break;
        case PAUSED:
          snprintf(b, sizeof b, "PAUSED at %.1f g", shownG(dispensed));
          uiMessage(b, pauseWhy == 1 ? "no beans: refill," : (pauseWhy == 2 ? "press = carry on" : "put the cup back"),
                    pauseWhy == 1 ? "press=go  hold=end" : (pauseWhy == 2 ? "hold = end here" : "(or press)  hold=end"));
          break;
        case MENU:      uiMenu(menuSel); break;
        case PURGE:     uiMessage("PURGE", "disc running", SCALE_UNDER_CUP ? "stops when empty/press" : "press to stop"); break;
        case SPEED_TEST:
          if (spPhase != 9) { snprintf(b, sizeof b, "%.0f rpm  (%d of %d)", SPEED_TEST_RPM[spI < SPEED_TEST_N ? spI : SPEED_TEST_N - 1], spI + 1, SPEED_TEST_N); uiMessage("SPEED TEST", b, "cup under! press=stop"); }
          else if (spBest < 0) uiMessage("SPEED TEST", "no result", "press to go back");
          else { snprintf(b, sizeof b, "best %.0f rpm %.2f g/s", SPEED_TEST_RPM[spBest], spRate[spBest]); uiMessage("SPEED TEST", b, "press=use  hold=keep"); }
          break;
        case CONTACT:   uiContact(ctCycle, CONTACT_CYCLES, ctCycle >= CONTACT_CYCLES, ctDone, ctWorst, ctCreep); break;
        case SCALE_TEST: uiScale((float)((stVal - stTare) / S.cal), stPending ? -1.0f : fabsf((float)((stMax - stMin) / S.cal))); break;
        case CAL_SET:
          snprintf(b, sizeof b, "weight: %.1f g", S.calRef);
          uiLines(calCheck ? "CHECK SCALE" : "CALIBRATE", b, S.calibrated ? "weight off, press" : (SCALE_UNDER_CUP ? "EMPTY pad, press" : "EMPTY hopper, press"), "turn = set weight");
          break;
        case CAL_MEASURE: {
          char t[24], l1[24];
          int steps = calCheck ? 3 : (calStep >= 5 ? 7 : 5);
          snprintf(t, sizeof t, "%s %d/%d", calCheck ? "CHECK" : "CALIBRATE", calStep + 1, steps);
          if (calWaitChange) snprintf(l1, sizeof l1, (calStep % 2) ? (SCALE_UNDER_CUP ? "put %.0f g on the pad" : "put %.0f g in hopper") : (SCALE_UNDER_CUP ? "take the weight off" : "take the weight out"), S.calRef);
          else               snprintf(l1, sizeof l1, "measuring...");
          uiLines(t, l1, calWaitChange ? "then hands off" : "hands off", "hold = cancel");
          break;
        }
        case CAL_RESULT: uiLines(resTitle, calMsg[0], calMsg[1], calMsg[2]); break;
        default:        uiMessage("", "measuring...", "hands off"); break;
      }
    }
  }
#if SERIAL_LOG && !defined(HOST_SIM)
  // ---- serial log, 5 lines a second: time ms, state, raw reading, hopper grams, grams dispensed (or scale-test grams)
  static uint32_t tLog = 0;
  while (Serial && Serial.available() > 0) {             // "?" typed in the serial monitor: print what has been learned
    int ch = Serial.read();
    if (ch == '?' && repPos >= repLen && (state == IDLE || state == DONE || state == FAULT)) repStatus();
  }
  if (repPos < repLen) {                                 // a report is waiting: send it a line at a time as room allows, and hold the running log back
    while (repPos < repLen && Serial) {
      const char *nl = (const char *)memchr(repBuf + repPos, '\n', repLen - repPos);
      int n = nl ? (int)(nl - (repBuf + repPos)) + 1 : repLen - repPos;
      if (n > 64) n = 64;                                // long lines go in pieces: the USB buffer is small
      if (Serial.availableForWrite() < n) break;
      Serial.write((const uint8_t *)(repBuf + repPos), n); repPos += n;
    }
    if (!Serial) repPos = repLen;                        // nobody listening: drop it
    tLog = now;
  } else if (now - tLog >= 200) {
    tLog = now;
    if (Serial && Serial.availableForWrite() >= 64)      // only when a monitor is listening and there is room: never block
    Serial.printf("%lu,%d,%ld,%.2f,%.2f\n", (unsigned long)now, (int)state, lastRaw, gramsOf(emaRaw),
                  state == SCALE_TEST ? (float)((stVal - stTare) / S.cal) : (state == BURST ? liveDisp : dispensed));
  }
#endif
}

// One line per burst on the serial monitor, starting with "B":
// B, pockets turned, rpm, direction, why it ended (0 complete, 1 shaking, 2 weight was not leaving, 4 stop), grams expected, grams measured, dry pockets in a row, rescue rung, scale knocked?,
// learned grams per pocket, total dispensed, weighings in this dose that never became steady
static void logBurst(float expd, float delta, bool jolt) {
#if SERIAL_LOG && !defined(HOST_SIM)
  if (Serial && Serial.availableForWrite() >= 96)
    Serial.printf("B,%.1f,%.0f,%d,%d,%.2f,%.2f,%.1f,%d,%d,%.3f,%.2f,%d\n", pocketsDone, burstRpm, dirNow, burstReason, expd, delta,
                  dryPockets, recLevel, jolt ? 1 : 0, S.pocketG, before + delta, unsteady);
#elif defined(HOST_SIM)
  simBurstHook(pocketsDone, burstRpm, burstReason, expd, delta, before + delta, jolt);
#else
  (void)expd; (void)delta; (void)jolt;
#endif
}

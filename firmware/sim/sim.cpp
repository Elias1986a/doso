// Desktop simulator for the Doso firmware: runs the real dosing logic from bean_doser.ino against a made-up doser
// (disc, beans, load cell, HX711) to compare dose time and accuracy between firmware versions.
// The physics below are GUESSES, not measurements: use the results to compare versions, not as real-world seconds.
//
//   g++ -O2 -std=c++17 -o sim firmware/sim/sim.cpp && ./sim            (from the repository root)
//   add -DDOSO_BOARD=1 -DHX_SPS=80 for the main board: the scale is under the cup and sees beans when they land
//   ./sim --doses 20 --target 18 --yield 0.147 --sps 10 --seed 1
#define HOST_SIM 1
#include <stdint.h>
#include <math.h>
#include <string.h>
#include <stdio.h>
#include <stdlib.h>
#include <random>
#include <deque>
#include <vector>
#include <algorithm>

static uint32_t simMs = 0;
uint32_t millis() { return simMs; }

// hardware layer, implemented below
bool scaleReady(); long scaleRead();
void motorRun(float rpm, int dir); void motorMove(long steps, float rpm, int dir); void motorStop();
bool motorBusy(); long motorStepsLeft(); void motorEnable(bool on);
int encoderTake(); bool buttonDown();
void storeLoad(); void storeSave();
void uiIdle(float, float, bool) {} void uiDosing(float, float) {} void uiDone(float, float) {}
void uiMessage(const char *, const char *, const char *) {} void uiMenu(int) {} void uiScale(float, float) {}
void uiSleep(bool) {} void halBegin() {} void otaRun() {}
void uiContact(int, int, bool, bool, float, float) {}
void uiLines(const char *, const char *, const char *, const char *) {}
float chipTempC() { return 25.0f; }
void uiFeedback(float, float) {}
static bool simTrace = false;
void simBurstHook(float pockets, float rpm, int reason, float expd, float delta, float total, bool jolt) {
  if (simTrace) printf("    burst %5.1f pockets @%2.0f rpm, end %d: expected %5.2f g, got %5.2f g, total %5.2f%s  t=%.1f s\n",
                       pockets, rpm, reason, expd, delta, total, jolt ? " JOLT" : "", millis() / 1000.0);
}

#include "../bean_doser/bean_doser.ino"

// ------------------------------------------------------------------ the made-up doser
static std::mt19937 rng(1);
static double urand() { return std::uniform_real_distribution<double>(0, 1)(rng); }
static double nrand() { return std::normal_distribution<double>(0, 1)(rng); }

struct Phys {
  // beans
  double yieldG = 0.147;          // average grams per pocket
  double beanG = 0.14, beanSd = 0.02;
  double p0 = 0.10, p2 = 0.15;    // chance a pocket carries no bean / two beans (else one)
  double fillRpm0 = 1e9;          // above this rpm pockets start to come up less full (guess; off by default)
#if DOSO_BOARD == 1
  double flightMs = 300;          // a bean lands in the cup this long after its pocket reaches the hole
  double cupG = 60;               // the cup on the pad
#else
  double flightMs = 100;          // a bean leaves the weighed part this long after its pocket reaches the hole
#endif
  // scale
  double empty = 100000, cal = 2100;
  double elecSd10 = 0.02;         // HX711 noise per reading at 10 SPS, grams (80 SPS: x2.5)
  double vibSd = 0.4;             // per-ms vibration while the disc turns, grams
  double motorOffset = 0.05;      // shift while the driver is on
  double oscHz = 15, oscTau = 0.25;  // ring of the hopper on the load cell after a kick
  double kickStop = 0.4, kickBean = 0.04, kickPress = 1.5;
  int sps = HX_SPS;
} P;

static double hopperG = 300.0;                 // beans in the hopper
static double outG = 0;                        // beans that have left
static std::deque<std::pair<uint32_t, double>> inFlight;
static double oscX = 0, oscV = 0;
static double hxAcc = 0; static int hxN = 0; static uint32_t hxNext = 100; static bool hxReady = false; static long hxVal = 0;

// motor
static long mLeft = 0; static float mRpm = 0, mTarget = 0; static int mDir = 1; static bool mEn = false; static uint32_t mStartAt = 0;
static double mPos = 0, mFrac = 0;             // steps in the dosing direction
static const double STEPS_PER_POCKET = 200.0 * MICROSTEPS / POCKETS;
static long pocketIdx = 0;

bool scaleReady() { return hxReady; }
long scaleRead() { hxReady = false; return hxVal; }
static void mStart(float rpm, int dir, long steps) {
  bool wasOn = mEn; mEn = true; mDir = dir; mTarget = rpm; mRpm = rpm < RAMP_START_RPM ? rpm : RAMP_START_RPM; mLeft = steps;
  mStartAt = simMs + (wasOn ? 2 : MOTOR_WAKE_MS);
}
void motorRun(float rpm, int dir) { mStart(rpm, dir, -1); }
void motorMove(long steps, float rpm, int dir) { if (steps > 0) mStart(rpm, dir, steps); }
void motorStop() { if (mLeft != 0) { oscV += P.kickStop * 2 * M_PI * P.oscHz; } mLeft = 0; }
bool motorBusy() { return mLeft != 0; }
long motorStepsLeft() { return mLeft < 0 ? 0 : mLeft; }
void motorEnable(bool on) { mEn = on; }

static bool btn = false; static int encQ = 0;
int encoderTake() { int d = encQ; encQ = 0; return d; }
bool buttonDown() { return btn; }
static Settings stored; static bool haveStored = false;
void storeLoad() { if (haveStored) S = stored; }
void storeSave() { stored = S; haveStored = true; }

static double fillFactor(float rpm) { return rpm <= P.fillRpm0 ? 1.0 : P.fillRpm0 / rpm; }
static void releasePocket(float rpm) {
  double u = urand(); int n = u < P.p0 ? 0 : (u < P.p0 + P.p2 ? 2 : 1);
  double g = 0; for (int i = 0; i < n; i++) if (urand() < fillFactor(rpm)) g += P.beanG + P.beanSd * nrand();
  double scale = P.yieldG / ((1 - P.p0 + P.p2) * P.beanG);  // so that the average is yieldG
  g *= scale;
  if (g > hopperG) g = hopperG;
  if (g > 0) inFlight.push_back({ simMs + (uint32_t)P.flightMs, g });
}
static void physStep() {
  // motor
  bool moving = false;
  if (mLeft != 0 && mEn && simMs >= mStartAt) {
    moving = true;
    if (mRpm < mTarget) { mRpm += RAMP_RPM_PER_S * 0.001f; if (mRpm > mTarget) mRpm = mTarget; }
    mFrac += mRpm * (200.0 * MICROSTEPS) / 60000.0;
    long n = (long)mFrac; mFrac -= n;
    if (mLeft > 0 && n > mLeft) n = mLeft;
    if (mLeft > 0) mLeft -= n;
    mPos += (mDir == DIR_FORWARD ? 1 : -1) * n;
    long idx = (long)floor(mPos / STEPS_PER_POCKET);
    while (idx > pocketIdx) { pocketIdx++; releasePocket(mRpm); }
    while (idx < pocketIdx) pocketIdx--;          // backing up drops nothing
    if (mLeft == 0) oscV += P.kickStop * 2 * M_PI * P.oscHz;
  }
  while (!inFlight.empty() && inFlight.front().first <= simMs) {
    hopperG -= inFlight.front().second; outG += inFlight.front().second; inFlight.pop_front();
    oscV += P.kickBean * 2 * M_PI * P.oscHz * (urand() < 0.5 ? 1 : -1);
  }
  // ring of the hopper
  double w = 2 * M_PI * P.oscHz, z = 1.0 / (P.oscTau * w), dt = 0.001;
  double a = -w * w * oscX - 2 * z * w * oscV;
  oscV += a * dt; oscX += oscV * dt;
#if DOSO_BOARD == 1
  // the pad carries the cup and what has landed in it; the disc is not on the scale, so its shaking reaches the pad only faintly
  double sig = 300.0 + P.cupG + outG + oscX + (mEn ? P.motorOffset : 0) + (moving ? 0.1 * P.vibSd * nrand() : 0);
#else
  double sig = 300.0 /* hopper parts */ + hopperG + oscX + (mEn ? P.motorOffset : 0) + (moving ? P.vibSd * nrand() : 0);
#endif
  hxAcc += sig; hxN++;
  if (simMs >= hxNext) {
    double g = hxAcc / hxN + P.elecSd10 * (P.sps > 10 ? 2.5 : 1.0) * nrand();
    hxVal = (long)llround(P.empty + (g - 300.0) * P.cal);
    hxReady = true; hxAcc = 0; hxN = 0; hxNext = simMs + 1000 / P.sps;
  }
}
static void tick(int ms) { for (int i = 0; i < ms; i++) { simMs++; physStep(); loop(); } }
static void press(int holdMs = 150) { btn = true; oscV += P.kickPress * 2 * M_PI * P.oscHz; tick(holdMs); btn = false; }

int main(int argc, char **argv) {
  bool speedTest = false, fidget = false; float simRpm = 0; int doses = 20; float target = 18.0f; unsigned seed = 1; bool cold = false; bool verbose = false;
  for (int i = 1; i < argc; i++) {
    auto is = [&](const char *s) { return !strcmp(argv[i], s) && i + 1 < argc; };
    if (is("--doses")) doses = atoi(argv[++i]);
    else if (is("--target")) target = atof(argv[++i]);
    else if (is("--yield")) P.yieldG = atof(argv[++i]);
    else if (is("--seed")) seed = atoi(argv[++i]);
    else if (is("--vib")) P.vibSd = atof(argv[++i]);
    else if (is("--fillrpm")) P.fillRpm0 = atof(argv[++i]);
    else if (is("--rpm")) simRpm = atof(argv[++i]);
    else if (is("--osctau")) P.oscTau = atof(argv[++i]);
    else if (is("--elec")) P.elecSd10 = atof(argv[++i]);
    else if (!strcmp(argv[i], "--cold")) cold = true;
    else if (!strcmp(argv[i], "--speedtest")) speedTest = true;
    else if (!strcmp(argv[i], "--fidget")) fidget = true;
    else if (!strcmp(argv[i], "-v")) verbose = true;
    else if (!strcmp(argv[i], "-t")) { verbose = true; simTrace = true; }
  }
  rng.seed(seed);
  // a unit that has been calibrated and has learned these beans (unless --cold)
  S.cal = P.cal; S.empty = (long)P.empty; S.calibrated = true;
  S.preset[0] = target; S.active = 0; S.target = target;
  if (!cold) { S.pocketG = P.yieldG; S.pocketVar = 0.006; S.learned = YIELD_MEMORY; S.beanG = P.beanG; }
#ifdef SIM_HAS_FASTRPM
  if (simRpm > 0) S.fastRpm = simRpm;
#endif
  stored = S; haveStored = true;
  setup();
  tick(3000);
#ifdef SIM_HAS_FASTRPM
  if (speedTest) {                               // hold for the menu, turn to "Speed test", press, wait, press to accept
    press(1000); tick(200); encQ = 5; tick(200); press(); tick(300);
    while (state == SPEED_TEST && spPhase != 9 && simMs < 200000) tick(1);
    for (int i = 0; i < spI; i++) printf("speed test: %2.0f rpm  %.3f g/pocket  %.2f g/s\n", SPEED_TEST_RPM[i], spYield[i], spRate[i]);
    tick(1000); press(); tick(500);
    printf("speed test chose %.0f rpm; state %d, pocketG %.3f, learned %d\n", S.fastRpm, (int)state, S.pocketG, S.learned);
  }
#endif
  std::vector<double> times, errs, moves, rests, bursts;
  for (int d = 0; d < doses; d++) {
    if (hopperG < target + 30) hopperG = 300;    // refill
#if DOSO_BOARD == 1
    outG = 0;                                    // a fresh cup
#endif
    tick(4000);                                  // hands off: the unit sits idle
    if (fidget) { oscV += 3.0 * 2 * M_PI * P.oscHz; tick(150); }   // the unit is bumped just before the press
    double out0 = outG; uint32_t t0 = simMs;
    press();
    while (state != DONE && state != FAULT && simMs - t0 < 200000) tick(1);
    double t = (simMs - t0) / 1000.0, real = 0;
    tick(1500);                                  // beans still in flight land
    real = outG - out0;
    if (state == FAULT) printf("dose %d FAULT: %s\n", d + 1, faultText);
    times.push_back(t); errs.push_back(real - target); moves.push_back(R.moveMs / 1000.0); rests.push_back(R.restMs / 1000.0); bursts.push_back(R.bursts);
    if (verbose) printf("dose %2d: %5.1f s (turning %4.1f, weighing %4.1f, %2d bursts), counted %.2f g, really %.2f g (%+.2f)\n",
                        d + 1, t, R.moveMs / 1000.0, R.restMs / 1000.0, R.bursts, dispensed, real, real - target);
    press(); tick(500);                          // back to idle
  }
  auto mean = [](std::vector<double> &v) { double s = 0; for (double x : v) s += x; return s / v.size(); };
  auto sd = [&](std::vector<double> &v) { double m = mean(v), s = 0; for (double x : v) s += (x - m) * (x - m); return sqrt(s / v.size()); };
  std::vector<double> ae; for (double e : errs) ae.push_back(fabs(e));
  std::sort(ae.begin(), ae.end());
  printf("fw %s, %d doses of %.1f g, %.3f g/pocket, %d SPS: time %.1f s (sd %.1f; turning %.1f, weighing %.1f, %.1f bursts), error mean %+.3f g, sd %.3f g, worst %.2f g\n",
         FW_VERSION, doses, target, P.yieldG, P.sps, mean(times), sd(times), mean(moves), mean(rests), mean(bursts), mean(errs), sd(errs), ae.back());
  return 0;
}

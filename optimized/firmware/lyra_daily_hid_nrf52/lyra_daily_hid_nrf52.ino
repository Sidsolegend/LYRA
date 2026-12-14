// =============================================================================
// LYRA - DAILY HID BUILD for the Seeed XIAO nRF52840 Sense Plus
// =============================================================================
// Port of ../lyra_daily_hid (ESP32-C3 + MPU-6050) to the nRF52840 board's own
// LSM6DS3TR-C IMU. Same DSP and gesture logic (../lib/*.h); only the edges change:
//   IMU        MPU-6050 on Wire        ->  onboard LSM6DS3TR-C on Wire1 (lyra_lsm6.h)
//   BLE-HID    NimBleKeyboard          ->  Adafruit Bluefruit BLEHidAdafruit
//   Config     NVS (Preferences)       ->  compiled-in defaults (no app-pushed profile)
//   Hardening  ESP task watchdog etc.  ->  not ported
//
// Build:  board "Seeed XIAO nRF52840 Sense Plus"  (Seeeduino:nrf52:xiaonRF52840SensePlus)
// Gestures (only when ARMED): flick R/L = next/prev, twist CW/CCW = vol up/down,
//   pinch = play/pause, double-flick = arm/disarm.  Green LED blinks on every
//   recognised gesture; two blinks = armed, one long = disarmed.
//
// AXES: remapped via LYRA_RING_AXES_OVERRIDE below (measured on the real board).
// If a flick/twist fires the wrong direction, flip that sign in the override.
// =============================================================================
#include <Adafruit_TinyUSB.h>
#include <bluefruit.h>
#include <Wire.h>

#define LYRA_WIRE Wire1                 // the IMU is on the second I2C bus
// Axis map measured on the XIAO in the case (2026-11-23): the wrist flick lands on the IMU's x axis and the twist on y,
// but the classifier expects flick on GY and twist on GZ. Cyclic remap (z,x,y)->(GX,GY,GZ) keeps handedness.
// Signs are unverified: if a flick/twist direction is reversed, flip that entry's sign here.
#define LYRA_RING_AXES_OVERRIDE {{2, 0, 1}, {-1, -1, 1}}   // right flick = next track (confirmed on the wrist); GX+GY negated together = proper rotation
#include "../lib/lyra_imu.h"
#include "../lib/lyra_features.h"
#include "../lib/lyra_classifier.h"
#include "../lib/lyra_lsm6.h"

using namespace lyra;

BLEDis    bledis;
BLEHidAdafruit blehid;

// ---- runtime state -----------------------------------------------------------
GyroBias     bias;
SampleClock  clock_;
Stage1Params s1;                        // compiled-in defaults (no NVS on this build)
TreeParams   tree;

float accelBuf[WINDOW], gxBuf[WINDOW], gyBuf[WINDOW], gzBuf[WINDOW];
bool  capturing = false;
int   captureIndex = 0;
float lastDt = DT_TRAIN_S;

bool     armed = false;
bool     flickPending = false;
bool     pendingFlickRight = false;
uint32_t flickPendingMs = 0;
const uint32_t DOUBLE_FLICK_MS = 1400;

// ---- green LED feedback (active-low), non-blocking ---------------------------
uint32_t ledOffAt = 0;
uint8_t  ledBlinksLeft = 0;
uint32_t ledNextMs = 0;
void ledBlink(uint8_t n, uint16_t ms = 80) {
  ledBlinksLeft = n; ledNextMs = millis(); ledOffAt = ms;
}
void ledService() {
  static bool on = false;
  if (!ledBlinksLeft && !on) return;
  uint32_t now = millis();
  if (now < ledNextMs) return;
  if (!on) { digitalWrite(LED_GREEN, LOW); on = true; ledNextMs = now + ledOffAt; }
  else     { digitalWrite(LED_GREEN, HIGH); on = false; if (ledBlinksLeft) ledBlinksLeft--; ledNextMs = now + 120; }
}

// ---- BLE-HID media keys ------------------------------------------------------
void sendMedia(uint16_t usage, const char* label) {
  if (Bluefruit.connected()) {
    blehid.consumerKeyPress(usage);
    delay(10);
    blehid.consumerKeyRelease();
    Serial.print("  -> "); Serial.println(label);
  } else {
    Serial.print("  (not connected, would send "); Serial.print(label); Serial.println(")");
  }
}

void startAdvertising() {
  Bluefruit.Advertising.addFlags(BLE_GAP_ADV_FLAGS_LE_ONLY_GENERAL_DISC_MODE);
  Bluefruit.Advertising.addTxPower();
  Bluefruit.Advertising.addAppearance(BLE_APPEARANCE_HID_KEYBOARD);
  Bluefruit.Advertising.addService(blehid);
  Bluefruit.Advertising.addName();
  Bluefruit.Advertising.restartOnDisconnect(true);
  Bluefruit.Advertising.setInterval(32, 244);
  Bluefruit.Advertising.setFastTimeout(30);
  Bluefruit.Advertising.start(0);
}

// ---- gesture -> action (same behavior as lyra_daily_hid) ---------------------
void act(Gesture g, bool flickRight, bool twistCW) {
  if (g == G_FLICK) {
    uint32_t now = millis();
    if (flickPending && (now - flickPendingMs) <= DOUBLE_FLICK_MS) {
      flickPending = false;
      armed = !armed;
      ledBlink(armed ? 2 : 1, armed ? 80 : 500);
      Serial.println(armed ? "*** ARMED ***" : "*** DISARMED ***");
    } else {
      flickPending = true; flickPendingMs = now; pendingFlickRight = flickRight;
    }
    return;
  }
  if (!armed) return;
  if (g == G_PINCH) {
    sendMedia(HID_USAGE_CONSUMER_PLAY_PAUSE, "play/pause");
  } else if (g == G_TWIST) {
    if (twistCW) sendMedia(HID_USAGE_CONSUMER_VOLUME_INCREMENT, "volume up");
    else         sendMedia(HID_USAGE_CONSUMER_VOLUME_DECREMENT, "volume down");
  }
}

void servicePendingFlick() {
  if (flickPending && (millis() - flickPendingMs) > DOUBLE_FLICK_MS) {
    flickPending = false;
    if (armed) {
      if (pendingFlickRight) sendMedia(HID_USAGE_CONSUMER_SCAN_NEXT, "next track");
      else                   sendMedia(HID_USAGE_CONSUMER_SCAN_PREVIOUS, "previous track");
    }
  }
}

void analyzeAndAct() {
  Features f = extractFeatures(accelBuf, gxBuf, gyBuf, gzBuf, s1.minGyroFloor, lastDt);
  Gesture g = classifyHybrid(f, s1, tree);
  if (g != G_NONE) ledBlink(1);

  bool flickRight = (f.peakGYSigned > 0);
  bool twistCW    = (f.peakGZSigned > 0);

  Serial.print("gesture: "); Serial.print(gestureName(g));
  Serial.print("  (peakGyro="); Serial.print(f.peakGyro, 0);
  Serial.print(" ratio="); Serial.print(f.ratio, 2);
  Serial.print(" dur="); Serial.print(f.durationCount, 1);
  Serial.print(" aStd="); Serial.print(f.accelStd, 2);
  Serial.print(" gy="); Serial.print(f.peakGYSigned, 0);
  Serial.print(" gz="); Serial.print(f.peakGZSigned, 0);
  float pkx = 0, pky = 0, pkz = 0;            // per-axis |peak| over the window (post-remap GX/GY/GZ), for axis diagnosis
  for (int i = 0; i < WINDOW; i++) { pkx = max(pkx, fabsf(gxBuf[i])); pky = max(pky, fabsf(gyBuf[i])); pkz = max(pkz, fabsf(gzBuf[i])); }
  Serial.print(" |GX|="); Serial.print(pkx, 0); Serial.print(" |GY|="); Serial.print(pky, 0);
  Serial.print(" |GZ|="); Serial.print(pkz, 0); Serial.println(")");

  act(g, flickRight, twistCW);
}

// ---- IMU power: P1.08 switches the IMU rail and must be HIGH-drive -----------
void imuPowerOn() {
  pinMode(PIN_LSM6DS3TR_C_POWER, OUTPUT);
  NRF_P1->PIN_CNF[8] = ((uint32_t)NRF_GPIO_PIN_DIR_OUTPUT << GPIO_PIN_CNF_DIR_Pos)
                     | ((uint32_t)NRF_GPIO_PIN_INPUT_DISCONNECT << GPIO_PIN_CNF_INPUT_Pos)
                     | ((uint32_t)NRF_GPIO_PIN_NOPULL << GPIO_PIN_CNF_PULL_Pos)
                     | ((uint32_t)NRF_GPIO_PIN_H0H1 << GPIO_PIN_CNF_DRIVE_Pos)
                     | ((uint32_t)NRF_GPIO_PIN_NOSENSE << GPIO_PIN_CNF_SENSE_Pos);
  digitalWrite(PIN_LSM6DS3TR_C_POWER, HIGH);
  delay(100);
}

// =============================================================================
void setup() {
  Serial.begin(115200);
  Serial.setTimeout(50);
  uint32_t t0 = millis();
  while (!Serial && millis() - t0 < 2000) delay(10);   // don't block when nothing is listening

  pinMode(LED_GREEN, OUTPUT); digitalWrite(LED_GREEN, HIGH);

  imuPowerOn();
  if (!lsmBringUp(0, 0)) {          // pins are fixed by the variant on nRF52
    Serial.println("# ERROR: LSM6DS3TR-C not answering on Wire1 (0x6A)");
    for (;;) { digitalWrite(LED_RED, LOW); delay(150); digitalWrite(LED_RED, HIGH); delay(150); }
  }
  Serial.println("# Calibrating gyro zero -- hold the device STILL...");
  delay(300);
  lsmCalibrateGyro(bias);

  Bluefruit.begin();
  Bluefruit.setTxPower(4);
  Bluefruit.setName("LYRA");
  bledis.setManufacturer("LYRA");
  bledis.setModel("LYRA nRF52");
  bledis.begin();
  blehid.begin();
  Bluefruit.Periph.setConnInterval(9, 16);
  startAdvertising();

  Serial.println("# LYRA ready. Pair 'LYRA' over Bluetooth. Double-flick to ARM.");
  ledBlink(2);
}

// =============================================================================
void loop() {
  ledService();

  while (Serial.available()) {
    String s = Serial.readStringUntil('\n'); s.trim();
    if (s.equalsIgnoreCase("@zero")) {
      Serial.println("# manual re-zero -- hold still...");
      delay(200); lsmCalibrateGyro(bias);
    }
  }

  servicePendingFlick();

  float dt;
  if (!clock_.due(&dt)) return;

  LsmSample s;
  if (!lsmReadSample(s)) { capturing = false; return; }

  float accelMag = sqrt(s.a[0]*s.a[0] + s.a[1]*s.a[1] + s.a[2]*s.a[2]);
  float gx = (s.g[0] - bias.GX0) / LSM_GYRO_LSB_PER_DPS;
  float gy = (s.g[1] - bias.GY0) / LSM_GYRO_LSB_PER_DPS;
  float gz = (s.g[2] - bias.GZ0) / LSM_GYRO_LSB_PER_DPS;

  if (!capturing) zuptUpdate(bias, accelMag, gx, gy, gz, s.g[0], s.g[1], s.g[2]);

  if (!capturing && accelMag > TRIGGER_THRESHOLD) {
    capturing = true; captureIndex = 0; lastDt = dt;
  }
  if (capturing) {
    if (captureIndex < WINDOW) {
      accelBuf[captureIndex] = accelMag;
      gxBuf[captureIndex] = gx; gyBuf[captureIndex] = gy; gzBuf[captureIndex] = gz;
      captureIndex++;
    } else {
      analyzeAndAct();
      capturing = false;
    }
  }
}

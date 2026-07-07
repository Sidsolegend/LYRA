// =============================================================================
// LYRA — FINAL DAILY-USE FIRMWARE   (BLE-HID media control, hybrid classifier)
// =============================================================================
// MPU-6050 / clone (+/-4g, +/-2000 dps) -> 1.35 g motion trigger -> 60-sample
// window -> 9 features -> HYBRID classifier -> BLE-HID media key.
//
// HYBRID CLASSIFIER  (the validated result of the multi-subject study):
//   stage 1 (rules):   peakGyro < 220                -> NONE
//                      peakGyro >= 700 AND ratio>1.20 -> FLICK
//   stage 2 (learned decision tree): everything else -> NONE / PINCH / TWIST
//   Rules own flick (100% across every subject tested); the learned tree owns
//   the twist/pinch decision, where a fixed 700 cutoff failed gentle twisters.
//   Leave-one-subject-out (me/papa/mama): flick 99%, pinch 79%, twist 76%
//   (vs rules' twist 63%).
//
// GESTURES -> ACTIONS  (only when ARMED):
//   flick right / left  -> next / previous track
//   twist CW / CCW      -> volume up / down
//   pinch               -> play / pause
//   double-flick        -> toggle ARM / DISARM
//   Disarmed = nothing fires, so hair-scratches and incidental motion are
//   harmless. This is the real defense against false positives, by design.
//
// DEPENDENCY: a NimBLE-based BLE-keyboard library exposing media keys, included
//   below as <NimBleKeyboard.h> (your build's library; NOT the deprecated
//   T-vK Bluedroid one). It shares the NimBLE stack with your stream firmware,
//   so no Bluedroid/NimBLE clash.
//
// HONESTY NOTES (read these):
//  - The gyro drift correction and the feature extraction are the exact,
//    validated blocks from the collection build, so the features fed to the
//    tree match what the tree was trained on. Do NOT change them, or the
//    learned thresholds stop meaning anything.
//  - The BLE-HID + arm/disarm match your V1 collection build: same NimBLE
//    keyboard API, same double-flick arm (1400 ms window), same direction
//    signs you already validated. The genuinely new pieces vs V1 are
//    classifyHybrid() and the gyro drift correction (boot zero + rest re-zero,
//    which also fixes V1's stale hardcoded GX0/GY0/GZ0 -- wrong on this clone).
//  - I could not compile this in the build environment. If a gesture fires the
//    wrong direction for how you wear it, flip the two `> 0` comparisons in
//    analyzeAndAct() -- but they match V1, so they should already be right.
// =============================================================================

#include <Wire.h>
#include <NimBleKeyboard.h>
#include <Preferences.h>

// Same library, class, constructor, and media-key names as your V1 build.
BleKeyboard bleKeyboard("LYRA", "LYRA", 100);

#define MPU_ADDR 0x68
const float ACCEL_SCALE = 8192.0;  // +/-4g
const float GYRO_SCALE  = 16.4;    // +/-2000 dps

// ---- gyro zero-rate bias: boot-measured, then drift-corrected at rest --------
int32_t GX0 = 34, GY0 = 657, GZ0 = 152;          // seeded; overwritten at boot
const float   REST_ACCEL_BAND = 0.05;            // |accelMag-1g| < this == still
const float   REST_GYRO_BAND  = 8.0;             // every axis < this dps == still
const int     REST_SAMPLES    = 40;              // ~0.4 s still -> consider re-zero
const int32_t DRIFT_CLAMP     = 120;             // re-zero may move <= ~7 dps from trusted
int32_t  GX0ref = 34, GY0ref = 657, GZ0ref = 152;
int64_t  restSumX = 0, restSumY = 0, restSumZ = 0;
int      restN = 0;
uint32_t lastBiasReport = 0;

// ---- capture / features ------------------------------------------------------
const int WINDOW = 60;
float accelBuf[WINDOW], gxBuf[WINDOW], gyBuf[WINDOW], gzBuf[WINDOW];
bool  capturing = false;
int   captureIndex = 0;
const float TRIGGER_THRESHOLD = 1.35;
float       MIN_GYRO_FLOOR = 220.0;   // stage-1 floor   (runtime; overridden by NVS)
const float FLICK_GYRO     = 700.0;   // stage-1 flick gate (FIXED by design)
float       RATIO_CUT      = 1.20;    // stage-1 flick gate (runtime; overridden by NVS)

// ---- app-pushed config (written by the LYRA-CAL build, read here from NVS) ---
// Daily use is app-free; to (re)configure, flash the calibration-stream build,
// push from the app, then flash THIS build back. NVS survives a normal re-flash
// (do NOT select "Erase All Flash Contents"). Falls back to the values above.
Preferences prefs;
#define NVS_NS "lyracfg"     // MUST match the calibration-stream build
#define NUM_FEATURES 9
#define MAX_CUSTOM   4
// Layout MUST be byte-identical to the calibration-stream build (shared blob).
struct GTemplate {
  char  name[16];
  char  action;            // 'P' play/pause  'N' next  'B' prev  'U' vol+  'D' vol-  'M' mute
  float mean[NUM_FEATURES];
  float std[NUM_FEATURES];
  float thresh;            // RMS z-score match threshold
};
GTemplate customGestures[MAX_CUSTOM];
int customCount = 0;

// ---- arm / disarm + single-vs-double-flick disambiguation --------------------
bool     armed = false;
bool     flickPending = false;        // a flick is waiting to see if a 2nd follows
bool     pendingFlickRight = false;
uint32_t flickPendingMs = 0;
const uint32_t DOUBLE_FLICK_MS = 1400; // two flicks within this = double-flick (matches V1)

// =============================================================================
void writeMPU(byte reg, byte data) {
  Wire.beginTransmission(MPU_ADDR);
  Wire.write(reg); Wire.write(data);
  Wire.endTransmission(true);
}

bool readMPU(byte reg, uint8_t count, uint8_t *buf) {
  Wire.beginTransmission(MPU_ADDR);
  Wire.write(reg);
  if (Wire.endTransmission(false) != 0) return false;
  Wire.requestFrom(MPU_ADDR, count);
  for (int i = 0; i < count; i++) {
    if (Wire.available()) buf[i] = Wire.read();
    else return false;
  }
  return true;
}

// ---- robust MPU bring-up: the software equivalent of "pressing EN" ----------
// Clone MPU-6050s often power up in a bad state on a COLD boot -- the ESP boots
// faster than the sensor's regulator/oscillator settle, so the init writes land
// on a not-ready chip and it streams garbage. On the big ESP32 a manual EN press
// "fixed" it (sensor stayed powered + settled, ESP re-init was clean). The C3
// SuperMini has no EN button, so we reproduce that press here: settle, recover a
// hung bus, full DEVICE_RESET, then retry until WHO_AM_I answers sane.

bool mpuWhoAmIOK() {
  uint8_t w[1] = {0};
  if (!readMPU(0x75, 1, w)) return false;
  return !(w[0] == 0x00 || w[0] == 0xFF);   // genuine 0x68; clones 0x70/71/72/98...
}

// Free a slave clamping SDA low (classic "dead bus" after a reset mid-transfer):
// manually clock SCL until SDA releases, then issue a STOP. Run BEFORE Wire.begin.
void i2cBusRecover(int sda, int scl) {
  pinMode(scl, OUTPUT_OPEN_DRAIN); pinMode(sda, INPUT_PULLUP);
  digitalWrite(scl, HIGH);
  for (int i = 0; i < 9 && digitalRead(sda) == LOW; i++) {
    digitalWrite(scl, LOW);  delayMicroseconds(5);
    digitalWrite(scl, HIGH); delayMicroseconds(5);
  }
  pinMode(sda, OUTPUT_OPEN_DRAIN);            // STOP: SDA low->high while SCL high
  digitalWrite(sda, LOW);  delayMicroseconds(5);
  digitalWrite(scl, HIGH); delayMicroseconds(5);
  digitalWrite(sda, HIGH); delayMicroseconds(5);
}

// Full reset + reconfigure. Returns true once the sensor answers WHO_AM_I sane.
bool initMPU() {
  writeMPU(0x6B, 0x80); delay(100);          // DEVICE_RESET
  for (int i = 0; i < 20; i++) {             // wait for reset bit to self-clear
    uint8_t p[1];
    if (readMPU(0x6B, 1, p) && !(p[0] & 0x80)) break;
    delay(10);
  }
  writeMPU(0x68, 0x07); delay(100);          // SIGNAL_PATH_RESET (gyro+accel+temp)
  writeMPU(0x6B, 0x01); delay(50);           // wake, clock = PLL/X-gyro (stable on clones)
  writeMPU(0x1B, 0x18); delay(10);           // gyro +/-2000 dps
  writeMPU(0x1C, 0x08); delay(10);           // accel +/-4g
  return mpuWhoAmIOK();
}

// Average raw gyro while still to (re)establish the trusted zero. Used at boot
// and by the "@zero" serial command.
void calibrateGyroBias(int samples) {
  int64_t sx = 0, sy = 0, sz = 0;
  int16_t mnx = 32767, mny = 32767, mnz = 32767;
  int16_t mxx = -32768, mxy = -32768, mxz = -32768;
  int got = 0;
  for (int i = 0; i < samples; i++) {
    uint8_t d[14];
    if (readMPU(0x3B, 14, d)) {
      int16_t rx = (d[8] << 8) | d[9];
      int16_t ry = (d[10] << 8) | d[11];
      int16_t rz = (d[12] << 8) | d[13];
      sx += rx; sy += ry; sz += rz;
      mnx = min(mnx, rx); mxx = max(mxx, rx);
      mny = min(mny, ry); mxy = max(mxy, ry);
      mnz = min(mnz, rz); mxz = max(mxz, rz);
      got++;
    }
    delay(3);
  }
  if (got > 0) { GX0 = sx / got; GY0 = sy / got; GZ0 = sz / got; }
  GX0ref = GX0; GY0ref = GY0; GZ0ref = GZ0;
  restSumX = restSumY = restSumZ = 0; restN = 0;
  Serial.print("# gyro zero: GX0="); Serial.print(GX0);
  Serial.print(" GY0="); Serial.print(GY0);
  Serial.print(" GZ0="); Serial.println(GZ0);
  int spread = max((int)(mxx - mnx), max((int)(mxy - mny), (int)(mxz - mnz)));
  if (spread > 400) Serial.println("# WARNING: motion during cal -- hold still & redo");
}

// ---- helpers shared with the collection build (identical maths) --------------
int countAboveFloor(float *gx, float *gy, float *gz, int len, float floor) {
  int count = 0;
  for (int i = 0; i < len; i++) {
    float g = max(fabs(gx[i]), max(fabs(gy[i]), fabs(gz[i])));
    if (g > floor) count++;
  }
  return count;
}

int countAccelSpikes(float *buf, int len, float threshold) {
  int bursts = 0; bool above = false;
  for (int i = 0; i < len; i++) {
    bool nowAbove = buf[i] > threshold;
    if (nowAbove && !above) bursts++;
    above = nowAbove;
  }
  return bursts;
}

// ---- HYBRID classifier -------------------------------------------------------
// stage 2: the decision tree learned on every non-flick rep (me/papa/mama).
// Call ONLY when stage 1 returns neither NONE nor FLICK.
String stage2(float peakGyro, float ratio, int durationCount,
              float absGy, float absGz, float peakAccel,
              float accelMean, float accelStd, int spikeCount) {
  if (durationCount <= 18.5f) {
    if (accelMean <= 1.159f) {
      if (peakGyro <= 354.8f) return "NONE";
      else { if (spikeCount <= 2.5f) return "TWIST"; else return "NONE"; }
    } else {
      if (accelStd <= 0.692f) return "PINCH";   // (tree's redundant split collapsed)
      else return "NONE";                        // high accel variance -> scratch/garbage
    }
  } else {
    if (peakGyro <= 422.05f) return "NONE";
    else return "TWIST";                          // sustained + real gyro -> twist
  }
}

String classifyHybrid(float peakGyro, float ratio, int durationCount,
                      float absGy, float absGz, float peakAccel,
                      float accelMean, float accelStd, int spikeCount) {
  if (peakGyro < MIN_GYRO_FLOOR) return "NONE";                 // stage-1 floor
  if (peakGyro >= FLICK_GYRO && ratio > RATIO_CUT) return "FLICK"; // stage-1 flick
  return stage2(peakGyro, ratio, durationCount, absGy, absGz,
                peakAccel, accelMean, accelStd, spikeCount);      // stage-2 tree
}

// =============================================================================
void sendMedia(const MediaKeyReport key, const char *label) {
  if (bleKeyboard.isConnected()) {
    bleKeyboard.write(key);
    Serial.print("  -> "); Serial.println(label);
  } else {
    Serial.print("  (not connected, would send "); Serial.print(label); Serial.println(")");
  }
}

// ---- app-pushed config: load from NVS + custom-gesture matcher ---------------
void loadConfigNVS() {
  prefs.begin(NVS_NS, true);   // read-only
  if (prefs.getBool("hasP", false)) {
    MIN_GYRO_FLOOR = prefs.getFloat("gf", MIN_GYRO_FLOOR);
    RATIO_CUT      = prefs.getFloat("rc", RATIO_CUT);
    // The pushed pinch gate ("ps") is subsumed by the stage-2 tree in this
    // build, so it is intentionally not applied to the daily classifier.
  }
  customCount = prefs.getInt("gn", 0);
  if (customCount > MAX_CUSTOM) customCount = MAX_CUSTOM;
  for (int i = 0; i < customCount; i++) {
    char key[4]; snprintf(key, sizeof(key), "g%d", i);
    prefs.getBytes(key, &customGestures[i], sizeof(GTemplate));
  }
  prefs.end();
}

void fireAction(char a, const char* label) {
  switch (a) {
    case 'N': sendMedia(KEY_MEDIA_NEXT_TRACK, label); break;
    case 'B': sendMedia(KEY_MEDIA_PREVIOUS_TRACK, label); break;
    case 'U': sendMedia(KEY_MEDIA_VOLUME_UP, label); break;
    case 'D': sendMedia(KEY_MEDIA_VOLUME_DOWN, label); break;
    case 'M': sendMedia(KEY_MEDIA_MUTE, label); break;   // adjust if your lib lacks MUTE
    case 'P':
    default:  sendMedia(KEY_MEDIA_PLAY_PAUSE, label); break;
  }
}

// RMS z-score distance of a feature vector to a template (lower = closer).
float customDistance(const GTemplate& t, const float* feat) {
  float s = 0;
  for (int j = 0; j < NUM_FEATURES; j++) {
    float sd = t.std[j] > 1e-3f ? t.std[j] : 1e-3f;
    float z = (feat[j] - t.mean[j]) / sd;
    s += z * z;
  }
  return sqrt(s / NUM_FEATURES);
}

// index of the closest custom gesture within its own threshold, or -1.
int matchCustom(const float* feat) {
  int best = -1; float bestDist = 1e9f;
  for (int i = 0; i < customCount; i++) {
    float d = customDistance(customGestures[i], feat);
    if (d < customGestures[i].thresh && d < bestDist) { bestDist = d; best = i; }
  }
  return best;
}

// Act on a classified gesture. Flicks are deferred so a double-flick can be
// caught (it toggles arm/disarm instead of skipping a track).
void act(const String &g, bool flickRight, bool twistCW) {
  if (g == "FLICK") {
    uint32_t now = millis();
    if (flickPending && (now - flickPendingMs) <= DOUBLE_FLICK_MS) {
      // second flick in time -> DOUBLE-FLICK -> toggle arm
      flickPending = false;
      armed = !armed;
      Serial.println(armed ? "*** ARMED ***" : "*** DISARMED ***");
    } else {
      // first flick: hold it; loop() will fire it if no 2nd flick arrives
      flickPending = true;
      flickPendingMs = now;
      pendingFlickRight = flickRight;
    }
    return;
  }
  // non-flick gestures act immediately, only when armed
  if (!armed) return;
  if (g == "PINCH") {
    sendMedia(KEY_MEDIA_PLAY_PAUSE, "play/pause");
  } else if (g == "TWIST") {
    if (twistCW) sendMedia(KEY_MEDIA_VOLUME_UP, "volume up");
    else         sendMedia(KEY_MEDIA_VOLUME_DOWN, "volume down");
  }
}

// fire a pending single-flick once the double-flick window passes
void servicePendingFlick() {
  if (flickPending && (millis() - flickPendingMs) > DOUBLE_FLICK_MS) {
    flickPending = false;
    if (armed) {
      if (pendingFlickRight) sendMedia(KEY_MEDIA_NEXT_TRACK, "next track");
      else                   sendMedia(KEY_MEDIA_PREVIOUS_TRACK, "previous track");
    }
  }
}

// =============================================================================
void analyzeAndAct() {
  float peakGX = 0, peakGY = 0, peakGZ = 0, peakGYSigned = 0, peakGZSigned = 0;
  for (int i = 0; i < WINDOW; i++) {
    if (fabs(gxBuf[i]) > peakGX) peakGX = fabs(gxBuf[i]);
    if (fabs(gyBuf[i]) > peakGY) { peakGY = fabs(gyBuf[i]); peakGYSigned = gyBuf[i]; }
    if (fabs(gzBuf[i]) > peakGZ) peakGZ = fabs(gzBuf[i]);
    if (fabs(gzBuf[i]) > fabs(peakGZSigned)) peakGZSigned = gzBuf[i];
  }
  float peakGyro = max(peakGX, max(peakGY, peakGZ));
  float sorted[3] = {peakGX, peakGY, peakGZ};
  for (int i = 0; i < 3; i++)
    for (int j = i + 1; j < 3; j++)
      if (sorted[j] > sorted[i]) { float t = sorted[i]; sorted[i] = sorted[j]; sorted[j] = t; }
  float ratio = sorted[0] / (sorted[1] + sorted[2] + 0.001);

  float peakAccel = 0, accelSum = 0;
  for (int i = 0; i < WINDOW; i++) { if (accelBuf[i] > peakAccel) peakAccel = accelBuf[i]; accelSum += accelBuf[i]; }
  float accelMean = accelSum / WINDOW;
  float accelVar = 0;
  for (int i = 0; i < WINDOW; i++) { float d = accelBuf[i] - accelMean; accelVar += d * d; }
  float accelStd = sqrt(accelVar / WINDOW);
  int spikeCount    = countAccelSpikes(accelBuf, WINDOW, TRIGGER_THRESHOLD);
  int durationCount = countAboveFloor(gxBuf, gyBuf, gzBuf, WINDOW, MIN_GYRO_FLOOR);

  // absGy/absGz are the magnitudes the tree was trained on (= peak |gy|, |gz|)
  String g = classifyHybrid(peakGyro, ratio, durationCount,
                            peakGY, peakGZ, peakAccel, accelMean, accelStd, spikeCount);

  // direction for the action (verify signs against your wrist orientation)
  bool flickRight = (peakGYSigned > 0);
  bool twistCW    = (peakGZSigned > 0);

  Serial.print("gesture: "); Serial.print(g);
  Serial.print("  (peakGyro="); Serial.print(peakGyro, 0);
  Serial.print(" ratio="); Serial.print(ratio, 2);
  Serial.print(" dur="); Serial.print(durationCount);
  Serial.print(" aStd="); Serial.print(accelStd, 2); Serial.println(")");

  // app-defined custom gestures occupy the "not a built-in gesture" space:
  // checked only when the built-in classifier says NONE, and only when armed.
  if (armed && customCount > 0 && g == "NONE") {
    float feat[NUM_FEATURES] = {peakGyro, ratio, (float)durationCount,
                                peakGY, peakGZ, peakAccel, accelMean, accelStd,
                                (float)spikeCount};
    int m = matchCustom(feat);
    if (m >= 0) {
      fireAction(customGestures[m].action, customGestures[m].name);
      return;   // custom gesture fired; don't fall through
    }
  }

  act(g, flickRight, twistCW);
}

// =============================================================================
void setup() {
  Serial.begin(115200);
  Serial.setTimeout(50);
  delay(400);                        // let the MPU power rail + oscillator settle (cold-boot fix)
  i2cBusRecover(6, 7);               // free a hung bus before Wire claims the pins
  Wire.begin(6, 7);                  // ESP32-C3 SuperMini: SDA=GPIO6, SCL=GPIO7 (big ESP32 used 21,22)
  Wire.setClock(100000);            // 100 kHz: reliable on clones + dupont wiring

  bool ok = false;
  for (int attempt = 1; attempt <= 10 && !ok; attempt++) {
    ok = initMPU();                  // full reset + reconfigure = software "EN press"
    if (!ok) {
      Serial.print("# MPU init attempt "); Serial.print(attempt);
      Serial.println(" failed -- retrying (software EN)");
      i2cBusRecover(6, 7);
      delay(150);
    }
  }

  uint8_t w[1] = {0};
  readMPU(0x75, 1, w);
  Serial.print("# WHO_AM_I 0x"); Serial.println(w[0], HEX);
  if (!ok) Serial.println("# ERROR: sensor not responding -- check SDA=GPIO6, SCL=GPIO7, 3V3, GND (AD0->GND for 0x68)");
  else     Serial.println("# MPU online.");

  Serial.println("# Calibrating gyro zero -- hold the device STILL...");
  delay(300);
  calibrateGyroBias(200);

  loadConfigNVS();   // restore any app-pushed profile + custom gestures
  Serial.print("# active profile: MIN_GYRO_FLOOR="); Serial.print(MIN_GYRO_FLOOR);
  Serial.print(" RATIO_CUT="); Serial.print(RATIO_CUT);
  Serial.print("  customGestures="); Serial.println(customCount);

  bleKeyboard.begin();
  Serial.println("# LYRA ready. Pair 'LYRA' over Bluetooth. Double-flick to ARM.");
  Serial.println("# Send \"@zero\" (hold still) any time to re-zero the gyro.");
}

// =============================================================================
void loop() {
  // serial command: @zero
  while (Serial.available()) {
    String s = Serial.readStringUntil('\n'); s.trim();
    if (s.equalsIgnoreCase("@zero")) {
      Serial.println("# manual re-zero -- hold still...");
      delay(200); calibrateGyroBias(200);
    }
  }

  servicePendingFlick();

  uint8_t data[14];
  if (!readMPU(0x3B, 14, data)) { delay(10); return; }

  int16_t ax = (data[0] << 8) | data[1];
  int16_t ay = (data[2] << 8) | data[3];
  int16_t az = (data[4] << 8) | data[5];
  int16_t gx = (data[8] << 8) | data[9];
  int16_t gy = (data[10] << 8) | data[11];
  int16_t gz = (data[12] << 8) | data[13];

  float ax_g = ax / ACCEL_SCALE, ay_g = ay / ACCEL_SCALE, az_g = az / ACCEL_SCALE;
  float accelMag = sqrt(ax_g*ax_g + ay_g*ay_g + az_g*az_g);
  float gx_dps = (gx - GX0) / GYRO_SCALE;
  float gy_dps = (gy - GY0) / GYRO_SCALE;
  float gz_dps = (gz - GZ0) / GYRO_SCALE;

  // drift correction: snap the zero to the mean of each still window (clamped)
  if (!capturing) {
    bool stillAccel = fabs(accelMag - 1.0) < REST_ACCEL_BAND;
    bool stillGyro  = fabs(gx_dps) < REST_GYRO_BAND &&
                      fabs(gy_dps) < REST_GYRO_BAND &&
                      fabs(gz_dps) < REST_GYRO_BAND;
    if (stillAccel && stillGyro) {
      restSumX += gx; restSumY += gy; restSumZ += gz; restN++;
      if (restN >= REST_SAMPLES) {
        int32_t cx = (int32_t)lround((double)restSumX / restN);
        int32_t cy = (int32_t)lround((double)restSumY / restN);
        int32_t cz = (int32_t)lround((double)restSumZ / restN);
        if (abs(cx - GX0ref) <= DRIFT_CLAMP &&
            abs(cy - GY0ref) <= DRIFT_CLAMP &&
            abs(cz - GZ0ref) <= DRIFT_CLAMP) {
          GX0 = cx; GY0 = cy; GZ0 = cz;
        }
        restSumX = restSumY = restSumZ = 0; restN = 0;
      }
    } else {
      restSumX = restSumY = restSumZ = 0; restN = 0;
    }
  }

  // 1.35 g trigger starts a capture window
  if (!capturing && accelMag > TRIGGER_THRESHOLD) { capturing = true; captureIndex = 0; }
  if (capturing) {
    if (captureIndex < WINDOW) {
      accelBuf[captureIndex] = accelMag;
      gxBuf[captureIndex] = gx_dps;
      gyBuf[captureIndex] = gy_dps;
      gzBuf[captureIndex] = gz_dps;
      captureIndex++;
    } else {
      analyzeAndAct();
      capturing = false;
    }
  }
  delay(10);
}

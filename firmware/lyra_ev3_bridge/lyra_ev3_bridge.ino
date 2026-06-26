// =============================================================================
// LYRA — EV3 BRIDGE FIRMWARE   (BLE-UART gesture stream for the EV3 arm)
// =============================================================================
// Same MPU-6050 capture + HYBRID classifier as newlyra_final.ino (the validated
// daily build) — but instead of acting as a BLE-HID media keyboard, it NOTIFIES
// one gesture event per line over a Nordic-UART GATT service. A host (your Mac,
// running bridge/lyra_to_ev3.py) reads those events and drives the EV3 arm.
//
// WHY A SEPARATE BUILD: the HID build can only send key events, which a generic
// host can't cleanly read as data. This build speaks the SAME Nordic-UART
// service the LYRA app already uses (so the BLE stack is known-good on your
// hardware), just emitting gesture strings instead of CSV feature rows.
//
// BLE (Nordic-UART-style):
//   Service : 6E400001-B5A3-F393-E0A9-E50E24DCCA9E   (advertised as "LYRA-ARM")
//   TX      : 6E400003-...   (notify, device -> host, gesture events)
//
// GESTURE EVENTS (newline-terminated ASCII on TX), only sent when ARMED:
//   FLICK,R / FLICK,L     flick right / left
//   TWIST,CW / TWIST,CCW  twist clockwise / counter-clockwise
//   PINCH                 air-grab
//   CUSTOM,<name>         a matched app-defined custom gesture
//   ARMED / DISARMED      sent on every double-flick toggle (status, not motion)
//
// Double-flick ARMS/DISARMS on-device (same as the HID build) so incidental
// motion never reaches the arm. Reads the SAME NVS profile (gyroFloor/ratioCut
// + custom gestures) the calibration build writes — flash the calibration build
// + push from the app to (re)tune, then flash THIS back. Never "Erase All Flash
// Contents" (wipes the shared NVS).
// =============================================================================

#include <Wire.h>
#include <NimBLEDevice.h>
#include <Preferences.h>

#define SVC_UUID "6E400001-B5A3-F393-E0A9-E50E24DCCA9E"
#define TX_UUID  "6E400003-B5A3-F393-E0A9-E50E24DCCA9E"

NimBLECharacteristic* txChar = nullptr;
bool clientConnected = false;

#define MPU_ADDR 0x68
const float ACCEL_SCALE = 8192.0;  // +/-4g
const float GYRO_SCALE  = 16.4;    // +/-2000 dps

// ---- gyro zero-rate bias: boot-measured, then drift-corrected at rest --------
int32_t GX0 = 34, GY0 = 657, GZ0 = 152;          // seeded; overwritten at boot
const float   REST_ACCEL_BAND = 0.05;
const float   REST_GYRO_BAND  = 8.0;
const int     REST_SAMPLES    = 40;
const int32_t DRIFT_CLAMP     = 120;
int32_t  GX0ref = 34, GY0ref = 657, GZ0ref = 152;
int64_t  restSumX = 0, restSumY = 0, restSumZ = 0;
int      restN = 0;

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
Preferences prefs;
#define NVS_NS "lyracfg"
#define NUM_FEATURES 9
#define MAX_CUSTOM   4
struct GTemplate {
  char  name[16];
  char  action;            // unused here, kept for byte-identical NVS layout
  float mean[NUM_FEATURES];
  float std[NUM_FEATURES];
  float thresh;
};
GTemplate customGestures[MAX_CUSTOM];
int customCount = 0;

// ---- arm / disarm + single-vs-double-flick disambiguation --------------------
bool     armed = false;
bool     flickPending = false;
bool     pendingFlickRight = false;
uint32_t flickPendingMs = 0;
const uint32_t DOUBLE_FLICK_MS = 1400;

// ---- BLE server callbacks (NimBLE-Arduino 2.x signatures) --------------------
class ServerCB : public NimBLEServerCallbacks {
  void onConnect(NimBLEServer* s, NimBLEConnInfo& connInfo) override {
    clientConnected = true;
  }
  void onDisconnect(NimBLEServer* s, NimBLEConnInfo& connInfo, int reason) override {
    clientConnected = false;
    NimBLEDevice::startAdvertising();
  }
};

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

// ---- HYBRID classifier (identical to newlyra_final.ino) ----------------------
String stage2(float peakGyro, float ratio, int durationCount,
              float absGy, float absGz, float peakAccel,
              float accelMean, float accelStd, int spikeCount) {
  if (durationCount <= 18.5f) {
    if (accelMean <= 1.159f) {
      if (peakGyro <= 354.8f) return "NONE";
      else { if (spikeCount <= 2.5f) return "TWIST"; else return "NONE"; }
    } else {
      if (accelStd <= 0.692f) return "PINCH";
      else return "NONE";
    }
  } else {
    if (peakGyro <= 422.05f) return "NONE";
    else return "TWIST";
  }
}

String classifyHybrid(float peakGyro, float ratio, int durationCount,
                      float absGy, float absGz, float peakAccel,
                      float accelMean, float accelStd, int spikeCount) {
  if (peakGyro < MIN_GYRO_FLOOR) return "NONE";
  if (peakGyro >= FLICK_GYRO && ratio > RATIO_CUT) return "FLICK";
  return stage2(peakGyro, ratio, durationCount, absGy, absGz,
                peakAccel, accelMean, accelStd, spikeCount);
}

// ---- BLE notify helper -------------------------------------------------------
void notifyLine(const char* s) {
  Serial.print("  -> "); Serial.println(s);
  if (txChar != nullptr) {
    String out = String(s) + "\n";   // newline-delimited, matches the bridge
    txChar->setValue((uint8_t*)out.c_str(), out.length());
    txChar->notify();                // safe no-op when no host is subscribed
  }
}

// ---- app-pushed config: load from NVS + custom-gesture matcher ---------------
void loadConfigNVS() {
  prefs.begin(NVS_NS, true);
  if (prefs.getBool("hasP", false)) {
    MIN_GYRO_FLOOR = prefs.getFloat("gf", MIN_GYRO_FLOOR);
    RATIO_CUT      = prefs.getFloat("rc", RATIO_CUT);
  }
  customCount = prefs.getInt("gn", 0);
  if (customCount > MAX_CUSTOM) customCount = MAX_CUSTOM;
  for (int i = 0; i < customCount; i++) {
    char key[4]; snprintf(key, sizeof(key), "g%d", i);
    prefs.getBytes(key, &customGestures[i], sizeof(GTemplate));
  }
  prefs.end();
}

float customDistance(const GTemplate& t, const float* feat) {
  float s = 0;
  for (int j = 0; j < NUM_FEATURES; j++) {
    float sd = t.std[j] > 1e-3f ? t.std[j] : 1e-3f;
    float z = (feat[j] - t.mean[j]) / sd;
    s += z * z;
  }
  return sqrt(s / NUM_FEATURES);
}

int matchCustom(const float* feat) {
  int best = -1; float bestDist = 1e9f;
  for (int i = 0; i < customCount; i++) {
    float d = customDistance(customGestures[i], feat);
    if (d < customGestures[i].thresh && d < bestDist) { bestDist = d; best = i; }
  }
  return best;
}

// Act on a classified gesture: emit a BLE event (only when armed). Flicks are
// deferred so a double-flick can be caught (it toggles arm/disarm instead).
void act(const String &g, bool flickRight, bool twistCW) {
  if (g == "FLICK") {
    uint32_t now = millis();
    if (flickPending && (now - flickPendingMs) <= DOUBLE_FLICK_MS) {
      flickPending = false;
      armed = !armed;
      notifyLine(armed ? "ARMED" : "DISARMED");
      Serial.println(armed ? "*** ARMED ***" : "*** DISARMED ***");
    } else {
      flickPending = true;
      flickPendingMs = now;
      pendingFlickRight = flickRight;
    }
    return;
  }
  if (!armed) return;
  if (g == "PINCH") {
    notifyLine("PINCH");
  } else if (g == "TWIST") {
    notifyLine(twistCW ? "TWIST,CW" : "TWIST,CCW");
  }
}

void servicePendingFlick() {
  if (flickPending && (millis() - flickPendingMs) > DOUBLE_FLICK_MS) {
    flickPending = false;
    if (armed) notifyLine(pendingFlickRight ? "FLICK,R" : "FLICK,L");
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

  String g = classifyHybrid(peakGyro, ratio, durationCount,
                            peakGY, peakGZ, peakAccel, accelMean, accelStd, spikeCount);

  bool flickRight = (peakGYSigned > 0);
  bool twistCW    = (peakGZSigned > 0);

  Serial.print("gesture: "); Serial.print(g);
  Serial.print("  (peakGyro="); Serial.print(peakGyro, 0);
  Serial.print(" ratio="); Serial.print(ratio, 2);
  Serial.print(" dur="); Serial.print(durationCount);
  Serial.print(" aStd="); Serial.print(accelStd, 2); Serial.println(")");

  // custom gestures occupy the "not a built-in" space: only when armed + NONE
  if (armed && customCount > 0 && g == "NONE") {
    float feat[NUM_FEATURES] = {peakGyro, ratio, (float)durationCount,
                                peakGY, peakGZ, peakAccel, accelMean, accelStd,
                                (float)spikeCount};
    int m = matchCustom(feat);
    if (m >= 0) {
      String ev = String("CUSTOM,") + customGestures[m].name;
      notifyLine(ev.c_str());
      return;
    }
  }

  act(g, flickRight, twistCW);
}

// =============================================================================
void setup() {
  Serial.begin(115200);
  Serial.setTimeout(50);
  Wire.begin(21, 22);
  delay(100);
  writeMPU(0x6B, 0x00); delay(100);
  writeMPU(0x1B, 0x18); delay(100);  // gyro +/-2000 dps
  writeMPU(0x1C, 0x08); delay(100);  // accel +/-4g

  Serial.println("# Calibrating gyro zero -- hold the device STILL...");
  delay(300);
  calibrateGyroBias(200);

  uint8_t w[1];
  readMPU(0x75, 1, w);
  Serial.print("# WHO_AM_I 0x"); Serial.println(w[0], HEX);
  if (w[0] == 0x00 || w[0] == 0xFF) Serial.println("# ERROR: sensor not responding, check wiring");

  loadConfigNVS();
  Serial.print("# active profile: MIN_GYRO_FLOOR="); Serial.print(MIN_GYRO_FLOOR);
  Serial.print(" RATIO_CUT="); Serial.print(RATIO_CUT);
  Serial.print("  customGestures="); Serial.println(customCount);

  // ---- BLE (Nordic-UART, notify only) ----
  NimBLEDevice::init("LYRA-ARM");
  NimBLEDevice::setMTU(185);
  NimBLEServer* server = NimBLEDevice::createServer();
  server->setCallbacks(new ServerCB());
  NimBLEService* svc = server->createService(SVC_UUID);
  txChar = svc->createCharacteristic(TX_UUID, NIMBLE_PROPERTY::NOTIFY);
  svc->start();
  NimBLEAdvertising* adv = NimBLEDevice::getAdvertising();
  adv->addServiceUUID(SVC_UUID);
  adv->enableScanResponse(true);
  NimBLEDevice::startAdvertising();

  Serial.println("# LYRA-ARM ready. Advertising as LYRA-ARM. Run bridge/lyra_to_ev3.py.");
  Serial.println("# Double-flick to ARM, then flick/twist/pinch to drive the arm.");
}

// =============================================================================
void loop() {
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

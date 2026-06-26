// LYRA — CALIBRATION-STREAM BUILD (BLE feature stream + write-back for the app)
//
// Counterpart to the HID/datalog build. SAME validated capture + classifier
// (accel +/-4g, gyro +/-2000dps, accelStd pinch gate, all constants verbatim) --
// but instead of acting as a BLE-HID keyboard, it advertises a custom GATT
// service and NOTIFIES one CSV feature row per detected gesture window to a
// connected app, AND now accepts a WRITE channel so the app can push a
// calibrated profile + custom-gesture templates back to the device.
//
// WHY A SEPARATE BUILD: the HID build can't also carry feature data to an app
// (HID only sends key events). Running a custom GATT service alongside the
// NimBLE HID keyboard is fiddly / version-dependent, so config intake lives
// HERE: flash THIS to onboard a wearer + receive their profile/gestures (saved
// to NVS), then flash the HID build for daily use -- it reads the SAME NVS.
// NVS survives a normal re-flash; do NOT pick "Erase All Flash Contents".
//
// Streams the SAME 12-col CSV as the datalog build (also printed to Serial):
//   subject,label,peakGyro,ratio,durationCount,gySigned,gzSigned,
//   peakAccel,accelMean,accelStd,spikeCount,classified
//
// BLE (Nordic-UART-style):
//   Service : 6E400001-B5A3-F393-E0A9-E50E24DCCA9E   (advertised as "LYRA-CAL")
//   TX      : 6E400003-...   (notify, device -> app, feature rows)
//   RX      : 6E400002-...   (write,  app -> device, config write-back)
//
// WRITE-BACK PROTOCOL (newline-terminated ASCII lines on RX):
//   P,<gyroFloor>,<ratioCut>,<pinchGate>            set calibration profile
//   G,<name>,<action>,<m0..m8>,<s0..s8>,<thresh>    add a custom-gesture template
//   C                                               clear all custom gestures
// <action> is one char: P play/pause  N next  B prev  U vol+  D vol-  M mute
// Everything received is persisted to NVS (namespace "lyracfg") and applied.
//
// LIBRARY VERSION: updated for NimBLE-Arduino 2.x (tested on 2.5). The server
// and characteristic callbacks now use the 2.x signatures (an extra
// NimBLEConnInfo& argument) and are marked `override`, so if the signature ever
// changes again the compiler errors instead of silently not calling them --
// which is exactly the bug that made notify() never fire on 2.x.
//
// GYRO BIAS (UPDATED): this build now has the same boot-time auto-cal + rest
// re-zero + "@zero" command as the datalog/HID builds (the Day-8 fix). Previously
// it carried only V1's hardcoded bias, so the STREAMED features that drive the
// app's calibration math were built on a stale/wrong zero -- meaning a calibration
// session could bake a correction on top of an already-wrong baseline. With the
// fix, the streamed values are referenced to a fresh, drift-corrected bias.

#include <Wire.h>
#include <NimBLEDevice.h>
#include <Preferences.h>

#define SVC_UUID "6E400001-B5A3-F393-E0A9-E50E24DCCA9E"
#define TX_UUID  "6E400003-B5A3-F393-E0A9-E50E24DCCA9E"
#define RX_UUID  "6E400002-B5A3-F393-E0A9-E50E24DCCA9E"   // app -> device

NimBLECharacteristic* txChar = nullptr;
NimBLECharacteristic* rxChar = nullptr;
bool clientConnected = false;

Preferences prefs;
#define NVS_NS "lyracfg"     // MUST match the HID build's namespace

// ---- validated config (verbatim from the datalog build) ----
#define MPU_ADDR 0x68
const float ACCEL_SCALE = 8192.0;  // +/-4g (matched to register 0x1C = 0x08)
const float GYRO_SCALE = 16.4;     // +/-2000dps
// Gyro zero-rate bias. Ported from newlyra_final.ino / lyra_collect_serialnew.ino
// (the validated Day-8 fix): these were `const` hardcoded here, which left the
// STREAMED calibration features built on a stale/wrong baseline. Now mutable so
// they're boot-measured and drift-corrected at rest -- so calibration sessions
// run on this build are trustworthy, not baking a correction on a wrong zero.
int32_t GX0 = 34, GY0 = 657, GZ0 = 152;          // seeded; overwritten at boot
const float   REST_ACCEL_BAND = 0.05;            // |accelMag-1g| < this == still
const float   REST_GYRO_BAND  = 8.0;             // every axis < this dps == still
const int     REST_SAMPLES    = 40;              // ~0.4 s still -> consider re-zero
const int32_t DRIFT_CLAMP     = 120;             // re-zero may move <= ~7 dps from trusted
int32_t  GX0ref = 34, GY0ref = 657, GZ0ref = 152;
int64_t  restSumX = 0, restSumY = 0, restSumZ = 0;
int      restN = 0;

const int WINDOW = 60;
float accelBuf[WINDOW], gxBuf[WINDOW], gyBuf[WINDOW], gzBuf[WINDOW];
bool capturing = false;
int captureIndex = 0;
const float TRIGGER_THRESHOLD = 1.35;
const float PINCH_TWIST_BOUNDARY = 700.0;  // FIXED (project decision)

// ---- runtime profile (was const; now writable via the RX channel + NVS) ----
float gyroFloor   = 220.0;   // MIN_GYRO_FLOOR
float ratioCut    = 1.2;     // flick/twist split
float pinchGate   = 0.40;    // MIN_PINCH_ACCEL_STD (provisional)

// ---- custom-gesture templates (received from the app, stored in NVS) -------
#define NUM_FEATURES 9
#define MAX_CUSTOM   4
// Layout MUST be identical in the HID build (shared NVS blob).
struct GTemplate {
  char  name[16];
  char  action;            // 'P' 'N' 'B' 'U' 'D' 'M'
  float mean[NUM_FEATURES];
  float std[NUM_FEATURES];
  float thresh;            // RMS z-score match threshold
};
GTemplate customGestures[MAX_CUSTOM];
int customCount = 0;

String currentLabel = "unlabeled";
String currentSubject = "me";

// ---- BLE server callbacks (NimBLE-Arduino 2.x signatures) ----
// 2.x adds a NimBLEConnInfo& to onConnect, and (NimBLEConnInfo&, int reason) to
// onDisconnect. `override` makes the compiler verify these match the library.
class ServerCB : public NimBLEServerCallbacks {
  void onConnect(NimBLEServer* s, NimBLEConnInfo& connInfo) override {
    clientConnected = true;
  }
  void onDisconnect(NimBLEServer* s, NimBLEConnInfo& connInfo, int reason) override {
    clientConnected = false;
    NimBLEDevice::startAdvertising();  // 2.x no longer auto-restarts on disconnect
  }
};

// ---- NVS persistence --------------------------------------------------------
void saveProfileNVS() {
  prefs.begin(NVS_NS, false);
  prefs.putFloat("gf", gyroFloor);
  prefs.putFloat("rc", ratioCut);
  prefs.putFloat("ps", pinchGate);
  prefs.putBool("hasP", true);
  prefs.end();
}

void saveTemplatesNVS() {
  prefs.begin(NVS_NS, false);
  prefs.putInt("gn", customCount);
  for (int i = 0; i < customCount; i++) {
    char key[4]; snprintf(key, sizeof(key), "g%d", i);
    prefs.putBytes(key, &customGestures[i], sizeof(GTemplate));
  }
  prefs.end();
}

void loadConfigNVS() {
  prefs.begin(NVS_NS, true);   // read-only
  if (prefs.getBool("hasP", false)) {
    gyroFloor = prefs.getFloat("gf", gyroFloor);
    ratioCut  = prefs.getFloat("rc", ratioCut);
    pinchGate = prefs.getFloat("ps", pinchGate);
  }
  customCount = prefs.getInt("gn", 0);
  if (customCount > MAX_CUSTOM) customCount = MAX_CUSTOM;
  for (int i = 0; i < customCount; i++) {
    char key[4]; snprintf(key, sizeof(key), "g%d", i);
    prefs.getBytes(key, &customGestures[i], sizeof(GTemplate));
  }
  prefs.end();
}

// ---- write-back parsing -----------------------------------------------------
int splitCsv(const String& s, String* out, int maxTok) {
  int n = 0, start = 0;
  for (int i = 0; i <= s.length() && n < maxTok; i++) {
    if (i == s.length() || s.charAt(i) == ',') {
      out[n++] = s.substring(start, i);
      start = i + 1;
    }
  }
  return n;
}

void handleConfigLine(String line) {
  line.trim();
  if (line.length() == 0) return;
  String tok[24];
  int n = splitCsv(line, tok, 24);
  char cmd = tok[0].length() ? tok[0].charAt(0) : '?';

  if (cmd == 'P' && n >= 4) {
    gyroFloor = tok[1].toFloat();
    ratioCut  = tok[2].toFloat();
    pinchGate = tok[3].toFloat();
    saveProfileNVS();
    Serial.print("# got profile: gyroFloor="); Serial.print(gyroFloor);
    Serial.print(" ratioCut="); Serial.print(ratioCut);
    Serial.print(" pinchGate="); Serial.println(pinchGate);
  } else if (cmd == 'G' && n >= 22) {
    if (customCount >= MAX_CUSTOM) {
      Serial.println("# custom-gesture store full -- send 'C' to clear");
      return;
    }
    GTemplate t;
    memset(&t, 0, sizeof(t));
    tok[1].toCharArray(t.name, sizeof(t.name));
    t.action = tok[2].length() ? tok[2].charAt(0) : 'P';
    for (int j = 0; j < NUM_FEATURES; j++) t.mean[j] = tok[3 + j].toFloat();
    for (int j = 0; j < NUM_FEATURES; j++) t.std[j]  = tok[12 + j].toFloat();
    t.thresh = tok[21].toFloat();
    customGestures[customCount++] = t;
    saveTemplatesNVS();
    Serial.print("# stored gesture: "); Serial.print(t.name);
    Serial.print(" action="); Serial.print(t.action);
    Serial.print(" ("); Serial.print(customCount); Serial.println(" total)");
  } else if (cmd == 'C') {
    customCount = 0;
    saveTemplatesNVS();
    Serial.println("# cleared custom gestures");
  } else {
    Serial.print("# unrecognized config line: "); Serial.println(line);
  }
}

// ---- RX characteristic callback (NimBLE 2.x: adds NimBLEConnInfo&) ----
class RxCB : public NimBLECharacteristicCallbacks {
  void onWrite(NimBLECharacteristic* c, NimBLEConnInfo& connInfo) override {
    // App may send several lines in one write; split on '\n'.
    String buf = String(c->getValue().c_str());
    int start = 0;
    for (int i = 0; i <= buf.length(); i++) {
      if (i == buf.length() || buf.charAt(i) == '\n') {
        handleConfigLine(buf.substring(start, i));
        start = i + 1;
      }
    }
  }
};

void writeMPU(byte reg, byte data) {
  Wire.beginTransmission(MPU_ADDR);
  Wire.write(reg);
  Wire.write(data);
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

int countAboveFloor(float *gxBuf, float *gyBuf, float *gzBuf, int len, float floor) {
  int count = 0;
  for (int i = 0; i < len; i++) {
    float g = max(fabs(gxBuf[i]), max(fabs(gyBuf[i]), fabs(gzBuf[i])));
    if (g > floor) count++;
  }
  return count;
}

int countAccelSpikes(float *buf, int len, float threshold) {
  int bursts = 0;
  bool above = false;
  for (int i = 0; i < len; i++) {
    bool nowAbove = buf[i] > threshold;
    if (nowAbove && !above) bursts++;
    above = nowAbove;
  }
  return bursts;
}

String classifyFastGesture(float peakGX, float peakGY, float peakGZ, float accelStd) {
  float peakGyro = max(peakGX, max(peakGY, peakGZ));
  if (peakGyro < gyroFloor) return "NONE";

  float sorted[3] = {peakGX, peakGY, peakGZ};
  for (int i = 0; i < 3; i++)
    for (int j = i + 1; j < 3; j++)
      if (sorted[j] > sorted[i]) { float t = sorted[i]; sorted[i] = sorted[j]; sorted[j] = t; }
  float ratio = sorted[0] / (sorted[1] + sorted[2] + 0.001);

  if (peakGyro < PINCH_TWIST_BOUNDARY) {
    if (accelStd < pinchGate) return "NONE";
    return "PINCH";
  }
  else if (ratio > ratioCut) return "FLICK";
  else return "TWIST";
}

void streamRow(const String& row) {
  // NOT gated on clientConnected anymore: notify() is a safe no-op when no one
  // is subscribed, so the gesture stream can never be held hostage by a
  // connect-callback that didn't fire (the 2.x signature bug).
  if (txChar != nullptr) {
    String out = row + "\n";                         // newline-delimited for the app
    txChar->setValue((uint8_t*)out.c_str(), out.length());
    txChar->notify();
  }
}

// Average raw gyro while still to (re)establish the trusted zero. Used at boot
// and by the "@zero" serial command. (Day-8 fix, ported from the HID/datalog builds.)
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

void setup() {
  Serial.begin(115200);
  Serial.setTimeout(50);
  Wire.begin(21, 22);
  delay(100);
  writeMPU(0x6B, 0x00); delay(100);
  writeMPU(0x1B, 0x18); delay(100); // gyro range +/-2000dps
  writeMPU(0x1C, 0x08); delay(100); // accel range +/-4g

  Serial.println("# Calibrating gyro zero -- hold the device STILL...");
  delay(300);
  calibrateGyroBias(200);

  uint8_t whoAmI[1];
  readMPU(0x75, 1, whoAmI);
  Serial.print("# WHO_AM_I raw: 0x"); Serial.println(whoAmI[0], HEX);
  // Genuine MPU-6050 reports 0x68; many clones report 0x70 / 0x72 / 0x98 and
  // work fine. Only 0x00 or 0xFF means "nothing answering on the bus".
  if (whoAmI[0] == 0x00 || whoAmI[0] == 0xFF)
    Serial.println("# WARNING: no IMU response -- check SDA=21 / SCL=22 / 3V3 / GND");

  loadConfigNVS();   // restore any previously-pushed profile + custom gestures

  // ---- BLE ----
  NimBLEDevice::init("LYRA-CAL");
  NimBLEDevice::setMTU(185);                    // so a full CSV line fits one notify
  NimBLEServer* server = NimBLEDevice::createServer();
  server->setCallbacks(new ServerCB());
  NimBLEService* svc = server->createService(SVC_UUID);
  txChar = svc->createCharacteristic(TX_UUID, NIMBLE_PROPERTY::NOTIFY);
  rxChar = svc->createCharacteristic(
      RX_UUID, NIMBLE_PROPERTY::WRITE | NIMBLE_PROPERTY::WRITE_NR);
  rxChar->setCallbacks(new RxCB());
  svc->start();
  NimBLEAdvertising* adv = NimBLEDevice::getAdvertising();
  adv->addServiceUUID(SVC_UUID);
  adv->enableScanResponse(true);
  NimBLEDevice::startAdvertising();

  Serial.println("subject,label,peakGyro,ratio,durationCount,gySigned,gzSigned,peakAccel,accelMean,accelStd,spikeCount,classified");
  Serial.println("# CALIBRATION-STREAM READY. Advertising as LYRA-CAL. Connect from the app.");
  Serial.print("# active profile: gyroFloor="); Serial.print(gyroFloor);
  Serial.print(" ratioCut="); Serial.print(ratioCut);
  Serial.print(" pinchGate="); Serial.print(pinchGate);
  Serial.print("  customGestures="); Serial.println(customCount);
  Serial.println("# (Serial \"@name\" / label controls still work, same as the datalog build.)");
}

void analyzeAndStream() {
  float peakGX = 0, peakGY = 0, peakGZ = 0;
  float peakGZSigned = 0, peakGYSigned = 0;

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
  for (int i = 0; i < WINDOW; i++) {
    if (accelBuf[i] > peakAccel) peakAccel = accelBuf[i];
    accelSum += accelBuf[i];
  }
  float accelMean = accelSum / WINDOW;
  float accelVar = 0;
  for (int i = 0; i < WINDOW; i++) { float d = accelBuf[i] - accelMean; accelVar += d * d; }
  float accelStd = sqrt(accelVar / WINDOW);
  int spikeCount = countAccelSpikes(accelBuf, WINDOW, TRIGGER_THRESHOLD);
  int durationCount = countAboveFloor(gxBuf, gyBuf, gzBuf, WINDOW, gyroFloor);

  String gesture = classifyFastGesture(peakGX, peakGY, peakGZ, accelStd);

  String row = currentSubject + "," + currentLabel + "," +
    String(peakGyro, 1) + "," + String(ratio, 3) + "," + String(durationCount) + "," +
    String(peakGYSigned, 1) + "," + String(peakGZSigned, 1) + "," +
    String(peakAccel, 3) + "," + String(accelMean, 3) + "," + String(accelStd, 3) + "," +
    String(spikeCount) + "," + gesture;

  Serial.println(row);   // same serial CSV as datalog (verify stream == serial)
  streamRow(row);        // and notify it to the app
  // NOTE: no media actions / arm-disarm in this mode -- streaming only.
}

void loop() {
  // serial @subject / label controls (same as the datalog build)
  while (Serial.available()) {
    String s = Serial.readStringUntil('\n');
    s.trim();
    if (s.length() > 0) {
      if (s.equalsIgnoreCase("@zero")) {           // manual re-zero (checked BEFORE
        Serial.println("# manual re-zero -- hold still...");  // the @subject branch,
        delay(200); calibrateGyroBias(200);        // which would otherwise eat it)
      } else if (s.charAt(0) == '@') {
        currentSubject = s.substring(1);
        Serial.print("# subject set: "); Serial.println(currentSubject);
      } else {
        currentLabel = s;
        Serial.print("# label set: "); Serial.println(currentLabel);
      }
    }
  }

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

  // drift correction: snap the zero to the mean of each still window (clamped).
  // Same tuned constants as the HID/datalog builds -- keeps the STREAMED features
  // referenced to a fresh bias so calibration math isn't built on drift.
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

  if (!capturing && accelMag > TRIGGER_THRESHOLD) {
    capturing = true;
    captureIndex = 0;
  }

  if (capturing) {
    if (captureIndex < WINDOW) {
      accelBuf[captureIndex] = accelMag;
      gxBuf[captureIndex] = gx_dps;
      gyBuf[captureIndex] = gy_dps;
      gzBuf[captureIndex] = gz_dps;
      captureIndex++;
    } else {
      analyzeAndStream();
      capturing = false;
    }
  }

  delay(10);
}

// LYRA — SERIAL COLLECTION BUILD (no BLE)
//
// Same validated capture + classifier as the datalog build (accel +/-4g, accelStd
// pinch gate, identical constants), but with ALL BLE/HID removed. For calibration
// collection you only need the serial CSV -- BLE is dead weight here and the most
// likely cause of the "stops after ~N reps" hang: a brownout/current spike when a
// host connects to the keyboard, a crash that drops the USB-CDC port, or two close
// flicks accidentally arming it and firing media keys. Stripping it makes the
// collection sketch as boring and stable as possible. It cannot change the data.
//
// Prints the same 12-col CSV that calibrate.py reads. Serial controls:
//   "@name"  -> set the wearer (defaults to "me")
//   "@zero"  -> force an immediate gyro re-zero (hold still, then send it)
//   FLICK / TWIST / PINCH / GARBAGE  -> ground-truth label for the next reps
//
// DRIFT CORRECTION: the gyro zero is measured at boot (hold still ~1s) and then
// re-zeroed automatically every time the wrist is held still ~0.4s -- it SNAPS
// to the resting mean, so it keeps up even during brisk back-to-back reps. This
// kills the "readings inflate after some runtime" problem (a stale bias lets the
// baseline creep up into peakGyro / durationCount). It is a rest-triggered bias
// re-measure (ZUPT-style), NOT a Kalman filter: no state matrices, no tuning.
// If you ever see values creeping mid-session, pause, hold still, send "@zero".

#include <Wire.h>

#define MPU_ADDR 0x68
const float ACCEL_SCALE = 8192.0;  // +/-4g
const float GYRO_SCALE = 16.4;     // +/-2000dps

// Gyro zero-rate bias. NO LONGER const: measured at boot and then slowly
// re-estimated whenever the wrist is held still, so the "zero" tracks the
// sensor's thermal/runtime drift instead of going stale. Seeded with the old
// hand-measured values as a fallback in case boot cal is skipped.
int32_t GX0 = 34, GY0 = 657, GZ0 = 152;

// --- rest-detection drift correction (ZUPT-style) ---
// At rest the true angular rate is ~0, so the raw gyro reading IS the current
// bias. Once the wrist holds still for REST_SAMPLES we SNAP the stored bias to
// the mean of that still window -- a decisive re-zero, not a slow crawl, so it
// keeps up during brisk collection. It re-snaps every still window.
//
// Two guards so it only tracks real thermal drift, never bakes in slow motion:
//   - REST_GYRO_BAND is tight (a few dps): a slowly rotating wrist no longer
//     counts as "still", so its rate can't be mistaken for bias.
//   - DRIFT_CLAMP: a candidate zero more than this far from the last TRUSTED
//     zero (boot cal or an "@zero") is rejected as motion, not applied.
// If it's ever unsure it simply keeps the trusted zero -- the safe failure.
const float REST_ACCEL_BAND = 0.05;  // |accelMag - 1g| under this == not translating
const float REST_GYRO_BAND  = 8.0;   // every axis' corrected rate under this (dps) == truly still
const int   REST_SAMPLES    = 40;    // ~0.4s of continuous stillness -> consider a re-zero
const int32_t DRIFT_CLAMP   = 120;   // max raw LSB (~7 dps) a re-zero may move from the trusted zero
int32_t  GX0ref = 34, GY0ref = 657, GZ0ref = 152;  // last trusted zero (boot cal / @zero)
int64_t  restSumX = 0, restSumY = 0, restSumZ = 0;  // raw gyro sums while still
int      restN = 0;
uint32_t lastBiasReport = 0;

const int WINDOW = 60;
float accelBuf[WINDOW], gxBuf[WINDOW], gyBuf[WINDOW], gzBuf[WINDOW];
bool capturing = false;
int captureIndex = 0;
const float TRIGGER_THRESHOLD = 1.35;
const float MIN_GYRO_FLOOR = 220;
const float MIN_PINCH_ACCEL_STD = 0.40;  // provisional; affects the classified column only

String currentLabel = "unlabeled";
String currentSubject = "me";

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

// Average raw gyro for `samples` reads to seed the bias at boot. Assumes the
// device is sitting still; warns (but still uses the result) if it saw motion.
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
  GX0ref = GX0; GY0ref = GY0; GZ0ref = GZ0;   // this is now the trusted zero
  restSumX = restSumY = restSumZ = 0; restN = 0;  // discard any in-flight rest window
  Serial.print("# boot gyro bias: GX0="); Serial.print(GX0);
  Serial.print(" GY0="); Serial.print(GY0);
  Serial.print(" GZ0="); Serial.println(GZ0);
  int spread = max((int)(mxx - mnx), max((int)(mxy - mny), (int)(mxz - mnz)));
  if (spread > 400)  // ~24 dps of wobble across the window
    Serial.println("# WARNING: motion during boot cal -- hold still & reset for a clean zero");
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
  calibrateGyroBias(200);   // ~0.8s of samples

  uint8_t whoAmI[1];
  readMPU(0x75, 1, whoAmI);
  Serial.print("# WHO_AM_I raw: 0x"); Serial.println(whoAmI[0], HEX);
  // 0x68 = genuine MPU-6050. 0x70/0x71/0x72/0x73/0x75/0x98 = common
  // MPU6500/MPU9250-class parts sold as "MPU6050" -- register- and scale-
  // compatible for the accel/gyro reads + ranges this sketch uses, so fine.
  // 0x00 or 0xFF means the I2C read itself failed (a real wiring/power issue).
  uint8_t w = whoAmI[0];
  if (w == 0x00 || w == 0xFF)
    Serial.println("# ERROR: no/garbled WHO_AM_I -- sensor not responding, check wiring/power");
  else if (w == 0x68)
    Serial.println("# genuine MPU-6050 detected");
  else
    Serial.println("# compatible clone (MPU6500/9250-class) -- registers & scales match, OK to use");
  Serial.print("# free heap at boot: "); Serial.println(ESP.getFreeHeap());

  Serial.println("subject,label,peakGyro,ratio,durationCount,gySigned,gzSigned,peakAccel,accelMean,accelStd,spikeCount,classified");
  Serial.println("# READY (serial-only, no BLE). Type \"@name\", then FLICK/TWIST/PINCH/GARBAGE + Enter before each rep.");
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
  if (peakGyro < MIN_GYRO_FLOOR) return "NONE";
  float sorted[3] = {peakGX, peakGY, peakGZ};
  for (int i = 0; i < 3; i++)
    for (int j = i + 1; j < 3; j++)
      if (sorted[j] > sorted[i]) { float t = sorted[i]; sorted[i] = sorted[j]; sorted[j] = t; }
  float ratio = sorted[0] / (sorted[1] + sorted[2] + 0.001);
  if (peakGyro < 700) {
    if (accelStd < MIN_PINCH_ACCEL_STD) return "NONE";
    return "PINCH";
  } else if (ratio > 1.2) return "FLICK";
  else return "TWIST";
}

void analyzeAndPrint() {
  float peakGX = 0, peakGY = 0, peakGZ = 0, peakGZSigned = 0, peakGYSigned = 0;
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
  int durationCount = countAboveFloor(gxBuf, gyBuf, gzBuf, WINDOW, MIN_GYRO_FLOOR);

  String gesture = classifyFastGesture(peakGX, peakGY, peakGZ, accelStd);

  Serial.print(currentSubject);  Serial.print(",");
  Serial.print(currentLabel);    Serial.print(",");
  Serial.print(peakGyro, 1);     Serial.print(",");
  Serial.print(ratio, 3);        Serial.print(",");
  Serial.print(durationCount);   Serial.print(",");
  Serial.print(peakGYSigned, 1); Serial.print(",");
  Serial.print(peakGZSigned, 1); Serial.print(",");
  Serial.print(peakAccel, 3);    Serial.print(",");
  Serial.print(accelMean, 3);    Serial.print(",");
  Serial.print(accelStd, 3);     Serial.print(",");
  Serial.print(spikeCount);      Serial.print(",");
  Serial.println(gesture);
}

void loop() {
  while (Serial.available()) {
    String s = Serial.readStringUntil('\n');
    s.trim();
    if (s.length() > 0) {
      if (s.charAt(0) == '@') {
        if (s.equalsIgnoreCase("@zero")) {
          Serial.println("# manual re-zero -- hold the device STILL...");
          delay(200);
          calibrateGyroBias(200);
        } else {
          currentSubject = s.substring(1);
          Serial.print("# subject set: "); Serial.println(currentSubject);
        }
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

  // --- drift correction: snap the gyro zero to the mean of each still window ---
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
        // Apply only if the candidate stays near the trusted zero. A window that
        // drifted further than DRIFT_CLAMP is slow motion sneaking through, not
        // thermal drift -- reject it and keep the good zero.
        if (abs(cx - GX0ref) <= DRIFT_CLAMP &&
            abs(cy - GY0ref) <= DRIFT_CLAMP &&
            abs(cz - GZ0ref) <= DRIFT_CLAMP) {
          GX0 = cx; GY0 = cy; GZ0 = cz;
          if (millis() - lastBiasReport > 5000) {   // throttle the log to every 5s
            Serial.print("# auto re-zero: GX0="); Serial.print(GX0);
            Serial.print(" GY0="); Serial.print(GY0);
            Serial.print(" GZ0="); Serial.println(GZ0);
            lastBiasReport = millis();
          }
        }
        restSumX = restSumY = restSumZ = 0; restN = 0;  // start a fresh window either way
      }
    } else {
      restSumX = restSumY = restSumZ = 0; restN = 0;  // any motion resets the window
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
      analyzeAndPrint();
      capturing = false;
    }
  }
  delay(10);
}

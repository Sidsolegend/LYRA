#include <Wire.h>

#define MPU_ADDR 0x68
const float ACCEL_SCALE = 16384.0;  // LSB per 1g, default ±2g range
const float GYRO_SCALE = 16.4;      // LSB per deg/s, ±2000dps range (fixes flick clipping)

// gyro bias from calibration (accel is NOT bias-corrected — gravity must stay in)
const int32_t GX0 = 34;
const int32_t GY0 = 657;
const int32_t GZ0 = 152;

// ---- Fast-gesture capture settings ----
const int WINDOW = 60;
float accelBuf[WINDOW];
float gxBuf[WINDOW], gyBuf[WINDOW], gzBuf[WINDOW];
bool capturing = false;
int captureIndex = 0;
const float TRIGGER_THRESHOLD = 1.15; // g, above rest-band ceiling (~1.04)

// ---- Wake-gesture settings ----
enum DominantAxis { NONE, AY_DOM, AZ_DOM };
DominantAxis currentDom = NONE;
DominantAxis lastStableDom = NONE;
unsigned long domStartTime = 0;
const float DOM_THRESHOLD = 0.6;       // g — axis must exceed this to count as "dominant"
const unsigned long SUSTAIN_MS = 1200; // how long the new orientation must hold before firing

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

void setup() {
  Serial.begin(115200);
  Wire.begin(21, 22);
  delay(100);
  writeMPU(0x6B, 0x00); // wake sensor
  delay(100);
  writeMPU(0x1B, 0x18); // gyro range ±2000dps
  delay(100);

  uint8_t whoAmI[1];
  readMPU(0x75, 1, whoAmI);
  if (whoAmI[0] != 0x68) Serial.println("WARNING: unexpected WHO_AM_I — check wiring");

  Serial.println("READY - do a gesture");
}

// ---- Classifier: built from real multi-session data ----
// Pinch < ~700 peak gyro magnitude (consistently lowest-intensity gesture)
// Flick: ratio > ~1.2 (concentrated in one axis)
// Twist: everything else above the pinch floor (spread across axes)
String classifyFastGesture(float peakGX, float peakGY, float peakGZ) {
  float peakGyro = max(peakGX, max(peakGY, peakGZ));

  float sorted[3] = {peakGX, peakGY, peakGZ};
  for (int i = 0; i < 3; i++)
    for (int j = i + 1; j < 3; j++)
      if (sorted[j] > sorted[i]) { float t = sorted[i]; sorted[i] = sorted[j]; sorted[j] = t; }
  float ratio = sorted[0] / (sorted[1] + sorted[2] + 0.001);

  if (peakGyro < 700) return "PINCH";
  else if (ratio > 1.2) return "FLICK";
  else return "TWIST";
}

void analyzeAndPrintFastGesture() {
  float peakAccel = 0;
  int durationAboveThresh = 0;
  float peakGX = 0, peakGY = 0, peakGZ = 0;

  for (int i = 0; i < WINDOW; i++) {
    if (accelBuf[i] > peakAccel) peakAccel = accelBuf[i];
    if (accelBuf[i] > TRIGGER_THRESHOLD) durationAboveThresh++;
    if (fabs(gxBuf[i]) > peakGX) peakGX = fabs(gxBuf[i]);
    if (fabs(gyBuf[i]) > peakGY) peakGY = fabs(gyBuf[i]);
    if (fabs(gzBuf[i]) > peakGZ) peakGZ = fabs(gzBuf[i]);
  }

  String gesture = classifyFastGesture(peakGX, peakGY, peakGZ);

  Serial.println("--- GESTURE CAPTURED ---");
  Serial.print("PeakAccelMag: "); Serial.println(peakAccel, 3);
  Serial.print("DurationAboveThresh_ms: "); Serial.println(durationAboveThresh * 10);
  Serial.print("PeakGX: "); Serial.println(peakGX, 1);
  Serial.print("PeakGY: "); Serial.println(peakGY, 1);
  Serial.print("PeakGZ: "); Serial.println(peakGZ, 1);
  Serial.print("CLASSIFIED AS: "); Serial.println(gesture);
  Serial.println("------------------------");
  Serial.println("READY - do next gesture");
}

// ---- Wake detection: watches for sustained AY/AZ dominance swap ----
void updateWakeDetection(float ay_g, float az_g) {
  DominantAxis instant = NONE;
  if (fabs(ay_g) > DOM_THRESHOLD && fabs(ay_g) > fabs(az_g)) instant = AY_DOM;
  else if (fabs(az_g) > DOM_THRESHOLD && fabs(az_g) > fabs(ay_g)) instant = AZ_DOM;

  if (instant != currentDom) {
    currentDom = instant;
    domStartTime = millis();
  } else if (currentDom != NONE && currentDom != lastStableDom) {
    if (millis() - domStartTime > SUSTAIN_MS) {
      Serial.println("CLASSIFIED AS: WAKE");
      lastStableDom = currentDom;
    }
  }
}

void loop() {
  uint8_t data[14];
  bool ok = readMPU(0x3B, 14, data);
  if (!ok) { delay(10); return; }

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

  // wake detection runs continuously, independent of fast-gesture capture
  updateWakeDetection(ay_g, az_g);

  // fast-gesture trigger/capture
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
      analyzeAndPrintFastGesture();
      capturing = false;
    }
  }

  delay(10);
}
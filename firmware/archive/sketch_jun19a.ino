#include <Wire.h>

#define MPU_ADDR 0x68
const float ACCEL_SCALE = 16384.0;
const float GYRO_SCALE = 16.4; // ±2000dps

const int32_t GX0 = 34;
const int32_t GY0 = 657;
const int32_t GZ0 = 152;

const int WINDOW = 60; // ~600ms capture at 10ms/sample
float accelBuf[WINDOW];
float gxBuf[WINDOW], gyBuf[WINDOW], gzBuf[WINDOW];

bool capturing = false;
int captureIndex = 0;
const float TRIGGER_THRESHOLD = 1.15; // g, above your rest-band ceiling (~1.04)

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
  writeMPU(0x6B, 0x00); // wake
  delay(100);
  writeMPU(0x1B, 0x18); // gyro range ±2000dps
  delay(100);
  Serial.println("READY - do a gesture");
}

void analyzeAndPrint() {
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

  float sorted[3] = {peakGX, peakGY, peakGZ};
  for (int i = 0; i < 3; i++)
    for (int j = i + 1; j < 3; j++)
      if (sorted[j] > sorted[i]) { float t = sorted[i]; sorted[i] = sorted[j]; sorted[j] = t; }

  float ratio = sorted[0] / (sorted[1] + sorted[2] + 0.001);

  Serial.println("--- GESTURE CAPTURED ---");
  Serial.print("PeakAccelMag: "); Serial.println(peakAccel, 3);
  Serial.print("DurationAboveThresh_ms: "); Serial.println(durationAboveThresh * 10);
  Serial.print("PeakGX: "); Serial.println(peakGX, 1);
  Serial.print("PeakGY: "); Serial.println(peakGY, 1);
  Serial.print("PeakGZ: "); Serial.println(peakGZ, 1);
  Serial.print("GyroRatio: "); Serial.println(ratio, 2);
  Serial.println("------------------------");
  Serial.println("READY - do next gesture");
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
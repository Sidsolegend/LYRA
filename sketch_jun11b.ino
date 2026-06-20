#include <Wire.h>

#define MPU_ADDR 0x68
const float ACCEL_SCALE = 16384.0; // LSB per 1g at default ±2g range
const float GYRO_SCALE  = 32.8;   // LSB per deg/s at default ±250 dps range

// gyro bias from your calibration step — DO NOT touch accel the same way (see earlier note)
const int32_t GX0 = 34;
const int32_t GY0 = 657;
const int32_t GZ0 = 152;

unsigned long lastLoopTime = 0;
int sampleCount = 0;
bool timingChecked = false;

void writeMPU(byte reg, byte data) {
  Wire.beginTransmission(MPU_ADDR);
  Wire.write(reg);
  Wire.write(data);
  Wire.endTransmission(true);
}

bool readMPU(byte reg, uint8_t count, uint8_t *buf) {
  Wire.beginTransmission(MPU_ADDR);
  Wire.write(reg);
  if (Wire.endTransmission(false) != 0) return false; // I2C error
  Wire.requestFrom(MPU_ADDR, count);

  for (int i = 0; i < count; i++) {
    if (Wire.available()) {
      buf[i] = Wire.read();
    } else {
      return false; // didn't get expected bytes
    }
  }
  return true;
}

void setup() {
  Serial.begin(115200);
  Wire.begin(21, 22);
  delay(100);

  writeMPU(0x6B, 0x00); // wake sensor
  delay(100);
  writeMPU(0x1B, 0x10); // set gyro full-scale range to ±1000 dps (was default ±250)

  // quick connection check before we trust any data
  uint8_t whoAmI[1];
  readMPU(0x75, 1, whoAmI);
  if (whoAmI[0] != 0x68) {
    Serial.println("WARNING: unexpected WHO_AM_I response — check wiring");
  }

  lastLoopTime = micros();
}

void loop() {
  uint8_t data[14];
  bool ok = readMPU(0x3B, 14, data);

  if (!ok) {
    Serial.println("I2C READ ERROR — skipping sample");
    delay(10);
    return;
  }

  int16_t ax = (data[0] << 8) | data[1];
  int16_t ay = (data[2] << 8) | data[3];
  int16_t az = (data[4] << 8) | data[5];
  int16_t gx = (data[8] << 8) | data[9];
  int16_t gy = (data[10] << 8) | data[11];
  int16_t gz = (data[12] << 8) | data[13];

  // accel: raw -> g's. NOT bias-corrected (gravity stays in, by design)
  float ax_g = ax / ACCEL_SCALE;
  float ay_g = ay / ACCEL_SCALE;
  float az_g = az / ACCEL_SCALE;
  float accelMag = sqrt(ax_g*ax_g + ay_g*ay_g + az_g*az_g);

  // gyro: bias-corrected -> deg/s
  float gx_dps = (gx - GX0) / GYRO_SCALE;
  float gy_dps = (gy - GY0) / GYRO_SCALE;
  float gz_dps = (gz - GZ0) / GYRO_SCALE;
  float gyroMag = sqrt(gx_dps*gx_dps + gy_dps*gy_dps + gz_dps*gz_dps);

  // print all axes + both magnitudes — Serial Plotter will draw each as its own line
  Serial.print("AX:"); Serial.print(ax_g, 3);
  Serial.print(",AY:"); Serial.print(ay_g, 3);
  Serial.print(",AZ:"); Serial.print(az_g, 3);
  Serial.print(",AccelMag:"); Serial.print(accelMag, 3);
  Serial.print(",GX:"); Serial.print(gx_dps / 100.0, 3); // scaled down to share plot range
  Serial.print(",GY:"); Serial.print(gy_dps / 100.0, 3);
  Serial.print(",GZ:"); Serial.println(gz_dps / 100.0, 3);
  //Serial.print(",GyroMag:"); Serial.println(gyroMag / 100.0, 3);

  // one-time loop timing diagnostic — confirms your real sample rate matches the ~10ms you're assuming
  sampleCount++;
  if (!timingChecked && sampleCount == 100) {
    unsigned long elapsed = micros() - lastLoopTime;
    float avgLoopMs = (elapsed / 100.0) / 1000.0;
    Serial.print("AVG_LOOP_MS:"); Serial.println(avgLoopMs, 2);
    timingChecked = true;
  }

  delay(10);
}
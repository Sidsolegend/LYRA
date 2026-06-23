#include <Wire.h>
#include <NimBleKeyboard.h>

BleKeyboard bleKeyboard("LYRA", "LYRA", 100);

#define MPU_ADDR 0x68
const float ACCEL_SCALE = 16384.0;
const float GYRO_SCALE = 16.4;

const int32_t GX0 = 34;
const int32_t GY0 = 657;
const int32_t GZ0 = 152;

const int WINDOW = 60;
float accelBuf[WINDOW];
float gxBuf[WINDOW], gyBuf[WINDOW], gzBuf[WINDOW];
bool capturing = false;
int captureIndex = 0;
const float TRIGGER_THRESHOLD = 1.35;
const float MIN_GYRO_FLOOR = 220;

// Duration gate — from real data: PINCH durationCount maxed at 7,
// false positives that leaked through hit 9 and 11. Threshold sits in that gap.
// NOTE: does NOT catch the one ambiguous case (durationCount=3, hair-scratch-like
// motion) that matched real PINCH on every feature. Known, accepted limitation.
const int MAX_PINCH_DURATION = 8;

bool armed = false;

// Double-flick handling — flick actions now deferred until window closes
// with no follow-up flick, fixing the "first flick of a disarm pair still
// fires an action" bug.
bool flickPending = false;
unsigned long pendingFlickTime = 0;
int pendingFlickDirection = 0;
const unsigned long DOUBLE_FLICK_WINDOW_MS = 1400;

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
  writeMPU(0x6B, 0x00);
  delay(100);
  writeMPU(0x1B, 0x18); // ±2000dps gyro range
  delay(100);
  // writeMPU(0x1A, 0x03); // DLPF — uncomment to test, see note above. Re-run
                            // full labeled test batch after enabling, don't
                            // assume it's safe for your thresholds.

  uint8_t whoAmI[1];
  readMPU(0x75, 1, whoAmI);
  Serial.print("WHO_AM_I raw: ");
  Serial.println(whoAmI[0], HEX);

  bleKeyboard.begin();

  Serial.println("READY - disarmed. Double-flick to arm.");
}

int countAccelSpikes(float *buf, int len, float threshold) {
  int crossings = 0;
  bool above = buf[0] > threshold;
  for (int i = 1; i < len; i++) {
    bool nowAbove = buf[i] > threshold;
    if (nowAbove && !above) crossings++;
    above = nowAbove;
  }
  return crossings;
}

int countAboveFloor(float *gxBuf, float *gyBuf, float *gzBuf, int len, float floor) {
  int count = 0;
  for (int i = 0; i < len; i++) {
    float g = max(fabs(gxBuf[i]), max(fabs(gyBuf[i]), fabs(gzBuf[i])));
    if (g > floor) count++;
  }
  return count;
}

String classifyFastGesture(float peakGX, float peakGY, float peakGZ, int durationCount) {
  float peakGyro = max(peakGX, max(peakGY, peakGZ));

  if (peakGyro < MIN_GYRO_FLOOR) return "NONE";

  float sorted[3] = {peakGX, peakGY, peakGZ};
  for (int i = 0; i < 3; i++)
    for (int j = i + 1; j < 3; j++)
      if (sorted[j] > sorted[i]) { float t = sorted[i]; sorted[i] = sorted[j]; sorted[j] = t; }
  float ratio = sorted[0] / (sorted[1] + sorted[2] + 0.001);

  if (peakGyro < 700) {
    if (durationCount > MAX_PINCH_DURATION) return "NONE"; // sustained, not a real pinch
    return "PINCH";
  }
  else if (ratio > 1.2) return "FLICK";
  else return "TWIST";
}

void handleClassifiedGesture(String gesture, float gzSigned, float gySigned) {
  if (gesture == "NONE") return;

  if (gesture == "FLICK") {
    unsigned long now = millis();

    if (flickPending && (now - pendingFlickTime < DOUBLE_FLICK_WINDOW_MS)) {
      armed = !armed;
      Serial.println(armed ? "*** ARMED ***" : "*** DISARMED ***");
      flickPending = false;
      return;
    }

    flickPending = true;
    pendingFlickTime = now;

    // save direction for later
    pendingFlickDirection = (gySigned > 0) ? 1 : -1;

    return;
  }

  if (armed) {
    if (bleKeyboard.isConnected()) {
      if (gesture == "PINCH") {
        Serial.println("ACTION: PINCH -> PLAY/PAUSE");
        bleKeyboard.write(KEY_MEDIA_PLAY_PAUSE);
      } else if (gesture == "TWIST") {
        if (gzSigned > 0) {
          Serial.println("ACTION: TWIST_CW -> VOLUME UP");
          bleKeyboard.write(KEY_MEDIA_VOLUME_UP);
        } else {
          Serial.println("ACTION: TWIST_CCW -> VOLUME DOWN");
          bleKeyboard.write(KEY_MEDIA_VOLUME_DOWN);
        }
      }
    }
  }
}

void checkPendingFlick() {
  if (flickPending && (millis() - pendingFlickTime >= DOUBLE_FLICK_WINDOW_MS)) {
    flickPending = false;

    if (armed && bleKeyboard.isConnected()) {

      if (pendingFlickDirection > 0) {
        Serial.println("ACTION: RIGHT FLICK -> NEXT TRACK");
        bleKeyboard.write(KEY_MEDIA_NEXT_TRACK);
      }
      else {
        Serial.println("ACTION: LEFT FLICK -> PREVIOUS TRACK");
        bleKeyboard.write(KEY_MEDIA_PREVIOUS_TRACK);
      }

    }
  }
}

void analyzeAndPrintFastGesture() {
  float peakGX = 0, peakGY = 0, peakGZ = 0;
  float peakGZSigned = 0;
  float peakGYSigned = 0;

  for (int i = 0; i < WINDOW; i++) {
    if (fabs(gxBuf[i]) > peakGX) peakGX = fabs(gxBuf[i]);
    if (fabs(gyBuf[i]) > peakGY) {
      peakGY = fabs(gyBuf[i]);
      peakGYSigned = gyBuf[i];
    }
    if (fabs(gzBuf[i]) > peakGZ) peakGZ = fabs(gzBuf[i]);
    if (fabs(gzBuf[i]) > fabs(peakGZSigned))
    peakGZSigned = gzBuf[i];
    }

  float peakGyro = max(peakGX, max(peakGY, peakGZ));
  float sorted[3] = {peakGX, peakGY, peakGZ};
  for (int i = 0; i < 3; i++)
    for (int j = i + 1; j < 3; j++)
      if (sorted[j] > sorted[i]) { float t = sorted[i]; sorted[i] = sorted[j]; sorted[j] = t; }
  float ratio = sorted[0] / (sorted[1] + sorted[2] + 0.001);

  int spikeCount = countAccelSpikes(accelBuf, WINDOW, TRIGGER_THRESHOLD);
  int durationCount = countAboveFloor(gxBuf, gyBuf, gzBuf, WINDOW, MIN_GYRO_FLOOR);

  String gesture = classifyFastGesture(peakGX, peakGY, peakGZ, durationCount);
  if (gesture == "FLICK") {
    Serial.print("FLICK TEST -> GY signed = ");
    Serial.println(peakGYSigned, 1);
  }

  Serial.print("DEBUG peakGyro="); Serial.print(peakGyro, 1);
  Serial.print(" ratio="); Serial.print(ratio, 2);
  Serial.print(" spikeCount="); Serial.print(spikeCount);
  Serial.print(" durationCount="); Serial.print(durationCount);
  Serial.print(" gzSigned="); Serial.print(peakGZSigned, 1);
  Serial.print(" -> "); Serial.println(gesture);

  handleClassifiedGesture(gesture, peakGZSigned, peakGYSigned);
}

void loop() {
  checkPendingFlick(); // must run every cycle, not just after a capture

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
      analyzeAndPrintFastGesture();
      capturing = false;
    }
  }

  delay(10);
}
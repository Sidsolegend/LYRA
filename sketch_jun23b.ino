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

// Validated, locked — FLICK/TWIST clean at 30+ reps, do not touch without new evidence
const float MIN_GYRO_FLOOR = 200;
const float PINCH_CEILING = 700;
const float FLICK_RATIO_CUTOFF = 1.2;
const int MAX_PINCH_DURATION = 8;

// PINCH v2 — double-pulse, UNVALIDATED against rhythmic/repetitive motion yet
const unsigned long DOUBLE_PINCH_WINDOW_MS = 900;
bool pinchPending = false;
unsigned long pendingPinchTime = 0;

bool armed = false;
bool flickPending = false;
unsigned long pendingFlickTime = 0;
const unsigned long DOUBLE_FLICK_WINDOW_MS = 1400;

// FLICK direction — UNVALIDATED, logging only, no action wired yet.
// Need real data: does GX or GY (not GZ, that's TWIST's axis) hold a
// stable sign per left/right rep, same way GZ did for TWIST?
float lastFlickGXSigned = 0;
float lastFlickGYSigned = 0;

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
  writeMPU(0x1B, 0x18);
  delay(100);

  uint8_t whoAmI[1];
  readMPU(0x75, 1, whoAmI);
  Serial.print("WHO_AM_I raw: ");
  Serial.println(whoAmI[0], HEX);

  bleKeyboard.begin();
  Serial.println("READY. PINCH = 2 quick pulses. FLICK direction logging only, no action yet.");
}

float computeRatio(float peakGX, float peakGY, float peakGZ) {
  float sorted[3] = {peakGX, peakGY, peakGZ};
  for (int i = 0; i < 3; i++)
    for (int j = i + 1; j < 3; j++)
      if (sorted[j] > sorted[i]) { float t = sorted[i]; sorted[i] = sorted[j]; sorted[j] = t; }
  return sorted[0] / (sorted[1] + sorted[2] + 0.001);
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
  int crossings = 0;
  bool above = buf[0] > threshold;
  for (int i = 1; i < len; i++) {
    bool nowAbove = buf[i] > threshold;
    if (nowAbove && !above) crossings++;
    above = nowAbove;
  }
  return crossings;
}

String classifyFastGesture(float peakGX, float peakGY, float peakGZ, int durationCount) {
  float peakGyro = max(peakGX, max(peakGY, peakGZ));

  if (peakGyro < MIN_GYRO_FLOOR) return "NONE";

  if (peakGyro < PINCH_CEILING) {
    if (durationCount > MAX_PINCH_DURATION) return "NONE";
    return "PINCH_CANDIDATE";
  }

  float ratio = computeRatio(peakGX, peakGY, peakGZ);
  if (ratio > FLICK_RATIO_CUTOFF) return "FLICK";
  else return "TWIST";
}

void handleClassifiedGesture(String gesture, float gzSigned, float gxSigned, float gySigned) {
  if (gesture == "NONE") return;

  if (gesture == "PINCH_CANDIDATE") {
    unsigned long now = millis();
    if (pinchPending && (now - pendingPinchTime < DOUBLE_PINCH_WINDOW_MS)) {
      pinchPending = false;
      if (armed && bleKeyboard.isConnected()) {
        Serial.println("ACTION: PINCH (double-pulse confirmed) -> PLAY/PAUSE");
        bleKeyboard.write(KEY_MEDIA_PLAY_PAUSE);
      }
      return;
    }
    pinchPending = true;
    pendingPinchTime = now;
    return;
  }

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
    lastFlickGXSigned = gxSigned;
    lastFlickGYSigned = gySigned;
    return;
  }

  if (armed) {
    if (bleKeyboard.isConnected() && gesture == "TWIST") {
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

void checkPendingTimeouts() {
  unsigned long now = millis();

  if (flickPending && (now - pendingFlickTime >= DOUBLE_FLICK_WINDOW_MS)) {
    flickPending = false;
    if (armed && bleKeyboard.isConnected()) {
      // Direction NOT used for the action yet — logged only, see DEBUG line.
      // Once validated, this is where left/right would pick NEXT vs PREVIOUS.
      Serial.print("ACTION: FLICK (confirmed single) -> NEXT TRACK");
      Serial.print("  [dir-log: gxSigned="); Serial.print(lastFlickGXSigned, 1);
      Serial.print(" gySigned="); Serial.print(lastFlickGYSigned, 1); Serial.println("]");
      bleKeyboard.write(KEY_MEDIA_NEXT_TRACK);
    }
  }

  if (pinchPending && (now - pendingPinchTime >= DOUBLE_PINCH_WINDOW_MS)) {
    pinchPending = false;
  }
}

void analyzeAndPrintFastGesture() {
  float peakGX = 0, peakGY = 0, peakGZ = 0;
  float peakGZSigned = 0, peakGXSigned = 0, peakGYSigned = 0;
  float peakAccel = 0;

  for (int i = 0; i < WINDOW; i++) {
    if (accelBuf[i] > peakAccel) peakAccel = accelBuf[i];
    if (fabs(gxBuf[i]) > peakGX) peakGX = fabs(gxBuf[i]);
    if (fabs(gyBuf[i]) > peakGY) peakGY = fabs(gyBuf[i]);
    if (fabs(gzBuf[i]) > peakGZ) peakGZ = fabs(gzBuf[i]);
    if (fabs(gzBuf[i]) > fabs(peakGZSigned)) peakGZSigned = gzBuf[i];
    if (fabs(gxBuf[i]) > fabs(peakGXSigned)) peakGXSigned = gxBuf[i];
    if (fabs(gyBuf[i]) > fabs(peakGYSigned)) peakGYSigned = gyBuf[i];
  }

  float peakGyro = max(peakGX, max(peakGY, peakGZ));
  float ratio = computeRatio(peakGX, peakGY, peakGZ);
  int durationCount = countAboveFloor(gxBuf, gyBuf, gzBuf, WINDOW, MIN_GYRO_FLOOR);
  int spikeCount = countAccelSpikes(accelBuf, WINDOW, TRIGGER_THRESHOLD);

  String gesture = classifyFastGesture(peakGX, peakGY, peakGZ, durationCount);

  Serial.print("DEBUG peakGyro="); Serial.print(peakGyro, 1);
  Serial.print(" ratio="); Serial.print(ratio, 2);
  Serial.print(" durationCount="); Serial.print(durationCount);
  Serial.print(" peakAccel="); Serial.print(peakAccel, 2);
  Serial.print(" spikeCount="); Serial.print(spikeCount);
  Serial.print(" gxSigned="); Serial.print(peakGXSigned, 1);
  Serial.print(" gySigned="); Serial.print(peakGYSigned, 1);
  Serial.print(" gzSigned="); Serial.print(peakGZSigned, 1);
  Serial.print(" -> "); Serial.println(gesture);

  handleClassifiedGesture(gesture, peakGZSigned, peakGXSigned, peakGYSigned);
}

void loop() {
  checkPendingTimeouts();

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
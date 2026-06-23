// LYRA — DATA-COLLECTION BUILD (accel ±4g, pinch gated on accelStd)
//
// Two changes from the previous build, both data-driven:
//
// 1. ACCEL RANGE WIDENED TO ±4g (register 0x1C = 0x08, ACCEL_SCALE = 8192).
//    The previous ±2g range was clipping on sharp grabs (peakAccel pinned at
//    3.464 = sqrt(3*2^2) = all axes at the 2g rail), and a runtime drift episode
//    pushed everything into the rail entirely. ±4g gives headroom and a cleaner
//    accelStd. Matched pair: range register AND scale changed together.
//
// 2. PINCH IS NOW GATED ON accelStd, NOT durationCount.
//    Data (120 labeled reps) showed accelStd separates real pinch from incidental
//    motion at ~95% (single threshold), vs ~83% for any gyro/duration feature --
//    a deliberate grab is a sharper, higher-variance acceleration transient.
//    The old duration gate was killing long real pinches AND letting low-energy
//    garbage through; the accelStd gate fixes both.
//
//    *** MIN_PINCH_ACCEL_STD below is PROVISIONAL ***
//    0.40 was derived from ±2g data. At ±4g the accelStd distribution will shift,
//    so this threshold is a starting point ONLY. Collect a fresh ±4g batch of
//    PINCH + GARBAGE, run pinch_separation.py, read the best accelStd threshold it
//    reports, and set MIN_PINCH_ACCEL_STD to that. Do NOT quote an accuracy number
//    until it's validated on data the threshold was NOT tuned on.
//
// durationCount is still computed and logged (useful for analysis / a possible
// high-duration sanity cap later) -- it just no longer drives classification.
//
// Serial controls (type + Enter, while still, between reps):
//   "@name"  -> set the wearer (defaults to "me")
//   FLICK / TWIST / PINCH / GARBAGE  -> ground-truth label for the next reps

#include <Wire.h>
#include <NimBleKeyboard.h>

BleKeyboard bleKeyboard("LYRA", "LYRA", 100);

#define MPU_ADDR 0x68
const float ACCEL_SCALE = 8192.0;  // ±4g (matched to register 0x1C = 0x08)
const float GYRO_SCALE = 16.4;     // ±2000dps

const int32_t GX0 = 34;
const int32_t GY0 = 657;
const int32_t GZ0 = 152;

const int WINDOW = 60;
float accelBuf[WINDOW];
float gxBuf[WINDOW], gyBuf[WINDOW], gzBuf[WINDOW];
bool capturing = false;
int captureIndex = 0;
const float TRIGGER_THRESHOLD = 1.35;  // in g; valid at ±4g because scale is matched
const float MIN_GYRO_FLOOR = 220;

// PROVISIONAL -- re-derive from a fresh ±4g collection (see header note).
const float MIN_PINCH_ACCEL_STD = 0.40;

bool armed = false;

bool flickPending = false;
unsigned long pendingFlickTime = 0;
int pendingFlickDirection = 0;
const unsigned long DOUBLE_FLICK_WINDOW_MS = 1400;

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

void setup() {
  Serial.begin(115200);
  Serial.setTimeout(50);
  Wire.begin(21, 22);
  delay(100);
  writeMPU(0x6B, 0x00);
  delay(100);
  writeMPU(0x1B, 0x18); // gyro range ±2000dps
  delay(100);
  writeMPU(0x1C, 0x08); // accel range ±4g  (NEW)
  delay(100);

  uint8_t whoAmI[1];
  readMPU(0x75, 1, whoAmI);
  Serial.print("# WHO_AM_I raw: 0x");
  Serial.println(whoAmI[0], HEX);
  if (whoAmI[0] != 0x68) Serial.println("# WARNING: unexpected WHO_AM_I -- check wiring");

  bleKeyboard.begin();

  Serial.println("subject,label,peakGyro,ratio,durationCount,gySigned,gzSigned,peakAccel,accelMean,accelStd,spikeCount,classified");
  Serial.println("# READY. Type \"@name\", then a label (FLICK/TWIST/PINCH/GARBAGE) + Enter before each rep.");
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

  if (peakGyro < MIN_GYRO_FLOOR) return "NONE";

  float sorted[3] = {peakGX, peakGY, peakGZ};
  for (int i = 0; i < 3; i++)
    for (int j = i + 1; j < 3; j++)
      if (sorted[j] > sorted[i]) { float t = sorted[i]; sorted[i] = sorted[j]; sorted[j] = t; }
  float ratio = sorted[0] / (sorted[1] + sorted[2] + 0.001);

  if (peakGyro < 700) {
    // accel-shape gate: a real grab is a sharp/high-variance accel transient.
    if (accelStd < MIN_PINCH_ACCEL_STD) return "NONE";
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
      Serial.println(armed ? "# *** ARMED ***" : "# *** DISARMED ***");
      flickPending = false;
      return;
    }
    flickPending = true;
    pendingFlickTime = now;
    pendingFlickDirection = (gySigned > 0) ? 1 : -1;
    return;
  }

  if (armed) {
    if (bleKeyboard.isConnected()) {
      if (gesture == "PINCH") {
        bleKeyboard.write(KEY_MEDIA_PLAY_PAUSE);
      } else if (gesture == "TWIST") {
        if (gzSigned > 0) bleKeyboard.write(KEY_MEDIA_VOLUME_UP);
        else              bleKeyboard.write(KEY_MEDIA_VOLUME_DOWN);
      }
    }
  }
}

void checkPendingFlick() {
  if (flickPending && (millis() - pendingFlickTime >= DOUBLE_FLICK_WINDOW_MS)) {
    flickPending = false;
    if (armed && bleKeyboard.isConnected()) {
      if (pendingFlickDirection > 0) bleKeyboard.write(KEY_MEDIA_NEXT_TRACK);
      else                          bleKeyboard.write(KEY_MEDIA_PREVIOUS_TRACK);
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
    if (fabs(gzBuf[i]) > fabs(peakGZSigned)) peakGZSigned = gzBuf[i];
  }

  float peakGyro = max(peakGX, max(peakGY, peakGZ));
  float sorted[3] = {peakGX, peakGY, peakGZ};
  for (int i = 0; i < 3; i++)
    for (int j = i + 1; j < 3; j++)
      if (sorted[j] > sorted[i]) { float t = sorted[i]; sorted[i] = sorted[j]; sorted[j] = t; }
  float ratio = sorted[0] / (sorted[1] + sorted[2] + 0.001);

  // accel-shape features (from the captured accel buffer)
  float peakAccel = 0, accelSum = 0;
  for (int i = 0; i < WINDOW; i++) {
    if (accelBuf[i] > peakAccel) peakAccel = accelBuf[i];
    accelSum += accelBuf[i];
  }
  float accelMean = accelSum / WINDOW;
  float accelVar = 0;
  for (int i = 0; i < WINDOW; i++) {
    float d = accelBuf[i] - accelMean;
    accelVar += d * d;
  }
  float accelStd = sqrt(accelVar / WINDOW);
  int spikeCount = countAccelSpikes(accelBuf, WINDOW, TRIGGER_THRESHOLD);

  int durationCount = countAboveFloor(gxBuf, gyBuf, gzBuf, WINDOW, MIN_GYRO_FLOOR);

  String gesture = classifyFastGesture(peakGX, peakGY, peakGZ, accelStd);

  // CSV (classified stays LAST so analyzers read columns by header):
  // subject,label,peakGyro,ratio,durationCount,gySigned,gzSigned,peakAccel,accelMean,accelStd,spikeCount,classified
  Serial.print(currentSubject);   Serial.print(",");
  Serial.print(currentLabel);     Serial.print(",");
  Serial.print(peakGyro, 1);      Serial.print(",");
  Serial.print(ratio, 3);         Serial.print(",");
  Serial.print(durationCount);    Serial.print(",");
  Serial.print(peakGYSigned, 1);  Serial.print(",");
  Serial.print(peakGZSigned, 1);  Serial.print(",");
  Serial.print(peakAccel, 3);     Serial.print(",");
  Serial.print(accelMean, 3);     Serial.print(",");
  Serial.print(accelStd, 3);      Serial.print(",");
  Serial.print(spikeCount);       Serial.print(",");
  Serial.println(gesture);

  handleClassifiedGesture(gesture, peakGZSigned, peakGYSigned);
}

void loop() {
  checkPendingFlick();

  while (Serial.available()) {
    String s = Serial.readStringUntil('\n');
    s.trim();
    if (s.length() > 0) {
      if (s.charAt(0) == '@') {
        currentSubject = s.substring(1);
        Serial.print("# subject set: "); Serial.println(currentSubject);
      } else {
        currentLabel = s;
        Serial.print("# label set: "); Serial.println(currentLabel);
      }
    }
  }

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

# LYRA

A wearable gesture-control system — IMU-based motion detection that turns hand gestures into real-time digital and physical control. Currently exploring bracelet/watch-attachment form factors instead of a ring, to avoid the curved-PCB miniaturization problem and keep the design closer to what's actually been tested (wrist-worn, not finger-isolated).

<!-- Add your photo/diagram below -->
<p align="center">
  <img src="lyra-preview.jpeg" alt="LYRA prototype" width="500">
</p>

---

## What it does

LYRA detects hand gestures using a 6-axis IMU and classifies them in real time on-device — no cloud, no phone required for the core detection loop.

### Supported gestures

| Gesture | Status | Detection method |
|---|---|---|
| Flick | ✅ Reliable | Gyro concentration ratio (energy in one axis) |
| Twist | ✅ Reliable | Gyro concentration ratio (energy spread across axes) |
| Pinch (air-grab) | ✅ Reliable | Peak gyro magnitude (lowest-intensity gesture) |
| Wake (raise/lower) | 🟡 Working, not yet gating | Sustained AY/AZ gravity-axis dominance swap |

Tap was attempted and dropped — confirmed across two independent data sessions to be physically indistinguishable from twist using IMU data alone, regardless of wrist technique.

---

## Hardware

- **MCU:** ESP32
- **IMU:** MPU-6050 (6-axis accel + gyro), I2C
- **Wiring:** SDA → GPIO21, SCL → GPIO22, VCC → 3.3V

---

## How detection works

1. Gyro is calibrated once at startup (still, flat, on a desk) to remove sensor bias.
2. Accelerometer magnitude (`sqrt(ax²+ay²+az²)`) is monitored continuously — it stays ~1g at rest regardless of hand orientation, since gravity's total pull doesn't change, only which axis carries it.
3. When magnitude crosses a trigger threshold, a short window of motion is captured and classified using peak gyro magnitude and axis-concentration ratio.
4. Wake is detected separately and continuously, by watching for a sustained swap in which axis is carrying gravity (e.g. AY-dominant when upright vs. AZ-dominant when resting).

---

## Known limitations

- Thresholds are currently tuned to one person's hand size and movement intensity — not yet generalized. Per-user calibration is the planned fix.
- No "reject" state yet — any motion that crosses the trigger threshold gets classified as *something*, even if it wasn't an intentional gesture. Wake is intended to become an arm/disarm switch to fix this.
- Tested on a breadboard prototype on one wrist only — not yet tested across different grip angles, walking, or daily wear conditions.

---

## Status

Core gesture recognition is functional and reliable for 3 of 4 gestures in on-command testing. Next steps: gate gesture detection behind a wake-based arm/disarm toggle, then move to phone/BLE integration.

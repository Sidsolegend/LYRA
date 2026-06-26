# LYRA

A wearable **gesture-control system** — an IMU on the wrist detects hand gestures
(flick, twist, pinch, double-flick) and turns them into real-time media control. An
ESP32 + MPU-6050 classifies gestures on-device, and a companion Flutter app pairs over
BLE to teach the gestures, calibrate thresholds to the wearer, and record custom gestures.

<p align="center">
  <img src="lyra-preview.jpeg" alt="LYRA breadboard prototype on the wrist" width="460">
</p>

---

## Repository layout

```
LYRA/
├── app/          Flutter (Android) companion app — pairing, calibration, custom gestures
├── firmware/     ESP32 Arduino sketches
│   ├── lyra_calibration_stream_new/   calibration + BLE streaming (the app talks to this)
│   ├── newlyra_final/                 daily media controller (HID keyboard)
│   ├── lyra_ev3_bridge/               emits gesture events (serial/BLE) for the EV3 arm
│   ├── lyra_collect_serialnew/        serial datalogging for ML data collection
│   └── archive/                       earlier experimental sketches
├── ev3/          EV3 robotic-arm control (Pybricks): lyra_arm.py, lyra_routines.py, tuning helpers
├── bridge/       Mac-side bridge that turns wrist gestures into EV3 arm commands
├── research/     gesture-log analysis (Python, stdlib-only) + figures + raw data
├── EV3.md        full EV3-arm guide: architecture, run-it-yourself, routines, tuning
└── lyra-preview.jpeg
```

> **Bonus build — gesture-controlled robotic arm.** LYRA can drive a LEGO EV3 arm
> live from wrist gestures (flick = base, twist = lift, pinch = grip), or play
> standalone preset/recorded routines on the arm. See **[`EV3.md`](EV3.md)**.

---

## What it does

LYRA detects hand gestures using a 6-axis IMU and classifies them in real time
on-device — no cloud, no phone required for the core detection loop.

### Supported gestures

| Gesture | Status | Detection method |
|---|---|---|
| Flick | ✅ Reliable | Gyro concentration ratio (energy in one axis) |
| Twist | ✅ Reliable | Gyro concentration ratio (energy spread across axes) |
| Pinch (air-grab) | ✅ Reliable | Peak gyro magnitude (lowest-intensity gesture) |
| Double-flick | ✅ Used as arm/disarm | Two flicks in quick succession |

*Tap was attempted and dropped — confirmed across two independent data sessions to be
physically indistinguishable from twist using IMU data alone, regardless of technique.*

---

## How detection works

1. Gyro bias is calibrated once at startup (still, flat) to remove sensor drift.
2. Accelerometer magnitude (`sqrt(ax²+ay²+az²)`) is monitored continuously — it stays
   ~1g at rest regardless of hand orientation, since gravity's total pull is constant and
   only the carrying axis changes.
3. When magnitude crosses a trigger threshold, a short window of motion is captured and
   classified using peak gyro magnitude and axis-concentration ratio.
4. Double-flick arms/disarms the controller so everyday motion isn't misread as a gesture.

---

## The two firmware builds

You flash **one at a time**; they share an on-device NVS config blob (namespace `lyracfg`).

| Build | Role | App connects? |
|---|---|---|
| `lyra_calibration_stream_new` | Calibration + BLE streaming. Advertises `LYRA-CAL`; streams one CSV feature row per gesture; accepts profile + custom-gesture write-back. | **Yes** — the only build the app talks to. |
| `newlyra_final` | Daily media controller (HID keyboard). Double-flick arms; flick/twist/pinch fire media keys; matches custom gestures from NVS. | No |
| `lyra_collect_serialnew` | Serial datalogging for ML data collection. | No |

> Flash the calibration build to onboard a wearer (the app saves their profile/gestures to
> NVS), then flash the HID build for daily use — it reads the **same NVS**.
> **Never select "Erase All Flash Contents"** when flashing — it wipes that shared config.

---

## The companion app (`app/`)

A Flutter/Android app that is the setup & onboarding tool for the wristband:

- **Auto-pairs** over BLE to the first `LYRA-CAL` device (Nordic-UART-style service).
- **Live gesture stream** drives a guided calibration flow that tunes thresholds to the wearer.
- **Custom gestures** — record up to 4, pick an action from a 6-action picker
  (play/pause, next, prev, vol±, mute), test, and sync back to the device.
- Preferences persist locally (`shared_preferences`); profile and gestures are pushed back
  to the device over BLE.

### Build & run
```bash
cd app
flutter pub get
flutter devices            # confirm a physical phone (emulators have no BLE radio)
flutter run                # build, install, launch
# or: flutter build apk --release
```
The ESP32 must be running the **calibration** firmware, powered, and nearby. On first
connect, allow the Bluetooth / Nearby-devices prompt. For UI-only work with no hardware,
set `kUseRealDevice = false` in `app/lib/main.dart` and use an emulator.

See [`app/NOTES.md`](app/NOTES.md) for the full app↔firmware contract (BLE UUIDs, CSV
schema, write-back protocol) and engineering notes.

---

## Hardware

- **MCU:** ESP32
- **IMU:** MPU-6050 (6-axis accel + gyro), I²C
- **Wiring:** SDA → GPIO21, SCL → GPIO22, VCC → 3.3V

---

## Research (`research/`)

Stdlib-only Python tools for evaluating gesture-log data, plus the figures and raw log
used during development:

- `analyze_gestures.py` — reads a gesture log and prints a confusion matrix, per-gesture
  accuracy, false-positive/miss rates, and a per-subject breakdown.
- `pinch_separation.py` — analysis of pinch vs. twist separability.
- `lyra_fig*.png` — accelStd separation, decision-tree overfitting, and before/after plots.
- `lyra_log.csv` — raw labeled gesture log.

```bash
python3 research/analyze_gestures.py research/lyra_log.csv
```

---

## Known limitations

- Thresholds were originally tuned to one wearer; the app's per-user calibration is the fix,
  and per-device gyro-bias re-zeroing may still be needed on a new sensor.
- The "Modes" screen (Media / Presentation / Reading) is currently an app-side preference
  only — the daily firmware is a media-only HID, so non-media modes need a firmware redesign.
- Tested on a breadboard prototype on one wrist; not yet validated across grip angles,
  walking, or extended daily wear.

---

## Status

Core gesture recognition is functional and reliable, the app connects to the ESP32 and the
live gesture stream drives calibration end-to-end, and profile write-back reaches the
device. Next: hardware-test the custom-gesture round-trip, optional device-side modes, and
broader wear testing.

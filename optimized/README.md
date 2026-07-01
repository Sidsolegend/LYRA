# LYRA — optimized/

Optimized, review-cleaned **duplicates** of the LYRA firmware + one app file. Nothing
in the parent tree is modified: everything here is new, so the originals remain the
record of what was actually flashed and shipped. See **[`OPTIMIZATIONS.md`](OPTIMIZATIONS.md)**
for the per-change rationale (what/why/better, with `file:line` citations).

## Layout

```
optimized/
├── firmware/
│   ├── lib/                          shared DSP core (was ~70% copy-pasted per sketch)
│   │   ├── lyra_imu.h                I2C + MPU reset/init + cold-boot bus recovery & retry
│   │   ├── lyra_features.h           fixed-Δt scheduler, ZUPT gyro bias, 9-feature extraction
│   │   └── lyra_classifier.h         stage-1 rules + stage-2 tree + fast cascade + custom matcher
│   ├── lyra_daily_hid/               output stage: BLE-HID media keys   (was newlyra_final)
│   ├── lyra_calibration_stream/      output stage: BLE GATT stream + write-back
│   ├── lyra_ev3_bridge/              output stage: BLE-UART gesture events
│   └── lyra_collect_serial/          output stage: serial CSV datalog
├── app/lib/custom_gesture.dart       Flutter matcher with the std-floor fix (#6)
├── README.md
└── OPTIMIZATIONS.md
```

Each sketch now differs **only in its output stage**; all sensing/DSP/classification
is `#include`d from `lib/`. Add a new output mode by writing one `analyze*()` + `loop()`
against the shared headers.

## Hardware (corrected — change #7)

| Build | Board | I2C pins |
|---|---|---|
| `lyra_daily_hid` (daily) | **ESP32-C3 SuperMini** | **SDA = GPIO6, SCL = GPIO7** |
| `lyra_calibration_stream`, `lyra_ev3_bridge`, `lyra_collect_serial` | ESP32 (dev board) | SDA = GPIO21, SCL = GPIO22 |

> The root `README.md` lists only "SDA→GPIO21, SCL→GPIO22". That is correct for the
> big-ESP32 builds, but the **daily-use ESP32-C3 SuperMini build uses GPIO6 / GPIO7**
> (as `newlyra_final.ino:406` actually does). The C3 SuperMini also has **no EN
> button**, which is why the shared `mpuBringUp()` reproduces a hardware reset in
> software (settle → bus-recover → DEVICE_RESET → retry). Pins are passed per-sketch
> via `mpuBringUp(sda, scl)` / the `lyra::PIN_*` constants in `lib/lyra_imu.h`.

## NVS keys (namespace `lyracfg`, shared by all device builds)

| Key | Type | Meaning | Written by | Read by |
|---|---|---|---|---|
| `hasP` | bool | a profile has been pushed | calibration | all |
| `gf` | float | stage-1 gyro floor (`MIN_GYRO_FLOOR`) | calibration | daily, ev3 |
| `rc` | float | stage-1 flick ratio cut (`RATIO_CUT`) | calibration | daily, ev3 |
| `ps` | float | pinch gate (fast cascade only) | calibration | calibration |
| `gn` | int | custom-gesture count | calibration | all |
| `g0..g3` | blob | `GTemplate` records | calibration | all |
| **`tDur`** | float | **stage-2** durationCount split (def 18.5) | calibration (`T` cmd) | daily, ev3 |
| **`tAmean`** | float | stage-2 accelMean split (def 1.159) | calibration (`T` cmd) | daily, ev3 |
| **`tPgLo`** | float | stage-2 low-branch peakGyro split (def 354.8) | calibration (`T` cmd) | daily, ev3 |
| **`tSpike`** | float | stage-2 spikeCount split (def 2.5) | calibration (`T` cmd) | daily, ev3 |
| **`tAstd`** | float | stage-2 accelStd (pinch) split (def 0.692) | calibration (`T` cmd) | daily, ev3 |
| **`tPgHi`** | float | stage-2 high-branch peakGyro split (def 422.05) | calibration (`T` cmd) | daily, ev3 |

The six **`t*`** keys are new (change #5): the original daily build hardcoded the
stage-2 tree, so per-user calibration barely reached daily behavior. Now they fall
back to the trained constants when absent, and the calibration build can push them
with the new `T,<dur>,<aMean>,<pgLo>,<spike>,<aStd>,<pgHi>` write-back command.

## Building

These are Arduino sketches that `#include "../lib/*.h"`. With **arduino-cli**, add the
`lib/` folder to the include path, e.g.:

```bash
arduino-cli compile --fqbn esp32:esp32:esp32c3 \
  --build-property "compiler.cpp.extra_flags=-I../lib" \
  optimized/firmware/lyra_daily_hid
```

In the **Arduino IDE**, either copy `lib/*.h` next to the `.ino` or add `lib/` as a
library (Sketch → Include Library). The headers are header-only and `inline`, so a
single sketch includes them with no multiple-definition issues.

Dependencies unchanged from the originals: `NimBleKeyboard` (daily), NimBLE-Arduino
2.x (calibration/ev3), `Wire`, `Preferences`.

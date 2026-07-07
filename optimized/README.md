# LYRA — optimized/

Hardened, review-cleaned **duplicates** of the LYRA firmware/app/bridge, plus the
audit, docs, extended research pipeline and test suite. Nothing in the parent tree
is modified: everything here is new, so the originals remain the record of what was
actually flashed and shipped. See **[`OPTIMIZATIONS.md`](OPTIMIZATIONS.md)** for the
per-change rationale (what/why/better, with `file:line` citations).

## Layout

```
optimized/
├── firmware/
│   ├── lib/                          shared DSP core (was ~70% copy-pasted per sketch)
│   │   ├── lyra_imu.h                I2C + MPU reset/init + cold-boot bus recovery & retry
│   │   ├── lyra_features.h           fixed-Δt scheduler, ZUPT gyro bias, 9-feature extraction
│   │   ├── lyra_classifier.h         stage-1 rules + stage-2 tree + fast cascade + custom matcher
│   │   └── lyra_system.h             watchdog, reset/brownout forensics, I2C fault recovery, power flags (#8)
│   ├── lyra_daily_hid/               output stage: BLE-HID media keys   (was newlyra_final)
│   ├── lyra_calibration_stream/      output stage: BLE GATT stream + write-back
│   ├── lyra_ev3_bridge/              output stage: BLE-UART gesture events
│   └── lyra_collect_serial/          output stage: serial CSV datalog
├── app/lib/
│   ├── custom_gesture.dart           Flutter matcher with the std-floor fix (#6)
│   └── ble_lyra_device.dart          hardened BLE device: no-throw connect, auto-reconnect,
│                                     framing fix, paced writes (#9) — drop-in replacement
├── bridge/lyra_to_ev3.py             hardened EV3 bridge: READY wait, heartbeat, graceful
│                                     park, reconnect, env-var hosts (#10)
├── research/
│   ├── lyra_ml.py                    extended LOSO harness (confusion matrices, --markdown, --json)
│   ├── firmware_port.py              Python reference port of the deployed firmware DSP/classifier
│   ├── make_figures.py               regenerates 4 figures from the committed CSV
│   └── figures/                      fig1..fig4 PNGs (all computed live from the data)
├── tests/                            38 pytest tests (classifier, features, NONE-rejection,
│                                     GTemplate blob + wire round-trips)
├── docs/
│   ├── ARCHITECTURE.md               Mermaid: system, classifier, calibration seq, GATT, EV3 path
│   └── DEVELOPER_GUIDE.md            add a new gesture end-to-end (collect→analyze→emit→flash)
├── reviews/
│   ├── ENGINEERING_REVIEW.md         full audit with file:line findings (R/F/B/P/C/N/A/E/D series)
│   ├── ADMISSIONS_REVIEW.md          impressive/weak/per-university + concrete actions
│   ├── ROADMAP.md · TECH_DEBT.md · RISKS.md
├── README_PROPOSED.md                drop-in replacement for the root README
├── README.md
└── OPTIMIZATIONS.md
```

Run the checks:

```bash
python3 -m pytest optimized/tests/ -q            # 38 passed
python3 optimized/research/lyra_ml.py --markdown # regenerate paper tables
python3 optimized/research/make_figures.py       # regenerate figures
```

Each sketch now differs **only in its output stage**; all sensing/DSP/classification
is `#include`d from `lib/`. Add a new output mode by writing one `analyze*()` + `loop()`
against the shared headers.

## Hardware — single-board target (corrected — changes #7 + #2)

**All four optimized builds run on the SAME physical board: an ESP32-C3 SuperMini,
using `SDA = GPIO6, SCL = GPIO7`.**

| Build | Board | I2C pins |
|---|---|---|
| `lyra_daily_hid` (daily) | **ESP32-C3 SuperMini** | **SDA = GPIO6, SCL = GPIO7** |
| `lyra_calibration_stream` | **ESP32-C3 SuperMini** | **SDA = GPIO6, SCL = GPIO7** |
| `lyra_ev3_bridge` | **ESP32-C3 SuperMini** | **SDA = GPIO6, SCL = GPIO7** |
| `lyra_collect_serial` | **ESP32-C3 SuperMini** | **SDA = GPIO6, SCL = GPIO7** |

> **Why all four use GPIO6/7 (fix #2).** These builds all flash to the *same* wearable
> C3 and share one NVS blob (namespace `lyracfg`), so they must agree on the board.
> **GPIO21/GPIO22 do not exist on the ESP32-C3** — the earlier ev3/collect/calibration
> copies passed `PIN_SDA_32`/`PIN_SCL_32` (21/22), which would hang the I2C bus on the
> real device. The correct daily build already used `Wire.begin(6, 7)`
> (`newlyra_final.ino:406`). The pins now live in ONE place — `LYRA_PIN_SDA` /
> `LYRA_PIN_SCL` in `lib/lyra_imu.h`, defaulting to the C3 SuperMini (6/7) — and every
> sketch calls `mpuBringUp(LYRA_PIN_SDA, LYRA_PIN_SCL)`. To retarget to a classic
> ESP32 dev board, change those two `#define`s (or `-DLYRA_PIN_SDA=21 -DLYRA_PIN_SCL=22`)
> in one spot.
>
> The C3 SuperMini also has **no EN button**, which is why the shared `mpuBringUp()`
> reproduces a hardware reset in software (settle → bus-recover → DEVICE_RESET → retry).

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

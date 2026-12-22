# LYRA

**Take it apart in 3D in your browser:** [v1](https://sidbansal.me/projects/lyra-v1.html) · [v2](https://sidbansal.me/projects/lyra-v2.html)

**An app-free wrist gesture controller with an on-device hybrid classifier —
and a leave-one-subject-out study you can re-run from this repo in one command.**

LYRA is a wrist-worn wearable (ESP32-C3 + 6-axis IMU) that recognizes hand
gestures — **flick, twist, pinch, double-flick** — entirely on the
microcontroller and acts as a standard **Bluetooth-HID media keyboard**: no
phone, no app, no cloud in the recognition loop. A two-stage classifier (fixed
rules + a small decision tree confined to the boundary where rules fail) was
trained and evaluated **across multiple wearers with leave-one-subject-out
validation**, and the committed dataset regenerates the deployed model.

<p align="center">
  <img src="lyra-preview.jpeg" alt="LYRA breadboard prototype on the wrist" width="460">
</p>

---

## Why it's interesting

- **On-device ML, honestly evaluated.** Most hobby gesture projects report
  accuracy on the builder's own hand. LYRA reports **leave-one-subject-out**
  numbers over three wearers, publishes the raw data, and the analysis script
  emits the exact decision tree that is hard-coded in the firmware — the
  committed data regenerates the committed model.
- **A hybrid by evidence, not by taste.** Flicks separate cleanly across every
  hand under fixed rules (96–100%), and a learned tree that also predicts flick
  *overfits at N=3* (its held-out flick score collapses to 74%). So rules own
  the noise floor and flicks; the tree is confined to the twist/pinch boundary
  where fixed thresholds genuinely fail. The failure mode of each approach is
  measured, not assumed.
- **A negative result and an accessibility finding, reported as such.** A *tap*
  gesture was dropped after two sessions proved it indistinguishable from twist
  in IMU data. And one participant's twist "errors" turned out to be
  **anatomy-limited** (limited wrist pronation) — no classifier can recover a
  motion that wasn't performed; the fix is gesture *redesign*, not more ML.
- **False positives are handled by interaction design.** A double-flick
  arms/disarms the controller, so hair-scratches and daily motion fire nothing.
  The residual armed false-positive rate is measured and reported (7–10%).

## Results (regenerate with one command)

```bash
python3 research/lyra_ml.py research/lyra_multisubject.csv
# extended output (confusion matrices, per-subject LOSO, markdown tables, figures):
python3 optimized/research/lyra_ml.py --markdown
python3 optimized/research/make_figures.py
```

Pooled leave-one-subject-out accuracy over the three complete subjects
(419 labeled gesture windows, fixed default thresholds — no per-user tuning²):

| Classifier | Pinch | Flick | Twist | False-positive |
|---|---|---|---|---|
| Rules only (deployed cascade) | 76% | 99% | 63% | 7% |
| Decision tree (depth 3) | 73% | 86%¹ | 81% | 10% |
| Logistic regression | 77% | 92% | 75% | 9% |
| **Hybrid (deployed)** | **79%** | **99%** | **76%** | **10%** |

¹ The pure tree still underperforms the rules on flick (86% vs 99%) — the
direct evidence for confining the learned stage to twist/pinch and letting the
stage-1 rules keep flick.

² Regenerated with the stage-2 CART's minimum leaf size set to **3**, the value
the deployed firmware's tree was built with (`optimized/research/lyra_ml.py`
defaults to `--min-leaf 3`; add `--depth 4 --emit` to reproduce the flashed
`stage2()` byte-for-byte, incl. the `peakGyro ≤ 422.05` high-branch split). At
the engine default `min_leaf=4` the hybrid twist regenerates as 83% and the
high-branch split as 490.1 — a real but **non-deployed** tree. The 76% here
matches `paper/lyra_paper_draft.md` Table 2 and the firmware; see
`optimized/paper/ERRATA.md`.

Per-subject twist under the hybrid: the recognition-limited wearer rises 58% →
100%; the anatomy-limited wearer only 19% → 23% — the decomposition the paper
(`paper/lyra_paper_draft.md`) is about. All numbers above are regenerated from
the committed CSV; if you get different ones, that's a bug — file it.

## How recognition works

1. **ZUPT bias handling** — gyro zero measured at boot, then opportunistically
   re-zeroed whenever the wrist is still (clamped to ±7 dps of the trusted zero
   so motion can't corrupt it).
2. **Event-triggered windowing** — when accel magnitude crosses **1.35 g**, a
   60-sample (~600 ms) window is captured. No orientation tracking, no
   continuous state.
3. **9 features** per window: peak gyro, axis-concentration ratio, duration
   count, signed gy/gz peaks, peak/mean/std accel, spike count.
4. **Stage 1 (rules):** below the 220 dps floor → reject; ≥700 dps with energy
   concentrated in one axis → flick (direction from the signed peak).
5. **Stage 2 (learned):** everything else goes to a 6-split CART tree
   (twist / pinch / reject) trained on the multi-subject residual and emitted
   as C++ by `research/lyra_ml.py`.
6. **Arm/disarm:** double-flick toggles; when disarmed nothing fires.

Full diagrams (system, classifier, calibration sequence, BLE GATT):
[`optimized/docs/ARCHITECTURE.md`](optimized/docs/ARCHITECTURE.md).

## Repository map

```
LYRA/
├── firmware/                      ESP32 Arduino sketches (as flashed/shipped)
│   ├── newlyra_final/             daily BLE-HID media controller (hybrid classifier)
│   ├── lyra_calibration_stream_new/  BLE streaming + config write-back (app target)
│   ├── lyra_collect_serialnew/    serial CSV datalogger (built the dataset)
│   ├── lyra_ev3_bridge/           gesture events over BLE-UART (robot arm)
│   └── archive/                   development history (Jun 11 → Jun 23 sketches)
├── optimized/                     hardened duplicates + shared lib/ + reviews + tests
│   ├── firmware/lib/              de-duplicated DSP core (imu / features / classifier / system)
│   ├── research/                  extended LOSO harness, figure generator, firmware port
│   ├── tests/                     38 pytest tests (classifier, features, serialization)
│   └── reviews/                   engineering review, roadmap, risks
├── app/                           Flutter companion app (calibration, custom gestures)
├── research/                      dataset + stdlib-only LOSO harness + figures
│   ├── lyra_multisubject.csv      419 labeled windows, 4 subjects  ← the data
│   └── lyra_ml.py                 LOSO harness; emits the stage-2 tree as C++
├── paper/lyra_paper_draft.md      write-up (methods, results, limitations, ethics)
├── bridge/ · ev3/ · EV3.md        gesture-controlled LEGO EV3 arm (bonus build)
└── case/                          parametric OpenSCAD enclosure + STLs
```

## Hardware

| Part | Detail |
|---|---|
| MCU | **ESP32-C3 SuperMini** (RISC-V, BLE 5) |
| IMU | MPU-6050-class 6-axis clone (WHO_AM_I `0x70` — handled) |
| I²C | **SDA = GPIO6, SCL = GPIO7**, 100 kHz (classic ESP32 dev board used 21/22) |
| Config | accel ±4 g (8192 LSB/g), gyro ±2000 dps (16.4 LSB/dps) |
| Power | LiPo in the printed case (`case/`); charge via USB-C |

> The C3 SuperMini has no EN button, and clone MPUs power up flaky on cold
> boot — the firmware performs a "software EN press" (settle → I²C bus recovery
> → DEVICE_RESET → retry until WHO_AM_I answers).

## Build & flash

Arduino IDE (or `arduino-cli`) with the ESP32 core + **NimBLE-Arduino 2.x**
(+ a NimBLE `BleKeyboard` for the HID build):

1. Open the sketch (`firmware/newlyra_final/` for daily use;
   `firmware/lyra_calibration_stream_new/` to onboard via the app).
2. Board: *ESP32C3 Dev Module*. **Never select "Erase All Flash Contents"** —
   the two builds share a config blob in NVS (namespace `lyracfg`), and erasing
   wipes your calibration and custom gestures.
3. Flash, open Serial @115200, hold the device still for the boot gyro zero.
4. Pair **"LYRA"** from any phone/laptop. Double-flick to arm. Flick = next/prev,
   twist = volume, pinch = play/pause.

The `optimized/firmware/` duplicates add a watchdog, brownout forensics,
mid-session I²C recovery and fixed-rate sampling on top of the same behavior —
see [`optimized/OPTIMIZATIONS.md`](optimized/OPTIMIZATIONS.md).

## Companion app (optional — calibration only)

Daily use needs no app. To tune thresholds to a new wearer or record up to 4
custom gestures: flash the calibration build, then

```bash
cd app && flutter pub get && flutter run    # physical Android phone (BLE)
```

The app streams one feature row per gesture, runs a guided 5-gesture × 10-rep
calibration, derives per-user thresholds, and writes them back over BLE to NVS
(`P,…` / `G,…` / `C` lines — protocol in `app/NOTES.md`). Re-flash the daily
build; it reads the same NVS.

## Reproduce the ML results

```bash
python3 research/lyra_ml.py research/lyra_multisubject.csv          # tables 1+2 + C++ tree
python3 optimized/research/lyra_ml.py --markdown --json out.json    # + confusion matrices
python3 optimized/research/make_figures.py                          # 4 PNGs from the CSV
python3 -m pytest optimized/tests/ -q                               # 38 tests
```

Everything is stdlib-only except the figure script (matplotlib). The harness
also emits the stage-2 tree as C++ — diff it against `stage2()` in
`firmware/newlyra_final/newlyra_final.ino` to verify the deployed model matches
the data.

## Bonus: gesture-controlled robot arm

The same wrist unit can drive a LEGO EV3 arm live (flick = base, twist = lift,
pinch = grip), and live sessions can be recorded as replayable routines. See
[`EV3.md`](EV3.md).

## Honest limitations

- N = 3 complete subjects; every number is directional, not settled.
- Pinch vs vigorous scratching is not separable at the feature level; the
  arm/disarm gate is the mitigation, by design.
- One wearer's twist is anatomy-limited (~50% even under the hybrid); the
  planned fix is remapping, not recognition.
- Breadboard-validated; not yet tested across grip angles, walking, or
  multi-day wear.

## Credits

The ring face and band are based on "Guardians of Oa's Green Lantern Ring" from MakerWorld, and the lantern charging dock on "John Stewart Power Battery" by PropCulture3D (MakerWorld). Both use MakerWorld's personal-use licence, so my modified meshes aren't included here; `ring/build_ring.py` and `ring/lantern/build_dock.py` rebuild them from the original files. The electronics, PCB, firmware, dock fittings and fit changes are my own.

## License

See [`LICENSE`](LICENSE).

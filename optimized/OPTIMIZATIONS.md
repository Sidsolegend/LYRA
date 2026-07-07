# LYRA — OPTIMIZATIONS.md

Per-change log for the optimized duplicates under `optimized/`. Every change is a NEW
file; no original was modified. Each entry: **what** changed, **why** (with the
original `file:line`), and **how it's better**.

---

## 1. Firmware de-duplication — shared DSP core

**What.** The four sketches (`newlyra_final.ino`, `lyra_calibration_stream_new.ino`,
`lyra_ev3_bridge.ino`, `lyra_collect_serialnew.ino`) each carried their own copy of the
same DSP: `writeMPU/readMPU`, `calibrateGyroBias`, the ZUPT rest re-zero + `DRIFT_CLAMP`
block, `countAboveFloor`/`countAccelSpikes`, the 9-feature extraction, and the classifier.
Extracted into `firmware/lib/lyra_imu.h`, `lyra_features.h`, `lyra_classifier.h`. Each
optimized sketch now differs **only** in its output stage (HID / BLE-stream / EV3-emit /
serial-log).

**Why.** e.g. `calibrateGyroBias` is duplicated at `newlyra_final.ino:167-194`,
`lyra_calibration_stream_new.ino:295-322`, `lyra_ev3_bridge.ino:118-145`,
`lyra_collect_serialnew.ino:89-117`; the ZUPT block at `newlyra_final.ino:470-491` and
three siblings; feature extraction at `newlyra_final.ino:346-368` and three siblings.
~70% of each file was identical. A tweak (e.g. the Day-8 bias fix) had to be hand-ported
four times, and it visibly drifted (the calibration build even shipped a different
`setup()` with no bus recovery).

**Better.** One place to fix the maths, guaranteed identical features across every build
(so the learned thresholds keep meaning the same thing everywhere), and each sketch drops
to ~200 lines that are purely its I/O role. Header-only + `inline` = zero linker friction
in Arduino's single-TU model.

---

## 2. Fixed-Δt sampling + Δt-normalized count features

**What.** Replaced the `delay(10)` at the bottom of every hot loop
(`newlyra_final.ino:507`, `lyra_calibration_stream_new.ino:495`, `lyra_ev3_bridge.ino:428`,
`lyra_collect_serialnew.ino:316`) with a `micros()`-based `SampleClock` that fires on a
true fixed grid (`lyra_features.h`, `SampleClock::due`). The rate-coupled count features
`durationCount` and `spikeCount` are then rescaled from the achieved interval to the
training interval in `extractFeatures()` (`countScale = dtSeconds / DT_TRAIN_S`).

**Why.** `delay(10)` sets the period to *10 ms plus however long the loop body took* —
and the loop body includes BLE `notify()` / serial writes, which vary with load. So the
real sample rate drifted, and since `durationCount`/`spikeCount` are counts over a fixed
60-sample window, their values drifted with it — exactly the features the decision tree
splits on (`stage2`, `newlyra_final.ino:222-232`). It also means an ESP32-C3 running the
loop faster/slower than the ESP32 the tree was trained on would feed it miscalibrated
counts.

**Better.** The interval is now independent of output load (BLE congestion can't stretch
Δt), so the counts are reproducible run-to-run. `countScale == 1.0` at the 10 ms training
rate, so behavior on the reference board is bit-identical and the learned thresholds are
preserved; on a board running a different fixed rate the counts are normalized back to the
reference — portable ESP32 ↔ ESP32-C3.

---

## 3. No Arduino `String` in hot paths

**What.** The per-gesture output paths no longer build `String`s. The classifiers return a
`Gesture` enum (`lyra_classifier.h`) instead of `String` (`gestureName()` is used only for
logging). CSV rows are assembled with a single `snprintf` into a fixed `char[200]`
(`lyra_calibration_stream.ino` `analyzeAndStream`, `lyra_collect_serial.ino`
`analyzeAndPrint`); EV3 events use `snprintf` into `char[48]`
(`lyra_ev3_bridge.ino` `notifyLine`).

**Why.** The originals returned `String` from `classifyHybrid`/`stage2`
(`newlyra_final.ino:219,236`) and compared with `g == "FLICK"` (`:309`), and built the
CSV/event with `String` `+` concatenation (`lyra_calibration_stream_new.ino:404-408`,
`streamRow` `:288`; `lyra_ev3_bridge.ino:314` `String("CUSTOM,")+name`). Every gesture
therefore did multiple heap alloc/free cycles. On a long-running MCU that fragments the
heap and eventually starves BLE buffers — the class of "stops after N reps" hang the
collect build's own comment worries about (`lyra_collect_serialnew.ino:5-9`).

**Better.** The hot path is now allocation-free: enum compares are integer compares, and
`snprintf` writes into a stack buffer. No fragmentation, smaller/faster, and the CSV
byte-format (column count + per-field precision) is preserved. `String` remains only on
genuinely cold paths (serial `@`-command parsing, one-shot BLE config write-back).

---

## 4. Hardened cold-boot bring-up on every build

**What.** All four optimized sketches call the shared
`lyra::mpuBringUp(sda, scl)` (`lyra_imu.h`): settle → `i2cBusRecover` → `Wire.begin` →
full `DEVICE_RESET`/`SIGNAL_PATH_RESET` init with up to 10 retries and a WHO_AM_I sanity
check.

**Why.** Only `newlyra_final.ino` had this (`i2cBusRecover` `:137`, `initMPU` `:151`,
retry loop `:409-424`). The other three did a bare `Wire.begin(21,22)` + single
`writeMPU(0x6B,0x00)` wake with no recovery and no retry —
`lyra_calibration_stream_new.ino:327-331`, `lyra_ev3_bridge.ino:327-331`,
`lyra_collect_serialnew.ino:122-126`. The calibration build is the one the **app onboards
through**, so the least robust bring-up was on the most user-facing path; a clone MPU that
powered up in a bad state (common on cold boot, no EN button on the C3) would stream
garbage into a calibration session.

**Better.** Every build now survives a cold-boot / hung-bus the same way, so onboarding
through the calibration build is as reliable as the daily build. One implementation to
audit, and it emits a clear WHO_AM_I + wiring diagnostic on failure.

---

## 5. Unified classifier — stage-2 tree loadable from NVS

**What.** The stage-2 tree splits are now a `TreeParams` struct
(`lyra_classifier.h`) with the trained constants as defaults, loaded from NVS via
`loadTreeNVS()` in the daily and EV3 builds. The calibration build gains a `T,...`
write-back command that persists them (`lyra_calibration_stream.ino` `handleConfigLine`,
`saveTreeNVS`). NVS keys documented in `README.md`.

**Why.** The original daily build hardcoded the tree (`stage2`,
`newlyra_final.ino:222-232`) and explicitly discarded the app-pushed pinch gate
(`loadConfigNVS`, `:261-262`: *"The pushed pinch gate ('ps') is subsumed by the stage-2
tree… intentionally not applied"*). So a calibration session could only nudge `gf`/`rc`
(the stage-1 gates); the twist/pinch/none decision — where per-user variation actually
lives — was frozen at one subject's fit.

**Better.** Per-user calibration now reaches the decision that matters, without giving up
safety: absent NVS values fall back to the exact trained constants, so an un-calibrated
device behaves identically to the original. The tree is tunable data, not code.

---

## 6. Flutter — floor `std` at match time in `distance()`

**What.** `optimized/app/lib/custom_gesture.dart` floors each `std[j]` to `1e-3` **inside**
`CustomGesture.distance()` (via `kStdFloor`), matching the firmware.

**Why.** The original only floored std at **template-build** time (`fromReps`,
`custom_gesture.dart:107-111`); `distance()` (`:140-148`) divided by `std[j]` with no
guard. A template restored from JSON, or one with a genuinely zero-variance feature,
yields `std[j] == 0` → divide-by-zero → `NaN` → the gesture silently never matches. The
firmware never had this bug — it guards with `sd = t.std[j] > 1e-3f ? t.std[j] : 1e-3f`
(`newlyra_final.ino:289`).

**Better.** The app matcher is now numerically identical to the device matcher and can't
be poisoned by a degenerate stored template — the app-side "test" of a custom gesture
matches what the device will actually do.

---

## 7. Corrected hardware documentation

**What.** `optimized/README.md` documents that the **daily ESP32-C3 SuperMini build uses
SDA = GPIO6 / SCL = GPIO7**, not 21/22.

**Why.** The root `README.md:117` states only "SDA → GPIO21, SCL → GPIO22", but the daily
build actually initializes `Wire.begin(6, 7)` (`newlyra_final.ino:406`, with the inline
note that the big ESP32 used 21/22). A reader wiring a C3 SuperMini from the root README
would wire the wrong pins.

**Better.** The pin table + the "C3 has no EN button → software reset" rationale are now
explicit, and pins are parameters (`mpuBringUp(sda, scl)` / `lyra::PIN_*`) instead of four
independently-hardcoded `Wire.begin` calls.

---

## 8. Runtime hardening — watchdog, reset forensics, I2C fault recovery, power flags

**What.** New shared header `firmware/lib/lyra_system.h`, wired into all four
optimized sketches: (a) task watchdog (8 s, IDF-4/5 compatible) armed after
bring-up and fed each loop; (b) `esp_reset_reason()` report at boot that calls out
**BROWNOUT** and task-WDT resets explicitly; (c) `I2cHealth` + `i2cGuardedRead()` —
after ~25 consecutive failed sensor reads (≈250 ms dead bus) the bus is recovered
and the MPU re-initialized *mid-session*, preserving the gyro zero; torn capture
windows are abandoned, never classified/streamed/logged; (d) `LYRA_OPT_CPU80MHZ`
compile flag + an in-header analysis of the light-sleep / motion-interrupt / BLE
connection-interval options that were deliberately NOT enabled (they change the
validated trigger path — roadmapped, not flag-flipped). The daily build also gains
`superviseLink()`: BLE connect/disconnect transitions are logged and a pending
capture is dropped on link loss.

**Why.** The originals hardened COLD BOOT only. Hours into a session: a wedged
I2C transaction made `loop()` spin forever (`newlyra_final.ino:454` just
`delay(10); return;` per failure), a firmware hang needed a battery pull (no EN
button on the C3), and a brownout reboot was indistinguishable from a normal boot,
hiding battery/wiring problems (EV3.md:155-159 documents a real brownout episode).

**Better.** The device self-heals the two most likely mid-wear faults (bus wedge,
stack hang), and hardware problems (brownout) become one-line diagnoses instead of
ghost bugs. Behavior on the happy path is unchanged.

---

## 9. Flutter — hardened BLE device (`optimized/app/lib/ble_lyra_device.dart`)

**What.** Drop-in duplicate of `app/lib/ble_lyra_device.dart` with five fixes
(A1–A5, header of the file cites original lines): connect() no longer throws into
an uncaught async context (failures land in `connState` + a new `lastError`);
re-entrancy guard (no double-scan / leaked scan subscription); bounded
auto-reconnect (3 attempts, backoff) after an *unexpected* drop — closing the
"connected but dead" calibration stall (app/NOTES.md §9); the always-on
force-flush framing bug removed (original `:116` could split an in-flight row) and
the reassembly buffer bounded; writes serialized with a 25 ms gap so
`syncTo`'s clear+4-template burst can't outrun a WRITE_NR queue; malformed rows
are now logged instead of silently swallowed.

**Why/Better.** These were the top-severity findings of the app audit
(reviews/ENGINEERING_REVIEW.md §A): the original's caller `main.dart:112` had no
try/catch around a throwing `connect()` (:74, :99), and nothing anywhere
reconnected. NOTE: like change #6, this file is inert until copied over the
original (`main.dart` imports the original path) — adoption is a copy +
`flutter analyze` + a 5-line UI change to surface `lastError`.

---

## 10. Bridge — hardened EV3 link (`optimized/bridge/lyra_to_ev3.py`)

**What.** Duplicate of `bridge/lyra_to_ev3.py` with six fixes (B1–B6, file header
cites original lines): remote stdout drained in a thread + wait-for-READY (original
`:63` never read the pipe — latent deadlock + silent command loss); graceful close
that waits for the on-brick `park()` before terminate (original `:79-82` raced it);
PING/PONG heartbeat; serial unplug detection + reconnect with backoff (original
`:161-169` spun silently forever); BLE re-scan loop + bounded reassembly buffer;
personal `user@IP` defaults removed in favor of `LYRA_PI_HOST`/`LYRA_EV3_TARGET`
env vars (original `:228-229`; the EV3 default was a link-local IP that EV3.md:72
says changes every session), which also fixes the garbled `--pi-host` help string.

---

## 11. Research pipeline, figures, tests, docs (this pass)

**What.**
- `research/lyra_ml.py` (in optimized/): extended harness that *imports* the
  original as its engine (zero drift risk) and adds confusion matrices,
  per-held-out-subject LOSO tables, `--markdown` (regenerates paper Tables 1/2 as
  paste-ready Markdown) and `--json`.
- `research/firmware_port.py`: line-faithful Python port of the deployed firmware
  DSP + classifier (deployed constants incl. 422.05 + spike≤2.5) and the
  GTemplate 96-byte NVS blob / ASCII wire formats — the reference model for tests.
- `research/make_figures.py`: 4 PNGs into `research/figures/`, every number
  computed live from the committed CSV (LOSO bars, confusion heatmaps, per-subject
  twist rules-vs-hybrid, feature space with the deployed splits overlaid).
- `tests/`: 29 new tests (38 total, all passing) — feature-extraction edge cases,
  every NONE-rejection branch, stage-1 finality, deployed-tree parity against the
  real CSV, GTemplate blob + wire round-trips.
- `docs/ARCHITECTURE.md` (4 Mermaid diagrams), `docs/DEVELOPER_GUIDE.md`
  (add-a-gesture end-to-end), `README_PROPOSED.md` (drop-in root README),
  `reviews/` (ENGINEERING_REVIEW, ADMISSIONS_REVIEW, ROADMAP, TECH_DEBT, RISKS).

**Key finding surfaced (not silently "fixed"):** the committed harness+data
regenerate the paper's Rules/tree/logistic rows exactly but the hybrid twist as
**83%**, not the paper's 76%, and the deep-branch tree split as 490.1 vs the
deployed 422.05 — see ENGINEERING_REVIEW.md §R1/R2 for the required paper edit.
No original file or number was altered.

---

## Post-review fixes

These are correctness fixes found in a later review pass. Research scripts under
`research/` were **not** duplicated into `optimized/`, so the exact one-line patch is
documented here instead of edited into the original (the original stays the shipped record).

### P1. `research/pinch_separation.py:128` — ZeroDivisionError on an empty log

**What.** Line 128 computes a majority-class baseline:

```python
print(f"(majority-class baseline accuracy: {max(n_p, n_g)/(n_p+n_g)*100:.1f}%)\n")
```

When a log contains **no `PINCH` and no `GARBAGE` rows**, `n_p == n_g == 0`, so
`(n_p+n_g)` is `0` and the script crashes with `ZeroDivisionError` before printing
anything useful.

**Fix (one line).** Guard the denominator — skip the baseline line when there is no
data for it:

```python
# was:
print(f"(majority-class baseline accuracy: {max(n_p, n_g)/(n_p+n_g)*100:.1f}%)\n")
# fixed:
print(f"(majority-class baseline accuracy: {max(n_p, n_g)/(n_p+n_g)*100:.1f}%)\n"
      if (n_p + n_g) else "(no PINCH/GARBAGE rows — baseline n/a)\n")
```

**Why.** A `pinch_separation.py` run on a log that happens to hold only TWIST/FLICK/NONE
windows should report "n/a", not abort. The guard changes nothing for any log that
actually has PINCH or GARBAGE rows.

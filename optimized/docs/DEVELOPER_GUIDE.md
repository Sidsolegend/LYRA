# LYRA — Developer Guide: adding a new gesture end-to-end

This walks the full pipeline — **collect → label → analyze → decide (rules vs
tree vs template) → emit thresholds → flash → verify** — using only what is in
this repo. It is written for the `optimized/` builds (shared `lib/` headers);
the same steps work on the originals with the file names swapped.

Two ways to add a gesture, in increasing order of effort:

| Route | Effort | Reliability | When |
|---|---|---|---|
| **A. Custom template** (app, no reflash of logic) | minutes | moderate | personal shortcut, 1 wearer |
| **B. Built-in class** (dataset + retrained tree) | hours–days | validated | vocabulary change for everyone |

---

## Route A — custom gesture via template matching (no classifier change)

The daily firmware already matches up to 4 user templates whenever the built-in
classifier says NONE *and* the device is armed
(`optimized/firmware/lyra_daily_hid/lyra_daily_hid.ino`, `analyzeAndAct`).

1. Flash `optimized/firmware/lyra_calibration_stream/` (advertises `LYRA-CAL`).
2. In the app: *Custom gestures* → record ~8 reps → pick an action
   (play/pause · next · prev · vol± · mute) → *Test* → *Sync to LYRA*.
   The app computes a per-feature mean/σ template and writes
   `G,<name>,<action>,<m0..m8>,<s0..s8>,<thresh>` to the RX characteristic;
   the firmware persists it to NVS (`gn`, `g0..g3`).
3. Re-flash `optimized/firmware/lyra_daily_hid/` (do **not** erase flash).
4. Arm (double-flick) and perform the gesture. Matching is an RMS z-score
   against the template (`lyra_classifier.h`, `customDistance`), threshold 2.2.

**Constraints to design for:** your gesture must (a) cross the 1.35 g trigger,
(b) NOT look like a flick (energy in one gyro axis ≥700 dps takes the stage-1
path first), and (c) not collide with twist/pinch in the tree — the matcher only
sees windows classified NONE. Test with the app's live tester before syncing.

---

## Route B — a new built-in class (the honest way)

### 1. Collect

Flash `optimized/firmware/lyra_collect_serial/` (serial-only — deliberately no
BLE, so nothing interferes with reps). Open a serial monitor @115200, log to a
file. Protocol per session:

```
@yourname          # sets the subject column
WAVE               # sets the ground-truth label for the next reps
<perform ~20 reps> # each 1.35 g crossing prints one 12-column CSV row
GARBAGE            # then record noise: scratching, typing, reaching, walking
<move naturally for a few minutes>
```

Rules that made the existing dataset defensible — keep them:
- **Fixed default thresholds for everyone.** Never tune per subject during
  collection, or you can no longer measure generalization.
- **Collect GARBAGE from every subject.** The false-positive rate is a headline
  number; it needs real negatives.
- **Multiple subjects.** One hand's data cannot tell you anything about
  generalization; the paper's whole point is LOSO.
- Hold still at boot (gyro zero) and re-run `@zero` if the device was bumped.

Append the rows to a copy of `optimized/research/data_anon/lyra_multisubject_anon.csv` (same 12-column
header; the harness de-duplicates exact repeats and skips `#` comments).

### 2. Analyze — does the gesture separate at all?

```bash
python3 optimized/research/lyra_ml.py yourdata.csv            # tables + confusion
python3 research/pinch_separation.py yourdata.csv             # single-feature stumps
python3 optimized/research/make_figures.py yourdata.csv       # see it in feature space
```

Decision points, in order:

- **Does a single stage-1 style rule separate it across ALL subjects?**
  (like flick: one feature, huge margin, every hand). If yes, add a stage-1
  rule — a new branch in `classifyHybrid` (`optimized/firmware/lib/lyra_classifier.h`)
  — and *do not* involve the tree. Rules that hold across subjects beat learned
  splits at this sample size.
- **Does it separate only in combination with other features?** Retrain the
  stage-2 tree (next step) with the new label included in the residual.
- **Does it not separate?** (best stump ≪ clean, confusion smeared across an
  existing class) — **drop it and write that down.** LYRA already did this once:
  *tap* was confirmed indistinguishable from twist in two independent sessions.
  A documented negative result is worth more than a flaky gesture.
  Check `optimized/research/figures/fig4_feature_space.png` for your data — if
  the new class sits inside the twist cloud, no tree depth will save it.

### 3. Emit the new tree

```bash
python3 research/lyra_ml.py yourdata.csv --depth 4
```

The harness prints LOSO accuracy for rules / tree / logistic / hybrid **and the
stage-2 tree as ready-to-paste C++**. Sanity checks before accepting it:

- LOSO (not training) accuracy is what you quote. If the pooled hybrid numbers
  drop for existing gestures, the new class is stealing their space — revisit.
- Compare depths 3/4/5: if accuracy jumps only at depth 5, you are overfitting
  N subjects, not learning a gesture.
- Re-run `pytest optimized/tests/` — `test_deployed_classifier_on_committed_data`
  pins the qualitative claims (flick ≥99%, hybrid beats rules on twist, FP ≤15%)
  and will fail if your retrain regresses them on the committed data.

### 4. Transcribe thresholds into firmware

Two options in the optimized build:

- **Without reflashing logic (preferred while iterating):** the six stage-2
  splits live in NVS (`tDur`, `tAmean`, `tPgLo`, `tSpike`, `tAstd`, `tPgHi`).
  Push them from the calibration build with one line on the RX characteristic:
  `T,<dur>,<aMean>,<pgLo>,<spike>,<aStd>,<pgHi>`. Note this only re-tunes the
  *existing* tree shape.
- **New class / new tree shape:** paste the emitted C++ into `stage2()` in
  `optimized/firmware/lib/lyra_classifier.h`, add the enum value to `Gesture`
  and `gestureName()`, and map an action in each output stage's `act()`
  (`lyra_daily_hid.ino` → media key; `lyra_ev3_bridge.ino` → event string).
  Update the Python reference (`optimized/research/firmware_port.py`) to match —
  the tests exist precisely to keep C++ and analysis in lock-step.

### 5. Flash + verify

1. Flash `optimized/firmware/lyra_daily_hid/`. **Never "Erase All Flash
   Contents"** (wipes the shared `lyracfg` NVS).
2. Serial monitor: check the boot lines — reset reason, WHO_AM_I, gyro zero,
   `active profile:` values (confirms which thresholds are live).
3. Every window prints `gesture: X (peakGyro=… ratio=… dur=… aStd=…)` — verify
   the features you see match the ranges in your dataset (if they don't, the
   Δt/bias assumptions changed — stop and find out why).
4. Re-run one live labeled mini-session per subject and confirm accuracy is in
   the LOSO ballpark. LOSO predicts what a *new* wearer sees; your own hand
   should do better.

### 6. Update the record

- Append the new data to `optimized/research/data_anon/lyra_multisubject_anon.csv` (the committed data
  must keep regenerating the committed model — that invariant is the project).
- Re-run `optimized/research/lyra_ml.py --markdown` and refresh the paper/README
  tables from its output; re-run `make_figures.py`.
- One paragraph in the paper: what was added, LOSO numbers, and anything that
  got worse. LYRA's credibility comes from reporting the regressions too.

---

## Appendix: things that WILL bite you

| Symptom | Cause | Fix |
|---|---|---|
| WHO_AM_I `0x00`/`0xFF` at boot | dead/hung I²C, wrong pins | C3 uses **SDA=6 / SCL=7**; `mpuBringUp` retries; check 3V3/GND |
| WHO_AM_I `0x70/0x71/0x98` | clone chip | normal — handled |
| Everything classifies NONE | gyro zero corrupted (moved during boot cal) | hold still, send `@zero` |
| durationCount looks inflated | sampling slower than 10 ms (heavy logging) | optimized builds Δt-normalize; on originals reduce serial traffic |
| App sees nothing, serial shows gestures | BLE notify path (subscription / NimBLE 2.x callback signatures) | verify with nRF Connect on `…0003` |
| Templates vanish after flashing | "Erase All Flash Contents" was checked | recollect; never check it |
| Gestures fire on the wrong side | wearing orientation flipped vs signs | flip the two `> 0` direction tests in `analyzeAndAct()` |

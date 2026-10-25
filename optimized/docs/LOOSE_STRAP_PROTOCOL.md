# Loose-strap experiment: protocol and locked predictions

**Locked 2026-10-25, before any data is collected.** Don't edit the predictions after collecting. If
you change the plan, add a dated note below instead. Writing the predictions down first is what lets
the result count as a test.

## Why

The critical-gain model explains why the hybrid survived the breadboard → wrist change: that change
*damped* the accelerometer (×0.68), which moved pinches further inside the tree's pinch boundary
(`accelStd` ≤ 0.692 g). The model also makes a prediction nobody has tested yet. If a mount *raises*
accelerometer variance, the two classifiers should swap roles:
- the hand-set rules' pinch should **recover**, because their gate is a lower bound;
- the hybrid's pinch should eventually **fail**, because its boundary is an upper bound.

## Design

- **People:** 3–5. Ideally include P1–P3, since they already have breadboard and wrist data. Minors
  need guardian consent, as before.
- **Device:** the wrist enclosure running the serial collection build
  (`firmware/lyra_collect_serialnew`). Use the same board as the 10-person session.
- **Conditions:** each person does every gesture under all of these.
  1. `tight`: strap fastened as in the 10-person session (snug, no slip).
  2. `loose`: strap let out until the enclosure can slide and rotate about 1 cm around the wrist.
  3. `vloose` (optional, strongly recommended): looser still, with the enclosure sitting on top of
     the wrist held only by the strap's friction. The predictions below need a large variance
     increase (about ×1.8 or more) to show the hybrid failing, and a merely loose strap may not get
     there.
  4. `rot` (added 2026-10-26, before any collection): strap **tight**, but the enclosure rotated
     about 45–90° around the wrist. This changes **orientation only**.
  5. `hand` (added 2026-10-26, before any collection): strap **tight** on the **back of the hand**,
     where the breadboard sat (loop the strap around the palm). This changes **placement only**.
- **Order:** alternate who starts tight and who starts loose, so fatigue doesn't line up with
  condition.
- **Reps per condition:** at least 15 each of TWIST, PINCH and FLICK, plus 15 GARBAGE (ordinary
  fidgeting, scratching, reaching). That's about 5 minutes per condition.
- **Recording:**
  ```
  python3 research/capture_serial.py --out research/loose_strap_session.csv
  ```
  Then in the serial session send `@P1_tight`, then the label (`PINCH`, …) before each block. Switch
  to `@P1_loose` for the loose block, and so on. The `_tight` / `_loose` / `_vloose` suffix is how the
  analysis tells conditions apart. Hold still and send `@zero` after every strap change.
- **Analysis:**
  ```
  python3 optimized/research/loose_strap.py research/loose_strap_session.csv
  ```
  It compares each of `loose`, `vloose`, `rot` and `hand` with the same person's `tight` data.

## Locked predictions

**H1.** Loosening raises accelerometer variance: pooled median `accelStd` loose/tight gain *k*ₐ > 1.
This is a mechanical assumption, not a model output. If it fails (*k*ₐ ≤ 1), the model predicts
H2–H3 do *not* happen, and that is the result to report.

**H2.** The direction of each classifier's pinch change follows *k*ₐ, as in this table. It comes from
rescaling the existing 10-person wrist data, with no new data used:

| *k*ₐ (loose/tight) | Rules pinch | Hybrid pinch | Rules NONE rejected | Hybrid NONE rejected |
|---|---|---|---|---|
| 1.0 | 12% | 76% | 96% | 95% |
| 1.2 | 35% | 76% | 93% | 95% |
| 1.4 | 63% | 76% | 86% | 95% |
| 1.6 | 76% | 71% | 80% | 95% |
| 1.8 | 81% | 63% | 79% | 95% |
| 2.0 | 83% | 49% | 76% | 96% |
| 2.5 | 83% | 13% | 73% | 98% |

In words:
- any loosening should raise the hand-set rules' pinch accuracy (the counter-intuitive part);
- the hybrid's pinch should hold until about ×1.5, then fall, crossing below the rules around ×1.6;
- the rules should start misfiring on incidental motion (NONE rejection falls).

**H3.** Quantitatively, scaling this session's own tight pinch windows by the observed pinch gain
predicts the fraction the hybrid's pinch boundary keeps on loose windows. On the original data this
method was within 6.5 points on average (E8). Prediction: |error| ≤ 10 points.

**H4.** Twist accuracy changes little for either classifier (within about 10 points). Strap tension
should affect gyro peaks and `durationCount` much less than accelerometer variance.

**H5 (rotation).** Rotating the enclosure leaves the acceleration-magnitude features (`accelStd`,
`peakAccel`, `accelMean`) within ±15% of tight, because acceleration magnitude doesn't depend on
which way the sensor faces. Any change shows up in `ratio` (axis mixing) instead, so pinch accuracy
should barely move for either classifier, while twist and flick may.

**H6 (every condition).** Whatever gains a condition produces, the gains measured from that
condition predict each boundary's outcome by critical gain, and the fraction it keeps by the E8
method, within about 10 points. This is the general test: the model has to work for loosening,
rotation and placement alike, not just in the direction it was built on. The script prints this for
each condition.

## What counts as support or refutation

- **Supports the model:** *k*ₐ > 1 and rules pinch rises (H2 direction), and if *k*ₐ ≥ about 1.8,
  the hybrid pinch falls with H3 within 10 points.
- **Refutes it:** *k*ₐ well above 1.8 but the hybrid's pinch doesn't fall, or the rules' pinch falls
  when *k*ₐ > 1.
- **Inconclusive:** *k*ₐ between 1 and 1.4. Only the rules' rise is testable there, so run `vloose`.

## Notes added after locking

- 2026-10-26, before any data was collected: added the `rot` and `hand` conditions and
  predictions H5–H6, to separate orientation and placement from tightness. H1–H4 are unchanged.
  `loose_strap.py` now compares every condition with the same person's tight data.

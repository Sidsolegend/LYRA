# LYRA: an app-free wrist gesture controller, and what its failures taught me about gesture design

<p class="subtitle"><strong>CREST Gold Award project report</strong></p>

Supporting documents: TIMELINE.docx (plan and time management) ·
RISK_ASSESSMENT.docx (safety) · LYRAmanuscript.docx (full
technical manuscript, currently under review at the *Journal of High
School Science*, JHSS, attached as supporting evidence).

> **Author:** Siddharth Bansal

---

## 1. Aim and objectives

**Aim:** to build a wrist-worn gesture controller that can recognise hand
gestures on a microcontroller and work with any device as a normal
Bluetooth keyboard. I also wanted to see whether it worked reliably on
different people's wrists and on new hardware.

That ended up being a big part of the project. Getting it to work on my
own hand was one thing, but seeing whether it worked on someone else's
hand was another. Testing it on different hardware added another layer
to the problem.

| # | Objective | How I'd know | What happened |
|---|---|---|---|
| O1 | Trustworthy motion data from a cheap IMU | Gyroscope reads ~0 at rest and stays stable without manual drift correction | **Done.** Boot-time zero, re-zeroed whenever the wrist is still (§8.2) |
| O2 | A useful gesture vocabulary | ≥4 gestures separable by measured features, not by eye | **Done, one gesture dropped.** Flick, twist, pinch, double-flick stayed; *tap* didn't (§3) |
| O3 | Recognition entirely on the microcontroller | No phone, cloud, or app needed day to day | **Done.** Daily firmware is a standalone BLE-HID keyboard |
| O4 | Measure generalisation, don't assume it | LOSO across wearers, then accuracy on unseen hardware with new wearers | **Done, and extended.** LOSO (§9.1), a second collection on new hardware (§9.3), a person-by-person check (§9.4), then a refit at N=10 to test the sample-size question directly (§9.5) |
| O5 | Reproducible by someone else | Committed data regenerates the deployed model in one command | **Done.** `research/lyra_ml.py` prints the exact tree compiled into the firmware |

---

## 2. Wider purpose

Hands-free input matters when hands are busy, when looking at a screen
isn't practical, and when fine motor control is limited.

All recognition happens on the wrist. There's no cloud, no required app,
and no motion data leaves the device. This reduces the privacy concerns
that come with collecting and sending continuous motion data.

Along the way I found an accessibility problem I wasn't looking for. One
participant's twist gesture never worked, no matter how I retrained the
classifier, because they can't fully pronate their wrist (§9.3). I
designed the gesture set, so it was possible for some users to be unable
to perform certain gestures. If someone can't physically perform a
gesture, that limitation won't show up clearly in the accuracy results.
The solution is to redesign the gesture rather than keep trying to
improve the recogniser.

---

## 3. Approaches I tried and rejected

I tried four real alternatives before landing on what's deployed now.

Tracking orientation continuously drifted too fast to use: integrating
gyroscope readings to get orientation builds up small per-sample errors
within seconds. Event-triggered windowing, opening a window only when
acceleration crosses 1.35g and keeping no memory between gestures,
avoids that problem instead of trying to correct it.

A single learned model didn't hold up either. A decision tree trained on
all four classes scored 74% on flick under leave-one-subject-out, against
99% for a fixed rule. With three participants there just isn't enough
data for a tree to learn flick patterns that work well across people, and
logistic regression (92% flick) lost to the rule too.

Pure rules got rejected twice, for two different reasons. Fixed
thresholds work well for flick (99%) but do badly on twist (63%) because
the twist/pinch boundary depends on the wearer. That worked on the
original setup, until tested on a redesigned wrist enclosure with ten new
people (§9.3): the same rules performed much worse (pinch 77%→12%, twist
63%→38%). The thresholds were tuned to the breadboard rig's exact
mounting, not the gesture itself.

The hybrid is what got deployed in the end. Each approach worked better
in a different part of the problem. The fixed rules handled flick well
and rejected low-level noise, while the small decision tree was only used
for the twist/pinch boundary. It was trained only on the windows the
rules could not already resolve. The choice came from the comparison
table, not a hunch; if the pure tree had performed better on flick, I
would have used it instead. It later proved to be the more portable part
of the design, which I did not expect before §9.3 (see also §9.4, §9.5,
§11).

A fifth candidate, a **tap** gesture, was dropped after two sessions
showed it was physically indistinguishable from twist in the IMU data.
I'm reporting the dropped feature here instead of just deleting it from
the record.

---

## 4. Plan and rationale

Full detail in `TIMELINE.docx`. Build order: **dataset before classifier**
(so gesture separability was checked with data, which is what let me kill
*tap* in week two); **rules before the learned stage** (so there was a
baseline to compare the learned model against); **enclosure last** (the
case depended on the final board layout, so printing it while the
electronics were still changing would have wasted prints).

The risk this accepts is that physical build work gets squeezed into the
last phase, which is what happened: the enclosure got finished but
battery integration was pushed off and the device stayed USB-C tethered.
The same enclosure was later used for the second data collection in
August.

<p align="center"><img src="/Users/sidsolegend/Desktop/LYRA/case/renders/functional.png" width="380" height="285"></p>
<p class="caption"><em>Figure A. The functional enclosure CAD (<code>case/lyra_case.scad</code>), open. Lower floor for the IMU, upper floor for the ESP32-C3 SuperMini, split for wire pass-throughs.</em></p>

## 5. Time management

The original build ran **June 11 to July 7, 2026**, 27 days, **95
hours** across eight phases (`TIMELINE.docx` has the dated phases and
Gantt): ~82 hours reconstructed from commit and sketch timestamps, plus
~13 hours of soldering, printing, and assembly that don't show up in a
commit log.

A second phase picked back up several weeks later, not as a continuation
of the same sprint: re-assembling the electronics into the redesigned
enclosure on **July 21**, then the second data collection itself (ten
people) on **August 7**, checking that dataset against the firmware's own
physical constraints. That phase is **~1 hour** of hands-on time, bringing
the total to **96 hours**. August also went into preparing the JHSS
manuscript, which I'm leaving out of that total since it's write-up
time, not build or research work.

The plan slipped in two places. **Phase 6 ran alongside Phase 5 instead
of after it**: the EV3 arm bridge was built at the same time as the
classifier evaluation, and three of its bugs were found late because it
was never my main focus those days. **Phase 8 went way over**: the
`min_leaf` discrepancy (§10) surfaced during write-up, not evaluation,
and root-causing it ate most of the final phase.

---

## 6. Resources and people

Across both collections, several people contributed gesture data. Three
(me and two family members) formed the original LOSO group; a fourth
person's data was thrown out as a confound (wrong fixed gyro bias on an
earlier build); a fifth appears flick-only. A second collection on the
redesigned enclosure brought in ten more people, three of whom had also
done the first collection. **Some people in the second collection were
under 18**, and I got parent or guardian consent on top of their own
agreement for each of them (§12, paper §8). Neither cross-wearer nor
cross-hardware generalisation is measurable without people willing to do
this.

**I chose the hardware mainly because it was cheap and small.** An
ESP32-C3 SuperMini (~$3) and a cheap MPU-6050-class IMU clone (it reports
`WHO_AM_I = 0x70`, handled in firmware rather than assumed broken). The
limited hardware meant the classifier had to stay small, which also made
it easier to interpret.

**Reuse and reproducibility.** A LEGO EV3 arm I already had became a
second output target. The enclosure was printed on a Bambu P1S in PLA at
0.12mm. The analysis code is pure Python standard library, so anyone can
run it without setting up an environment, and there's no hidden library
behaviour between the committed data and the published numbers.

---

## 7. Background research

Eight sources back specific claims here; full citations in §15, discussed
fully in paper §2. Wrist-worn recognition from accelerometer/gyroscope
motion alone is established [1], and a single wrist-worn IMU has
separately been shown enough to classify hand and wrist movement with no
finger-mounted sensor at all [2], which is the direct precedent for using
one 6-axis IMU here instead of a glove or ring. Keeping the classifier
tiny follows the TinyML/on-device inference literature [4], and a
published workflow for fitting a compact gesture model onto an
ESP32-class microcontroller specifically [5] matches the constraints of
LYRA's firmware. Stage 2 is CART [6], and combining it
with hand-written rules follows a hybrid approach explored elsewhere [7].
The output layer uses the standard HID over GATT Profile [8], needing no
companion app.

Most relevant to §9.3: accessible smartwatch input for people with
upper-body motor impairments has been studied directly [3], including
that not everyone can physically produce a standard gesture vocabulary.
I didn't discover that fact; I ran into it independently, in my own data,
and can say something specific about what it looks like from inside a
working recogniser.

---

## 8. Method

**Hardware.** ESP32-C3 SuperMini reading an MPU-6050-family IMU over I²C,
100 Hz sampling, accelerometer ±4g, gyroscope ±2000dps.

<p align="center"><img src="/Users/sidsolegend/Desktop/LYRA/lyra-preview.jpeg" width="230" height="307"></p>
<p class="caption"><em>Figure B. The breadboard prototype used for the first collection (§9.1–9.3). Its loose, inconsistent coupling is the physical reason §9.3 and §11 give for why the fixed-rule classifier later fell apart on the redesigned hardware.</em></p>

**Gyro bias (ZUPT).** Every gyroscope reads nonzero at rest. LYRA zeroes
it at boot and re-zeroes opportunistically whenever the wrist is still,
clamped to ±7dps of the last trusted value so a mid-motion reading can't
corrupt it. This works well for an event-triggered device: it needs an
accurate zero when a gesture starts, not continuous orientation tracking.

**Windowing and features.** A window opens at **1.35g** acceleration and
captures 60 samples (~600ms) raw. Nine features per window: `peakGyro`,
an axis-concentration `ratio` (robust to device orientation),
`durationCount`, signed peaks for direction, and
`peakAccel`/`accelMean`/`accelStd`/`spikeCount`. The same code computes
these live and when generating the training CSV, so a learned threshold
means the same thing at train and run time.

**The two-stage classifier.**

```
Stage 1 (fixed rules)                  Stage 2 (CART, depth 4, min_leaf = 3)
─────────────────────                  ──────────────────────────────────────
peakGyro < 220        → NONE           trained ONLY on the stage-1 residual
peakGyro ≥ 700                         (the twist/pinch boundary): training
  AND ratio > 1.20    → FLICK          on flick too causes the overfit in §3
otherwise             → Stage 2
```

Stage 2's splits are printed by the analysis script and pasted straight
into the firmware, not hand-tuned. Every threshold is overridable from
non-volatile storage. The firmware itself is byte-identical across both
data collections, nothing was retuned between them, and that's what
makes the §9.3 comparison fair.

**Arm/disarm.** Gestures fire only while armed (a double-flick within
1.4s). This is what prevents most false positives: pinch and vigorous
scratching aren't separable at the feature level, so the fix has to come
from interaction design rather than a tighter threshold (paper §6.2).

**Evaluation.** Leave-one-subject-out across the three original
participants; a random split would let the classifier memorise one
person's motion signature and hide the anatomy-limited finding entirely.
The cross-hardware test (§9.3, §9.4) used the exact classifier trained on
those three, never retrained, under fixed default thresholds throughout.

---

## 9. Results

### 9.1 Pooled LOSO, three complete subjects (419 labelled windows)

| Classifier | Pinch | Flick | Twist | False-positive |
|---|---|---|---|---|
| Rules only | 76% | 99% | 63% | 7% |
| Decision tree (all classes) | 73% | 74% | 79% | 10% |
| Logistic regression | 77% | 92% | 75% | 9% |
| **Hybrid (deployed)** | **79%** | **99%** | **76%** | **10%** |

The hybrid wins or ties on every gesture. The pure tree's 74% on flick
showed why the learned stage should only be used where the rules
struggled.

<p align="center"><img src="/Users/sidsolegend/Desktop/LYRA/optimized/paper/submission_figures/figure3.png" width="380" height="300"></p>
<p class="caption"><em>Figure D. Per-gesture accuracy before (rules only) and after (deployed hybrid), pooled over the three complete subjects, from the manuscript (Figure 3).</em></p>

**Reproducibility:** `python3 research/lyra_ml.py data/lyra_multisubject.csv`
regenerates the tree as C++, diffable against the firmware's `stage2()`.
A Python port of the DSP/classifier logic (`research/firmware_port.py`)
checks the analysis against the firmware's own physical constraints.

### 9.2 Recognition-limited vs anatomy-limited failure

Per-person twist accuracy under rules alone swings wildly: 91%, 58%, 19%.
Pooled accuracy hides this. Breaking it down after the hybrid correction
shows two different causes:

- **Recognition-limited:** threshold rigidity. One person's twist recall
  jumps 58%→100% under the hybrid; the gesture was there, the fixed
  threshold was just wrong for that wrist.
- **Anatomy-limited:** one person can't fully pronate their wrist. Twist
  only moves 19%→23%; the rotational energy a classifier needs was never
  produced, because the motion itself was never performed.

No retraining fixes the second case, and pooled numbers alone would never
have told me these two cases were different.

### 9.3 Cross-hardware generalisation (N=10)

A later enclosure fits the wrist like a bracelet, unlike the loose
breadboard-on-a-hand setup in §9.1–9.2. Ten people took part, three
repeats from the first collection (§9.4). Full feature vectors were kept
for this session, so I ran the *exact same two classifiers* directly on
the new hardware's raw features myself, computed fresh instead of
trusting a logged column from either collection. So the only thing
actually changing between these two columns is the mounting.

| Metric | Rules, breadboard (N=3) | Rules, wrist (N=10) | Hybrid, breadboard (N=3, LOSO) | Hybrid, wrist (N=10) |
|---|---|---|---|---|
| Twist | 63.1% [53.5–71.8] (n=103) | **38.2%** [32.3–44.5] (n=238) | 76% (n=103) | **76.1%** [70.2–81.0] (n=238) |
| Pinch | 76.9% [66.4–84.9] (n=78) | **12.2%** [8.7–16.8] (n=254) | 79% (n=78) | **76.4%** [70.8–81.2] (n=254) |
| Flick | 99.2% [95.4–99.9] (n=119) | 98.8% [96.5–99.6] (n=250) | 99% (n=119) | 98.8% [96.5–99.6] (n=250) |
| False-positive | 6.9% [3.4–13.6] (7/101) | 3.9% [2.1–7.0] (10/258) | 10% (n=101) | 5.0% [3.0–8.4] (13/258) |

Bracketed ranges are Wilson 95% confidence intervals; the two breadboard
hybrid cells reproduce §9.1's pooled LOSO numbers, which weren't kept at
the per-fold level so there's no interval to compute for them.

**Fixed rules don't survive the hardware change**
(pinch 77%→12%, twist 63%→38%): they compare raw magnitudes against fixed
cutoffs tuned to the breadboard's coupling, and the new mounting shifts
those magnitudes enough to break them (§11). **The deployed hybrid, never
retrained, reproduces its original accuracy almost exactly** on ten new
people and a different mounting (z=0.06, p=0.95, no detectable
difference). **Flick stays at ceiling under both** (98.8–99.2%). The
difference between the rules and hybrid on the new hardware was large
(z=8.3 twist, z=14.6 pinch, both p<0.0001).

**The learned stage-2 tree, not the fixed rules, is what makes
recognition portable across a hardware change**, the opposite of what I
assumed going in. One caveat on the ten people: only three are directly
comparable to the original three (§9.4). The other seven changed both the
hardware and the cohort at the same time, so the three-person comparison
is stronger evidence.

<p align="center"><img src="/Users/sidsolegend/Desktop/LYRA/lyra-enclosure.jpeg" width="240" height="519"></p>
<p class="caption"><em>Figure C. The finished wrist-mounted enclosure (v2), worn during the second collection, a proper bracelet fit rather than a breadboard strapped to the wrist.</em></p>

### 9.4 Checking it person by person, not just as a group

Three people, the same three from the original LOSO group, did both
collections: P1/P2/P3 in the wrist-mounted set, A/B/C originally. For
these three only, I can hold the person fixed and change only the
hardware.

| Person | Gesture | Rules, breadboard | Rules, wrist | Hybrid, breadboard | Hybrid, wrist |
|---|---|---|---|---|---|
| A | Twist | 91.3% [79.7–96.6] (42/46) | 36.0% [20.2–55.5] (9/25) | 100.0% [92.3–100.0] (46/46) | 84.0% [65.3–93.6] (21/25) |
| A | Pinch | 83.9% [67.4–92.9] (26/31) | 17.6% [6.2–41.0] (3/17) | 93.5% [79.3–98.2] (29/31) | 82.4% [59.0–93.8] (14/17) |
| B | Twist | 58.1% [40.8–73.6] (18/31) | 36.4% [19.7–57.0] (8/22) | 100.0% [89.0–100.0] (31/31) | 90.9% [72.2–97.5] (20/22) |
| B | Pinch | 76.9% [57.9–89.0] (20/26) | 10.5% [4.2–24.1] (4/38) | 88.5% [71.0–96.0] (23/26) | 71.1% [55.2–83.0] (27/38) |
| C | Twist | 19.2% [8.5–37.9] (5/26) | **53.1%** [36.4–69.1] (17/32) | 76.9% [57.9–89.0] (20/26) | 81.2% [64.7–91.1] (26/32) |
| C | Pinch | 66.7% [45.4–82.8] (14/21) | 4.8% [0.8–22.7] (1/21) | 85.7% [65.4–95.0] (18/21) | 66.7% [45.4–82.8] (14/21) |

The §9.3 pattern holds with cohort fixed: in five of six rows the hybrid
loses far less than the rules under the exact same mounting change for
the exact same person. What I wasn't expecting is participant C, the
anatomy-limited person from §9.2, who is the one exception, and it
changed in the direction I would expect from the explanation in §11.
Their
rules-only twist recall goes *up*, 19.2%→53.1%, the single biggest change
in the table. This is one data point, not proof: it can't separate a real
anatomical effect from session-to-session variation, and it doesn't
generalise to other untested wearers.

### 9.5 Refitting the tree at N=10, to check the overfitting story directly

§3 and §9.1 both rest on a claim: the pure tree's 74% flick score at N=3
is a small-sample overfit, not a real property of trees for this gesture.
I went back and checked that claim instead of just asserting it, refitting
both a pure tree and the hybrid from scratch, LOSO, on the ten-person
wrist dataset instead of the original three.

**Table.** Stage-2 tree and hybrid, refit and LOSO-evaluated on the N=10
wrist dataset, next to the deployed (N=3-fit, never retrained) hybrid's
wrist-data accuracy from §9.3.

| Classifier | Pinch | Flick | Twist | False-positive |
|---|---|---|---|---|
| Pure tree, refit at N=10 | 73.6% [67.9–78.7] (187/254) | 96.8% [93.8–98.4] (242/250) | 74.4% [68.5–79.5] (177/238) | 9.7% [6.6–13.9] (25/258) |
| Hybrid, refit at N=10 | 76.8% [71.2–81.5] (195/254) | 98.8% [96.5–99.6] (247/250) | 75.6% [69.8–80.6] (180/238) | 7.0% [4.5–10.8] (18/258) |
| **Hybrid, deployed** (from §9.3) | **76.4%** [70.8–81.2] | **98.8%** [96.5–99.6] | **76.1%** [70.2–81.0] | **5.0%** [3.0–8.4] |

<p align="center"><img src="/Users/sidsolegend/Desktop/LYRA/optimized/paper/submission_figures/figure2.png" width="380" height="285"></p>
<p class="caption"><em>Figure E. Pure-tree LOSO accuracy per gesture vs. tree depth, from the manuscript (Figure 2). Flick drops off a cliff past depth 1 and settles around 74% at N=3; at N=10 (table above) that same pure tree's flick score recovers to 96.8%, small-sample overfitting, not something wrong with trees as a method here.</em></p>

The pure tree's flick score, which collapsed to 74% at N=3, recovers to
96.8% at N=10, close to the 99% rules baseline, stronger evidence for the
§3 overfitting explanation rather than just an inference. Refitting the
twist/pinch tree at ten subjects doesn't measurably beat the tree already
deployed, though: every refit number sits inside the deployed hybrid's
confidence interval, so there's no detectable gain from the extra data at
this scale, only a small drop in false positives.

The limitation here is that the only N=10 dataset I have is the
wrist-mounted one, so refitting at N=10 also means refitting on
different hardware. More data and a different mounting happened at the
same time, and I don't have the data to separate them. §13.4's first
planned improvement is done, but only partly: this answers the
sample-size question, not the mounting question.

---

## 10. Problems I ran into and actually fixed

Three separate firmware bugs came down to one root cause. An I²C hang hit
three of four firmware builds, all calling `Wire.begin(21, 22)`, pins the
C3 SuperMini doesn't expose. The companion app silently stopped receiving
data after a disconnect (a connection-state stream existed but nothing
subscribed to it). The EV3 bridge could deadlock, never draining the
remote process's stdout. Each bug was invisible in the configuration I
tested most often. The fixes therefore made the failures observable
rather than simply less likely: a shared pin constant, a `lastError`
field with backoff, and a drain thread with a heartbeat.

Writing up the results surfaced a discrepancy I had to run down. A number
in my draft (76% twist, split point 422.05) disagreed with what my
analysis script printed (83%, 490.1). Rather than assume the draft was
stale, I swept the `min_leaf` hyperparameter and found the script's
default (4) didn't match what the deployed tree was actually built with
(3); at `min_leaf=3` it reproduces the paper exactly, corroborated against
a firmware comment. No published number was wrong, the script just needed
a documented flag. From then on I checked every number against the
original data or code that produced it instead of trusting what was
already written down.

---

## 11. Creative thinking

I treated the classifier problem as architectural instead of "collect
more data or scale up the model," since neither of those was really
available to me (hard to recruit participants, $3 microcontroller). I
ended up using two techniques, with each one handling the part of the
problem where it performed best. Orientation drift wasn't filtered
better, it was designed out; false
positives weren't fixed with a tighter threshold, but with an
interaction, once the data showed pinch and scratching aren't separable
at the feature level.

I'd assumed the fixed rules were the more reliable, conservative half of
the design and the tree was the risky part, and §9.3 showed the opposite.
Rules compare *absolute* magnitudes tied to one physical mounting, while
the tree's interacting splits capture something closer to a gesture's
*shape*, which holds up better under a mounting change (paper §6.4). §9.4's
person-by-person check, including participant C's reversal, backs this
up at a smaller scale. A classifier looking simple isn't the same as it
being portable, and building a second piece of hardware is what actually
showed me that, not anything I could have worked out in advance.

<p align="center"><img src="/Users/sidsolegend/Desktop/LYRA/optimized/paper/submission_figures/figure4.jpg" width="420" height="230"></p>
<p class="caption"><em>Figure F. The two mounts side by side, from the manuscript (Figure 4). (A) The breadboard rig, held against the wrist only by friction and the wiring, no fixed orientation. (B) The finished enclosure, closed around the wrist like a watch strap. This is the physical difference behind why the fixed rules' absolute-magnitude thresholds broke on the new hardware while the tree's splits didn't.</em></p>

---

## 12. Ethics and safety

**Ethics.** Gesture data was collected from volunteers (myself, family,
friends) across two sessions, described fully in §6. No personal
information, audio, or video was collected; everyone is identified only
by an anonymised code. Everyone gave informed consent; **some people in
the second collection were under 18, and I got parent or guardian consent
on top of their own agreement for each of them.** When a participant
couldn't produce a clean twist, I recorded this rather than trying to
improve the participant's performance, even though it meant the accuracy
was lower. This is what allowed me to identify the anatomy-related
limitation in §9.2.

**Safety.** A full hazard register is in `RISK_ASSESSMENT.docx`, covering
electrical/battery, thermal/skin contact, workshop hazards, and
participant risks including the minors above. The battery hazards don't
apply to the device as built, it's USB-C tethered with no cell in the
enclosure; those controls are preconditions for a future battery variant,
not a description of the current state. Multi-day skin contact is
untested and listed honestly as an open limitation.

---

## 13. Conclusions, what it means, and what I'd do differently

### 13.1 Conclusions
On the three-person LOSO test, the two-stage hybrid recogniser performed
better across wearers than either fixed rules or a learned model alone
(79% pinch, 99% flick, 76% twist). All five objectives were met, O2
by *removing* a gesture, and O4 well beyond plan: a second collection on
redesigned hardware reproduced the deployed classifier's accuracy almost
exactly, confirmed person-by-person for three of them (§9.3, §9.4), while
the fixed-rule baseline collapsed under the same test. Refitting the tree
from scratch at N=10 (§9.5) gave me a way to test whether the original
overfitting explanation was correct. With three
complete participants the first collection's numbers are directional, and
the ten-person comparison isn't fully controlled either. Both limit what
I can actually claim from this work.

### 13.2 What this actually means
Pooled accuracy hides the failures that matter most in wearables.
Per-person results separated a fixable recognition failure from an
unfixable anatomical one; no aggregate metric would have shown that a
wearer can physically be unable to perform a gesture at all.

A classifier looking simple isn't the same as it being portable. My
assumption that hand-written rules were the safe choice and a learned
model the risky one was tested against a real hardware change and turned
out backwards. This showed me that being simple and interpretable does
not necessarily make a classifier more portable.

The same idea also applies to privacy: if the data never leaves the
device, there is less risk of it being collected or mishandled
elsewhere.

### 13.3 How my decisions actually changed the outcome
Choosing LOSO over a random split decided what the project could even
discover; a random split would have hidden the anatomy-limited finding
entirely. Flick stayed at 99% in the deployed hybrid, while the pure tree
scored 74%, which supported keeping the learned stage confined to the
twist/pinch boundary instead of using it for everything. The interaction
gate exists
because I accepted a result I didn't love: pinch and scratching aren't
separable at the feature level. Instead of tuning a threshold until it
looked solved, I changed the interaction. And §9.3's comparison holds up because I checked raw
features against firmware constraints before trusting them, so that
table is built on data I verified myself. In each case, I changed the
design based on what the data showed rather than what I originally
expected.

### 13.4 What I learnt, and what I'd do differently
Handling gyro bias taught me a sensor's zero point isn't calibrated once
and forgotten, it drifts, and the fix has to match real use. Feature
engineering taught me one well-chosen feature (the axis-concentration
`ratio`) can outweigh several weak ones. Decision trees taught me what
overfitting actually looks like on a small dataset: flick accuracy
dropping from 99% with the fixed rule to 74% with the pure tree. The
biggest
lesson was how much the validation method affects what the results
actually show. A random split would have hidden the anatomy-limited
finding completely. The second collection also showed me that
generalising across people and generalising across hardware are separate
problems. I had originally treated them as if they were the same.

Four improvements, in priority order: **(1)** refit and LOSO-evaluate the
stage-2 tree at N=10, now done in §9.5 and confirming the flick
overfitting was real, but that refit reused the wrist-mounted data, so a
refit on the *original* breadboard mounting at N=10 is still needed to
isolate sample size from hardware; **(2)** run a proper paired
within-subject collection beyond the current triad, especially with more
anatomy-limited participants like C; **(3)** regenerate every claimed
number the moment it's claimed, the discipline that caught both
discrepancies in §10, but built into each phase by default rather than
saved for a late audit; **(4)** test under conditions real daily wear involves, grip
angle, walking, multi-day wear, none of which has been tested here.

---

## 14. Criteria map

| # | Criterion | Where it's covered |
|---|---|---|
| 1.1 | Clear aim, broken into objectives | §1, the O1–O5 table |
| 1.2 | Wider purpose | §2 |
| 1.3 | Range of approaches identified | §3, four alternatives, three rejected on evidence (one twice) |
| 1.4 | Plan described, with rationale | §4; `TIMELINE.docx` §1 |
| 1.5 | Time planned and organised well | §5; `TIMELINE.docx` §2–4 (dated phases + Gantt) |
| 2.1 | Good use of materials and people | §6 |
| 2.2 | Research and referencing | §7, §15; paper §2 |
| 3.1 | Logical conclusions + wider implications | §13.1, §13.2 |
| 3.2 | How actions and decisions affected the outcome | §13.3 |
| 3.3 | What was learnt, and improvements | §13.4 |
| 4.1 | Understanding of the science | §8 |
| 4.2 | Ethical and safety decisions, incl. risk assessment | §12; `RISK_ASSESSMENT.docx` |
| 4.3 | Creative thinking | §11 |
| 4.4 | Problems identified and overcome | §10 |
| 4.5 | Explained clearly | This report throughout |

---

## 15. References

[1] H. Wen, J. Ramos Rojas, and A. K. Dey, "Serendipity: Finger Gesture Recognition using an Off-the-Shelf Smartwatch," *Proc. CHI*, 2016.

[2] S. Okita, R. Yakunin, J. Korrapati, M. Ibrahim, D. Schwerz de Lucena, V. Chan, and D. J. Reinkensmeyer, "Counting Finger and Wrist Movements Using Only a Wrist-Worn, Inertial Measurement Unit: Toward Practical Wearable Sensing for Hand-Related Healthcare Applications," *Sensors*, vol. 23, no. 12, art. 5690, 2023.

[3] M. Malu, P. Chundury, and L. Findlater, "Exploring Accessible Smartwatch Interactions for People with Upper Body Motor Impairments," *Proc. CHI*, 2018.

[4] S. Heydari and Q. H. Mahmoud, "Tiny Machine Learning and On-Device Inference: A Survey of Applications, Challenges, and Future Directions," 2025.

[5] Y. Xu, C. Zhu, and Y. Wang, "A Generalized TinyML Workflow for Energy-Efficient Hand Gesture Recognition on ESP32S3," *Proc. ICAICE*, 2025.

[6] L. Breiman, J. H. Friedman, R. A. Olshen, and C. J. Stone, *Classification and Regression Trees*. Wadsworth, 1984.

[7] L. Jiao, H. Ma, and Q. Pan, "Hybrid Rule-Based Classification by Integrating Expert Knowledge and Data," 2022.

[8] Bluetooth SIG, *HID over GATT Profile (HOGP), Bluetooth Profile Specification*, version 1.0, 2015.

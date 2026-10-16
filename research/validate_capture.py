#!/usr/bin/env python3
"""
validate_capture.py - is this file real device output?

The device classifier is a deterministic function of the feature columns, so a
genuine capture can be replayed exactly: recompute `classified` from the
features and it must match. Real data reproduces at ~100%. Anything that has
been retyped, converted by a language model, or generated will not.

Also checks the physical constraints that no threshold setting can bend:
  * durationCount and spikeCount are counted inside a 60-sample window
  * peakGyro below the noise floor must classify as NONE
  * values clustered on the classifier thresholds (a sign of data fitted to
    the rules rather than measured)

Usage:
    python3 research/validate_capture.py research/session_10subj.csv
"""

import csv
import os
import sys
from collections import Counter

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "..", "optimized", "research"))
import firmware_port as fw            # noqa: E402

FEATS = ["peakGyro", "ratio", "durationCount", "peakAccel",
         "accelMean", "accelStd", "spikeCount", "gySigned", "gzSigned"]

# values sitting within a hair of a decision threshold: measured data does not
# land on these repeatedly, data fitted to the rules does.
THRESHOLD_HUGGERS = {
    "peakGyro": {"215.0", "220.5", "695.0", "700.0", "720.0"},
    "ratio":    {"1.15", "1.2", "1.25"},
    "accelStd": {"0.4", "0.43"},
}


def norm(label):
    return "NONE" if label.upper() == "GARBAGE" else label.upper()


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    path = sys.argv[1]
    rows = list(csv.DictReader(open(path)))
    if not rows:
        sys.exit("empty file")

    n = len(rows)
    print(f"file : {path}")
    print(f"rows : {n}")
    print(f"subj : {dict(sorted(Counter(r['subject'] for r in rows).items()))}")
    print(f"label: {dict(Counter(r['label'] for r in rows))}")
    print()

    fails = []

    # ---- 1. the decisive test: replay the firmware classifier ---------------
    match = 0
    for r in rows:
        f = {k: float(r[k]) for k in FEATS}
        if fw.classify_fast(f) == norm(r["classified"]):
            match += 1
    pct = 100 * match / n
    verdict = "PASS" if pct >= 99 else "FAIL"
    print(f"[{verdict}] classified column reproduces from features: {pct:.1f}%  ({match}/{n})")
    print(f"         real captures sit at ~100%. Below 99% means the rows do not")
    print(f"         correspond to their own feature values.")
    if pct < 99:
        fails.append("classifier replay")
    print()

    # ---- 2. window-length constraint ---------------------------------------
    over = [r for r in rows if not 0 <= float(r["durationCount"]) <= fw.WINDOW]
    verdict = "PASS" if not over else "FAIL"
    print(f"[{verdict}] durationCount within the {fw.WINDOW}-sample window: "
          f"{n - len(over)}/{n}")
    if over:
        fails.append("window length")
        for r in over[:3]:
            print(f"         subj={r['subject']} {r['label']} "
                  f"durationCount={r['durationCount']}")
    print()

    # ---- 3. noise-floor constraint -----------------------------------------
    viol = [r for r in rows
            if float(r["peakGyro"]) < fw.GYRO_FLOOR and norm(r["classified"]) != "NONE"]
    verdict = "PASS" if not viol else "FAIL"
    print(f"[{verdict}] sub-floor rows correctly rejected as NONE: {n - len(viol)}/{n}")
    if viol:
        fails.append("noise floor")
        for r in viol[:3]:
            print(f"         subj={r['subject']} {r['label']} "
                  f"peakGyro={r['peakGyro']} -> {r['classified']}")
    print()

    # ---- 4. threshold-hugging values ---------------------------------------
    hug = [r for r in rows
           if any(r[c] in v for c, v in THRESHOLD_HUGGERS.items())]
    pct_hug = 100 * len(hug) / n
    verdict = "PASS" if pct_hug < 2 else "FAIL"
    print(f"[{verdict}] rows pinned to a decision threshold: {len(hug)}/{n} ({pct_hug:.1f}%)")
    print(f"         a real IMU lands on these by chance almost never.")
    if pct_hug >= 2:
        fails.append("threshold hugging")
        worst = Counter()
        for r in hug:
            for c, v in THRESHOLD_HUGGERS.items():
                if r[c] in v:
                    worst[f"{c}={r[c]}"] += 1
        print(f"         most repeated: {dict(worst.most_common(5))}")
    print()

    # ---- 5. duplicate rows --------------------------------------------------
    full = [tuple(r.values()) for r in rows]
    dupes = n - len(set(full))
    verdict = "PASS" if dupes == 0 else "WARN"
    print(f"[{verdict}] duplicate rows: {dupes}")
    print()

    print("=" * 62)
    if fails:
        print("VERDICT: NOT USABLE.  failed: " + ", ".join(fails))
        print("This file is not raw device output. Do not put it in the paper.")
        sys.exit(1)
    print("VERDICT: consistent with genuine device output.")


if __name__ == "__main__":
    main()

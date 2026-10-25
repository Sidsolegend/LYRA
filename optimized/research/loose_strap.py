#!/usr/bin/env python3
"""
loose_strap.py — analyse the strap/placement experiment (paper §6.2's prediction).

The critical-gain model says the deployed hybrid survived breadboard -> wrist
because that change DAMPED the signal, and that its pinch boundary (an upper
bound, accelStd <= 0.692, k* = 1.47) should fail if a mount instead RAISES
accelerometer variance. A loose strap is the cheapest way to raise it. This
script tests that, using only the new session's data.

Data: one CSV from research/capture_serial.py, same 12 columns as before. Tag
the condition in the subject name: "<person>_<condition>" with condition one of
tight (baseline), loose, vloose, rot (tight, enclosure rotated around the
wrist) or hand (tight, on the back of the hand). Every other condition is
compared with the same person's tight data.

Predictions (locked in optimized/docs/LOOSE_STRAP_PROTOCOL.md before collection):
  H1  Loose raises accelerometer variance: pooled accelStd gain loose/tight > 1.
  H2  Hybrid pinch accuracy falls loose vs tight; rules pinch does not fall.
  H3  Scaling the TIGHT pinch windows by the observed gain predicts the
      fraction the hybrid's pinch boundary keeps on LOOSE windows (E8 method).
  H4  Twist barely moves for either classifier under loosening (gyro
      amplitude and durationCount should change little with strap tension).
  H5  Rotation (rot) leaves the acceleration-magnitude features (accelStd,
      peakAccel, accelMean) within +-15%, because magnitude does not depend on
      orientation; any change shows up in `ratio` instead.
  H6  For every condition, the gains measured on that condition predict
      each boundary's fail/hold (critical gain) and, with the E8 method, the
      fraction it keeps.

Usage:
  python3 optimized/research/loose_strap.py research/loose_strap_session.csv
"""

import argparse
import math
import os
import statistics as st
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.abspath(os.path.join(_HERE, "..", ".."))
sys.path.insert(0, os.path.join(_ROOT, "research"))
sys.path.append(_HERE)

import lyra_ml as core            # noqa: E402
import firmware_port as fw        # noqa: E402
from mechanism import wilson, acc  # noqa: E402

GESTURES = ("TWIST", "PINCH", "FLICK", "NONE")
PINCH_CAP = fw.TREE["aStdSplit"]   # the hybrid's pinch upper bound, 0.692 g


CONDITIONS = ("tight", "loose", "vloose", "rot", "hand")
GESTURES = ("TWIST", "PINCH", "FLICK", "NONE")
# The four boundaries that carry the paper's result.
BOUNDARIES = [
    ("rules separator", "peakGyro", 700.0, "TWIST", ">="),
    ("rules pinch gate", "accelStd", 0.40, "PINCH", ">="),
    ("tree root, twist side", "durationCount", fw.TREE["durSplit"], "TWIST", ">"),
    ("tree pinch cap", "accelStd", fw.TREE["aStdSplit"], "PINCH", "<="),
]


def load(path):
    rows, _ = core.load(path)
    out = []
    for r in rows:
        person, _, cond = r["subject"].rpartition("_")
        if cond.lower() not in CONDITIONS or not person:
            continue
        x = dict(r)
        x["person"], x["cond"] = person, cond.lower()
        x["absGy"], x["absGz"] = abs(r["gySigned"]), abs(r["gzSigned"])
        out.append(x)
    return out


def two_prop_p(k1, n1, k2, n2):
    """Two-sided two-proportion z-test p-value."""
    p = (k1 + k2) / (n1 + n2)
    se = math.sqrt(p * (1 - p) * (1 / n1 + 1 / n2)) if 0 < p < 1 else 0
    if se == 0:
        return 1.0
    z = (k1 / n1 - k2 / n2) / se
    return math.erfc(abs(z) / math.sqrt(2))


def sign_p(k, n):
    tail = sum(math.comb(n, i) for i in range(k, n + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def med(rows, f, g=None):
    v = [r[f] for r in rows if g is None or r["truth"] == g]
    return st.median(v) if v else float("nan")


def compare(tight, other, cond):
    people = sorted(set(r["person"] for r in other) & set(r["person"] for r in tight))
    tight = [r for r in tight if r["person"] in people]
    print(f"\n################ {cond} vs tight ({len(people)} people, "
          f"{len(tight)} tight / {len(other)} {cond} windows) ################")

    print("\n  Gains (median, condition / tight), per class:")
    for g in ("TWIST", "PINCH", "FLICK"):
        print(f"    {g.lower():6s} " + "  ".join(
            f"{f} x{med(other, f, g) / med(tight, f, g):.2f}"
            for f in ("accelStd", "peakAccel", "accelMean", "peakGyro", "durationCount", "ratio")))
    ka = med(other, "accelStd") / med(tight, "accelStd")
    print(f"    label-free (all windows): accelStd x{ka:.2f}, "
          f"peakGyro x{med(other, 'peakGyro') / med(tight, 'peakGyro'):.2f}")
    if cond in ("loose", "vloose"):
        print(f"    H1 (variance rises): {'SUPPORTED' if ka > 1 else 'NOT supported'}")
    if cond == "rot":
        ok = all(abs(med(other, f, g) / med(tight, f, g) - 1) <= 0.15
                 for f in ("accelStd", "peakAccel", "accelMean") for g in ("TWIST", "PINCH", "FLICK"))
        print(f"    H5 (magnitude features within +-15%): {'SUPPORTED' if ok else 'NOT supported'}")

    print("\n  Accuracy (Wilson 95% CI), and two-proportion p vs tight:")
    for name, clf in (("rules", fw.classify_fast), ("hybrid", fw.classify_hybrid)):
        for g in GESTURES:
            a = [r for r in tight if r["truth"] == g]
            b = [r for r in other if r["truth"] == g]
            if not a or not b:
                continue
            k1, k2 = sum(clf(r) == g for r in a), sum(clf(r) == g for r in b)
            lo1, hi1 = wilson(k1, len(a))
            lo2, hi2 = wilson(k2, len(b))
            print(f"    {name:6s} {g.lower():6s} tight {100*k1/len(a):5.1f}% [{100*lo1:.0f}-{100*hi1:.0f}]"
                  f"  {cond} {100*k2/len(b):5.1f}% [{100*lo2:.0f}-{100*hi2:.0f}]"
                  f"  p = {two_prop_p(k1, len(a), k2, len(b)):.4f}")

    if cond in ("loose", "vloose"):
        down = up = counted = 0
        for p in people:
            t = [r for r in tight if r["person"] == p]
            o = [r for r in other if r["person"] == p]
            if any(r["truth"] == "PINCH" for r in t) and any(r["truth"] == "PINCH" for r in o):
                counted += 1
                h0, h1 = acc(t, fw.classify_hybrid, "PINCH"), acc(o, fw.classify_hybrid, "PINCH")
                r0, r1 = acc(t, fw.classify_fast, "PINCH"), acc(o, fw.classify_fast, "PINCH")
                down += h1 < h0
                up += r1 > r0
                print(f"    {p}: hybrid pinch {100*h0:.0f}% -> {100*h1:.0f}%,"
                      f" rules pinch {100*r0:.0f}% -> {100*r1:.0f}%")
        if counted:
            print(f"    rules pinch rose for {up}/{counted} (sign p = {sign_p(up, counted):.3f});"
                  f" hybrid pinch fell for {down}/{counted} (sign p = {sign_p(down, counted):.3f})")

    print("\n  H6: critical gain and E8 prediction per boundary (gains from this condition; k* relative to this session's tight data):")
    for name, f, thr, g, side in BOUNDARIES:
        keep = (lambda v: v >= thr) if side in (">=", ">") else (lambda v: v <= thr)
        tv = [r[f] for r in tight if r["truth"] == g]
        ov = [r[f] for r in other if r["truth"] == g]
        if not tv or not ov:
            continue
        k = st.median(ov) / st.median(tv)
        k_star = thr / st.median(tv)
        fails = k < k_star if side in (">=", ">") else k > k_star
        pred = sum(keep(v * k) for v in tv) / len(tv)
        kept_t = sum(keep(v) for v in tv) / len(tv)
        kept_o = sum(keep(v) for v in ov) / len(ov)
        print(f"    {name:22s} k*={k_star:.2f} gain={k:.2f} -> class median {'LOST' if fails else 'kept'};"
              f" kept {100*kept_t:.0f}% -> {100*kept_o:.0f}% (E8 predicted {100*pred:.0f}%,"
              f" |error| {100*abs(pred-kept_o):.0f} points)")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("csv")
    args = ap.parse_args()
    rows = load(args.csv)
    tight = [r for r in rows if r["cond"] == "tight"]
    if not tight:
        sys.exit("no rows tagged <person>_tight")
    for cond in CONDITIONS[1:]:
        other = [r for r in rows if r["cond"] == cond]
        if other:
            compare(tight, other, cond)


if __name__ == "__main__":
    main()

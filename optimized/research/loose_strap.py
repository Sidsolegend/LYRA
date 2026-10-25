#!/usr/bin/env python3
"""
loose_strap.py — analyse the loose-strap experiment (paper §6.2's prediction).

The critical-gain model says the deployed hybrid survived breadboard -> wrist
because that change DAMPED the signal, and that its pinch boundary (an upper
bound, accelStd <= 0.692, k* = 1.47) should fail if a mount instead RAISES
accelerometer variance. A loose strap is the cheapest way to raise it. This
script tests that, using only the new session's data.

Data: one CSV from research/capture_serial.py, same 12 columns as before. Tag
the condition in the subject name: "<person>_tight" or "<person>_loose"
(e.g. send "@P1_tight", do all gestures, then "@P1_loose", do them again).

Predictions (locked in optimized/docs/LOOSE_STRAP_PROTOCOL.md before collection):
  H1  Loose raises accelerometer variance: pooled accelStd gain loose/tight > 1.
  H2  Hybrid pinch accuracy falls loose vs tight; rules pinch does not fall.
  H3  Scaling the TIGHT pinch windows by the observed gain predicts the
      fraction the hybrid's pinch boundary keeps on LOOSE windows (E8 method).
  H4  Twist barely moves for either classifier (gyro amplitude and
      durationCount are not expected to change much with strap tension).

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


def load(path):
    rows, _ = core.load(path)
    out = []
    for r in rows:
        person, _, cond = r["subject"].rpartition("_")
        if cond.lower() not in ("tight", "loose") or not person:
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


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("csv")
    args = ap.parse_args()
    rows = load(args.csv)
    if not rows:
        sys.exit("no rows tagged <person>_tight / <person>_loose")
    tight = [r for r in rows if r["cond"] == "tight"]
    loose = [r for r in rows if r["cond"] == "loose"]
    people = sorted(set(r["person"] for r in rows))
    print(f"{len(people)} people, {len(tight)} tight windows, {len(loose)} loose windows")

    # ---- H1: did loosening raise accelerometer variance? -------------------
    print("\n=== H1: loose/tight gain in median feature, per class ===")
    gains = {}
    for g in ("TWIST", "PINCH", "FLICK"):
        t = [r for r in tight if r["truth"] == g]
        lo = [r for r in loose if r["truth"] == g]
        if not t or not lo:
            continue
        gains[g] = {f: st.median(r[f] for r in lo) / st.median(r[f] for r in t)
                    for f in ("accelStd", "peakGyro", "durationCount", "ratio")}
        print(f"  {g.lower():6s} " + "  ".join(f"{f} x{v:.2f}" for f, v in gains[g].items()))
    ka = st.median(v["accelStd"] for v in gains.values())
    print(f"  pooled accelStd gain ka = {ka:.2f}  -> H1 {'SUPPORTED' if ka > 1 else 'NOT supported'}")
    if ka <= 1:
        print("  (the model then predicts NO hybrid pinch failure; H2/H3 test that instead)")

    # ---- H2/H4: accuracy by condition --------------------------------------
    print("\n=== H2/H4: accuracy by condition ===")
    res = {}
    for name, clf in (("rules", fw.classify_fast), ("hybrid", fw.classify_hybrid)):
        for g in ("TWIST", "PINCH", "FLICK", "NONE"):
            k = []
            for data in (tight, loose):
                s = [r for r in data if r["truth"] == g]
                k.append((sum(clf(r) == g for r in s), len(s)))
            (k1, n1), (k2, n2) = k
            if not n1 or not n2:
                continue
            res[(name, g)] = (k1 / n1, k2 / n2)
            lo1, hi1 = wilson(k1, n1)
            lo2, hi2 = wilson(k2, n2)
            print(f"  {name:6s} {g.lower():6s} tight {100*k1/n1:5.1f}% [{100*lo1:.0f}-{100*hi1:.0f}]"
                  f"  loose {100*k2/n2:5.1f}% [{100*lo2:.0f}-{100*hi2:.0f}]"
                  f"  p = {two_prop_p(k1, n1, k2, n2):.4f}")

    # Per-person direction for hybrid pinch (the key prediction).
    down = 0
    counted = 0
    for p in people:
        t = [r for r in tight if r["person"] == p]
        lo = [r for r in loose if r["person"] == p]
        if any(r["truth"] == "PINCH" for r in t) and any(r["truth"] == "PINCH" for r in lo):
            counted += 1
            a, b = acc(t, fw.classify_hybrid, "PINCH"), acc(lo, fw.classify_hybrid, "PINCH")
            down += b < a
            print(f"  {p}: hybrid pinch {100*a:.0f}% -> {100*b:.0f}%")
    if counted:
        print(f"  hybrid pinch fell for {down}/{counted} people (sign test p = {sign_p(down, counted):.3f})")

    # ---- H3: quantitative prediction from the tight data alone ------------
    print("\n=== H3: E8-style prediction of the hybrid pinch cap ===")
    tp = [r["accelStd"] for r in tight if r["truth"] == "PINCH"]
    lp = [r["accelStd"] for r in loose if r["truth"] == "PINCH"]
    if tp and lp and "PINCH" in gains:
        kp = gains["PINCH"]["accelStd"]
        pred = sum(v * kp <= PINCH_CAP for v in tp) / len(tp)
        actual = sum(v <= PINCH_CAP for v in lp) / len(lp)
        print(f"  pinch accelStd gain x{kp:.2f}; k* for the cap = "
              f"{PINCH_CAP / st.median(tp):.2f} (relative to this session's tight pinches)")
        print(f"  predicted fraction kept by accelStd <= {PINCH_CAP}: {100*pred:.1f}%   "
              f"actual: {100*actual:.1f}%   |error| {100*abs(pred-actual):.1f} points")


if __name__ == "__main__":
    main()

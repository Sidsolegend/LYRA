#!/usr/bin/env python3
"""
gain_spread.py - test WHY one label-free gain per session failed on REALDISP.

Explanation under test: displacement changes different activities by different
amounts, so a single session-wide gain is wrong for many classes.

Test 1 (is the spread real?): for each subject/session/sensor/feature, the
  spread of per-activity gains = SD of ln(class gain) across activities.
  Compare displaced-vs-ideal with a noise baseline: ideal vs ideal, splitting
  every activity's windows into odd and even windows. If displaced spread is
  no bigger than the odd/even spread, the class gains only differ by noise and
  the explanation is wrong.
Test 2 (does the spread cause the error?): per unit, mismatch =
  |ln(class gain) - ln(session gain)|. If the explanation is right, the
  label-free model's error grows with mismatch, and where mismatch is small the
  label-free model should beat the null.
Test 3 (LYRA comparison): the same spread on LYRA's breadboard->wrist change,
  from the per-class gains in mechanism_output.txt (accStd x0.61/0.69/0.67,
  peakGyro x0.92/1.01/0.95), printed for reference.

Usage: python3 -I gain_spread.py <cache_dir>
"""
import math, os, sys
from collections import defaultdict
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import critical_gain_realdisp as cg  # noqa: E402


def class_gains(a_wins, b_wins, feat, min_win=5):
    A, B = defaultdict(list), defaultdict(list)
    for act, w in a_wins:
        A[act].append(w[feat])
    for act, w in b_wins:
        B[act].append(w[feat])
    out = {}
    for act in set(A) & set(B):
        if len(A[act]) >= min_win and len(B[act]) >= min_win:
            ma, mb = np.median(A[act]), np.median(B[act])
            if ma > 0 and mb > 0:
                out[act] = mb / ma
    return out


def odd_even(wins):
    seen, odd, even = defaultdict(int), [], []
    for act, w in wins:
        (odd if seen[act] % 2 else even).append((act, w))
        seen[act] += 1
    return even, odd


def main(cache):
    data = cg.load(cache)
    bounds = cg.build_boundaries(data)
    gains, dropped, units, pairs = cg.evaluate(data, bounds)
    L = []
    P = L.append

    P("=== Test 1: spread of per-activity gains within a session (SD of ln gain across activities) ===")
    P("noise baseline = ideal session vs itself, odd vs even windows of each activity")
    for feat in cg.FEATURES:
        disp, noise = [], []
        for (subj, sess, s) in gains:
            cgd = class_gains(data[(subj, "ideal", s)], data[(subj, sess, s)], feat)
            disp.append(np.std(np.log(list(cgd.values()))))
        for (subj, sess, s) in {(k[0], "ideal", k[2]) for k in gains}:
            e, o = odd_even(data[(subj, sess, s)])
            cgn = class_gains(e, o, feat, min_win=3)
            noise.append(np.std(np.log(list(cgn.values()))))
        disp, noise = np.array(disp), np.array(noise)
        P(f"  {feat:8s} displaced: median SD {np.median(disp):.3f} (typical class gain spread x{math.exp(np.median(disp)):.2f})"
          f"   noise: median SD {np.median(noise):.3f} (x{math.exp(np.median(noise)):.2f})"
          f"   displaced > noise median in {100*np.mean(disp > np.median(noise)):.0f}% of {len(disp)} session-sensor pairs")
    # Mann-Whitney U (normal approx) pooled across features
    P("  (each displaced session also contains behaviour change, so part of this spread is not displacement)")

    P("\n=== Test 2: does the label-free model's error grow with the class/session gain mismatch? ===")
    mism = np.array([abs(math.log(u["gain_cls"]) - math.log(u["gain"])) if u["gain_cls"] > 0 else np.nan for u in units])
    ok = ~np.isnan(mism)
    us = [u for u, k in zip(units, ok) if k]
    mism = mism[ok]
    em = np.array([abs(u["model"] - u["truth"]) for u in us])
    en = np.array([abs(u["null"] - u["truth"]) for u in us])
    P(f"  units {len(us)}; Spearman(mismatch, model error) = {cg.spearman(mism, em):.2f};"
      f" Spearman(mismatch, null error) = {cg.spearman(mism, en):.2f}")
    edges = [0, 0.05, 0.1, 0.2, 0.4, 10]
    for lo, hi in zip(edges[:-1], edges[1:]):
        sel = (mism >= lo) & (mism < hi)
        if sel.sum():
            sub = [u for u, k in zip(us, sel) if k]
            d = cg.bootstrap_mae_diff(sub)
            P(f"    mismatch {lo:.2f}-{hi:.2f} (class gain within x{math.exp(lo):.2f}-x{math.exp(hi):.2f} of session gain):"
              f" units {int(sel.sum())} ({100*sel.mean():.0f}%), MAE model {100*em[sel].mean():.1f} vs null {100*en[sel].mean():.1f};"
              f" null minus model {100*d[0]:.1f} [95% CI {100*d[1]:.1f}, {100*d[2]:.1f}]")
    # same, restricted to units where the session gain actually moved (otherwise model = null)
    moved = np.array([abs(math.log(u["gain"])) > math.log(1.1) for u in us])
    P("  restricted to units whose session gain changed by more than 10%:")
    for lo, hi in zip(edges[:-1], edges[1:]):
        sel = (mism >= lo) & (mism < hi) & moved
        if sel.sum():
            sub = [u for u, k in zip(us, sel) if k]
            d = cg.bootstrap_mae_diff(sub)
            P(f"    mismatch {lo:.2f}-{hi:.2f}: units {int(sel.sum())}, MAE model {100*em[sel].mean():.1f} vs null {100*en[sel].mean():.1f};"
              f" null minus model {100*d[0]:.1f} [95% CI {100*d[1]:.1f}, {100*d[2]:.1f}]")

    P("\n=== Test 3: LYRA for comparison (per-class gains from mechanism_output.txt) ===")
    for name, g in (("accStd", (0.61, 0.69, 0.67)), ("peakGyro", (0.92, 1.01, 0.95))):
        P(f"  {name}: gains {g}, SD of ln gain {np.std(np.log(g)):.3f} (x{math.exp(np.std(np.log(g))):.2f})")

    out = "\n".join(L)
    print(out)
    with open(os.path.join(HERE, "gain_spread_output.txt"), "w") as f:
        f.write(out + "\n")


if __name__ == "__main__":
    main(sys.argv[1])

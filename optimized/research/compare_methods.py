#!/usr/bin/env python3
"""
compare_methods.py - how do standard displacement remedies compare on LYRA's
breadboard -> wrist change, and does critical gain explain the differences?

Design (fixed before running). Everything is fitted or tuned on the
breadboard data only (A-C) and scored on all wrist data (P1-P10). Stage 1
(noise floor and flick rule) is identical in every method.

  1 rules            hand-set cascade (peakGyro < 700, accelStd >= 0.40)
  2 hybrid           the deployed depth-4 tree
  3 rules + calib    unsupervised gain calibration (self-calibration style):
                     wrist amplitude features divided by the label-free gains
                     (median over ALL wrist windows / median over ALL
                     breadboard windows; accelStd for accelerometer deviation,
                     peakGyro for gyro amplitude, as in E11), then the rules
  4 hybrid + calib   the same calibration, then the deployed tree
  5 tree + augment   magnitude-scaling augmentation (Um et al., Mathur et al.):
                     a depth-4 tree (min leaf 3) fitted on the breadboard data
                     plus copies with accelerometer and gyro gains each in
                     {0.7, 0.85, 1.0, 1.15, 1.3} (25 combinations)
  6 tree + standardize  feature alignment: every stage-2 feature z-scored
                     with its own domain's mean and SD (breadboard for
                     training, all wrist windows for testing; no labels),
                     then a depth-4 tree
  7 random forest    100 trees on the stage-2 residual, all nine features
                     (a larger learner), seed 0

Reported: wrist twist, pinch and NONE-rejection accuracy with Wilson 95% CIs,
and, for methods with explicit thresholds, the critical gain of each
twist/pinch boundary after the method's own correction.

Usage: python3 optimized/research/compare_methods.py
"""
import os
import statistics as st
import sys

import numpy as np

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.abspath(os.path.join(_HERE, "..", ".."))
sys.path.insert(0, os.path.join(_ROOT, "research"))
sys.path.append(_HERE)

import lyra_ml as core            # noqa: E402
import mechanism as M             # noqa: E402

GAINS = (0.7, 0.85, 1.0, 1.15, 1.3)


def lf_gain(bb, wr, f):
    return st.median(r[f] for r in wr) / st.median(r[f] for r in bb)


def with_stage1(stage2):
    def run(r):
        s1 = M._stage1(r)
        return s1 if s1 else stage2(r)
    return run


def calibrated(clf, ka, kg):
    """Undo the estimated gain on each window, then classify."""
    def run(r):
        return clf(M.rescale([r], 1.0 / ka, 1.0 / kg)[0])
    return run


def tree_augmented(bb):
    rows = []
    for ka in GAINS:
        for kg in GAINS:
            rows += M.rescale(bb, ka, kg)
    node = M.fit_stage2(rows, core.FEATURES)
    return M.hybrid_from(node)


def tree_standardized(bb, wr):
    feats = core.FEATURES

    def stats(rows):
        return {f: (np.mean([r[f] for r in rows]), np.std([r[f] for r in rows]) or 1.0) for f in feats}
    sb, sw = stats(bb), stats(wr)

    def z(r, s):
        x = dict(r)
        for f in feats:
            x[f] = (r[f] - s[f][0]) / s[f][1]
        return x
    resid = [r for r in bb if M._stage1(r) is None]
    zs = [z(r, sb) for r in resid]
    node = core.build_tree(zs, feats, [r["truth"] for r in zs], 0, 4, 3)
    return with_stage1(lambda r: core.tree_predict(node, z(r, sw)))


def forest(bb):
    from sklearn.ensemble import RandomForestClassifier
    feats = core.FEATURES
    resid = [r for r in bb if M._stage1(r) is None]
    rf = RandomForestClassifier(n_estimators=100, random_state=0)
    rf.fit([[r[f] for f in feats] for r in resid], [r["truth"] for r in resid])
    return with_stage1(lambda r: rf.predict([[r[f] for f in feats]])[0])


def main():
    bb, wr = M.load_data()
    ka, kg = lf_gain(bb, wr, "accelStd"), lf_gain(bb, wr, "peakGyro")
    rules = M.cascade("hand", "hand")
    hybrid = M.deployed_with("tree", "tree")
    methods = [
        ("rules (hand-set)", rules),
        ("hybrid (deployed)", hybrid),
        ("rules + unsupervised gain calibration", calibrated(rules, ka, kg)),
        ("hybrid + unsupervised gain calibration", calibrated(hybrid, ka, kg)),
        ("tree + magnitude-scaling augmentation", tree_augmented(bb)),
        ("tree + per-domain standardization", tree_standardized(bb, wr)),
        ("random forest (100 trees)", forest(bb)),
    ]
    print(f"label-free gains used for calibration: accelStd x{ka:.3f}, peakGyro x{kg:.3f}")
    print(f"wrist windows: {len(wr)} (twist {sum(r['truth']=='TWIST' for r in wr)},"
          f" pinch {sum(r['truth']=='PINCH' for r in wr)}, NONE {sum(r['truth']=='NONE' for r in wr)})\n")
    print(f"{'method':42s} {'twist':>18s} {'pinch':>18s} {'NONE rejected':>18s} {'mean T/P':>9s}")
    for name, clf in methods:
        cells = []
        for g in ("TWIST", "PINCH", "NONE"):
            h = M.hits(wr, clf, g)
            lo, hi = M.wilson(sum(h), len(h))
            cells.append(f"{100*sum(h)/len(h):5.1f} [{100*lo:.0f}-{100*hi:.0f}]")
        mean_tp = 50 * (M.acc(wr, clf, "TWIST") + M.acc(wr, clf, "PINCH"))
        print(f"{name:42s} {cells[0]:>18s} {cells[1]:>18s} {cells[2]:>18s} {mean_tp:8.1f}%")

    # Where calibration sends the hybrid's twists: over-correcting the gyro gain
    # pushes twists above stage 1's flick threshold (peakGyro >= 700, ratio > 1.20).
    tw = [r for r in wr if r["truth"] == "TWIST"]
    hc = calibrated(hybrid, ka, kg)
    print(f"\nhybrid twist windows classified FLICK: {sum(hybrid(r) == 'FLICK' for r in tw)} before calibration,"
          f" {sum(hc(r) == 'FLICK' for r in tw)} after"
          f" (twist peakGyro class gain x{st.median(r['peakGyro'] for r in tw) / st.median(r['peakGyro'] for r in bb if r['truth'] == 'TWIST'):.2f},"
          f" label-free x{kg:.3f})")

    # Critical gain after calibration: the residual gain the rules still see.
    print("\nCritical gain of the rules' two boundaries, before and after calibration")
    for name, f, thr, g, k_est in (("rules separator peakGyro>=700 (twist)", "peakGyro", 700.0, "TWIST", kg),
                                   ("rules pinch gate accelStd>=0.40 (pinch)", "accelStd", 0.40, "PINCH", ka)):
        med_bb = st.median(r[f] for r in bb if r["truth"] == g)
        med_wr = st.median(r[f] for r in wr if r["truth"] == g)
        k_star = thr / med_bb
        print(f"  {name}: k* {k_star:.2f}; class gain before {med_wr/med_bb:.2f}"
              f" -> after calibration {med_wr/med_bb/k_est:.2f}"
              f" ({'below' if med_wr/med_bb/k_est < k_star else 'above'} k*)")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""
novelty_test.py - is critical gain more than "just margin"?

Design (fixed before running). Same units as critical_gain_realdisp.py:
(threshold, protected class, subject, displaced session), restricted to units
that keep >= 50% of the class before displacement. Outcome: the unit fails
(keeps < 50% after). Each measure below gives a score, higher = more likely to
fail, and is judged by how well it ranks failures above non-failures (AUC).

  critical gain (label-free)   signed distance of the gain past k*:
                               ln k* - ln k for a lower bound (keep if >=),
                               ln k - ln k* for an upper bound (keep if <=);
                               k = label-free session gain (no labels used)
  margin only                  -|ln k*|: how close the threshold sits to the
                               class median, ignoring the shift
  SD margin                    -|threshold - median| / SD of the class
                               (pooled ideal data), ignoring the shift
  shift size only              |ln k|: how big the shift is, ignoring the
                               threshold
  critical gain (class gain)   as the first, with the class's own gain;
                               uses the displaced labels, diagnostic only

The question: does knowing the size AND direction of the shift (critical gain)
predict failures better than margin alone? Differences in AUC get a
subject-cluster bootstrap 95% interval (2000 resamples).

Usage: python3 -I novelty_test.py <cache_dir_from_extract.py>
"""
import math, os, sys
from collections import defaultdict
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import critical_gain_realdisp as cg  # noqa: E402


def auc(score, y):
    """Probability a random failure scores above a random non-failure (ties count half)."""
    score, y = np.asarray(score, float), np.asarray(y, bool)
    order = np.argsort(score, kind="mergesort")
    s = score[order]
    ranks = np.empty(len(s))
    i = 0
    while i < len(s):
        j = i
        while j + 1 < len(s) and s[j + 1] == s[i]:
            j += 1
        ranks[i:j + 1] = (i + j) / 2 + 1
        i = j + 1
    r = np.empty(len(s))
    r[order] = ranks
    n1, n0 = y.sum(), (~y).sum()
    return float((r[y].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def main(cache):
    data = cg.load(cache)
    bounds = cg.build_boundaries(data)
    # class SDs on pooled ideal data, for the SD margin
    pooled = defaultdict(list)
    for (subj, sess, sen), wins in data.items():
        if sess == "ideal":
            for act, f in wins:
                for k in cg.FEATURES:
                    pooled[(sen, k, act)].append(f[k])
    sd = {k: float(np.std(v)) for k, v in pooled.items()}
    gains, dropped, units, pairs = cg.evaluate(data, bounds)
    us = [u for u in units if u["null"] >= 0.5 and u["gain"] > 0 and u["gain_cls"] > 0 and u["kstar"] > 0]
    y = np.array([u["truth"] < 0.5 for u in us])
    subj = np.array([u["subject"] for u in us])

    def signed(u, k):
        return (math.log(u["kstar"]) - math.log(k)) if u["side"] == ">=" else (math.log(k) - math.log(u["kstar"]))

    scores = {
        "critical gain (label-free)": np.array([signed(u, u["gain"]) for u in us]),
        "margin only": np.array([-abs(math.log(u["kstar"])) for u in us]),
        "shift size only": np.array([abs(math.log(u["gain"])) for u in us]),
        "critical gain (class gain, diagnostic)": np.array([signed(u, u["gain_cls"]) for u in us]),
    }
    # SD margin: |thr - median| / SD = |k* - 1| * median / SD
    med_sd = []
    for u in us:
        s_ = sd.get((u["sensor"], u["feat"], u["cls"]), float("nan"))
        # k* = thr / median, so |thr - median| = |k* - 1| * median
        m_ = float(np.median(pooled[(u["sensor"], u["feat"], u["cls"])]))
        med_sd.append(-abs(u["kstar"] - 1.0) * m_ / s_ if s_ > 0 else float("nan"))
    scores["SD margin"] = np.array(med_sd)

    L = []
    P = L.append
    P(f"units (kept >= 50% before): {len(us)}; failures {int(y.sum())} ({100*y.mean():.1f}%); subjects {len(set(subj))}")
    res = {k: auc(v, y) for k, v in scores.items()}
    for k, v in res.items():
        P(f"  AUC {k:40s} {v:.3f}")

    # subject-cluster bootstrap of AUC differences against the label-free critical gain
    rng = np.random.default_rng(11)
    subs = sorted(set(subj))
    idx = {s_: np.where(subj == s_)[0] for s_ in subs}
    base = "critical gain (label-free)"
    for other in ("margin only", "SD margin", "shift size only"):
        diffs = []
        for _ in range(2000):
            pick = np.concatenate([idx[subs[i]] for i in rng.integers(0, len(subs), len(subs))])
            if y[pick].all() or not y[pick].any():
                continue
            diffs.append(auc(scores[base][pick], y[pick]) - auc(scores[other][pick], y[pick]))
        diffs = np.sort(diffs)
        P(f"  {base} minus {other}: {res[base]-res[other]:+.3f} "
          f"[95% CI {diffs[int(0.025*len(diffs))]:+.3f}, {diffs[int(0.975*len(diffs))]:+.3f}]")

    # how many failures happen where margin alone says "safe" but the shift crosses k*
    m = -scores["margin only"]
    crossed = scores[base] > 0
    wide = m > np.median(m)
    P(f"  wide-margin units (|ln k*| above median): {int(wide.sum())}; failures among them {int((wide & y).sum())};"
      f" of those, gain crossed k* in {int((wide & y & crossed).sum())}")
    P(f"  wide-margin units where the gain crossed k*: {int((wide & crossed).sum())}, failure rate {100*y[wide & crossed].mean():.1f}%;"
      f" did not cross: {int((wide & ~crossed).sum())}, failure rate {100*y[wide & ~crossed].mean():.1f}%")
    narrow = ~wide
    P(f"  narrow-margin units where the gain crossed k*: {int((narrow & crossed).sum())}, failure rate {100*y[narrow & crossed].mean():.1f}%;"
      f" did not cross: {int((narrow & ~crossed).sum())}, failure rate {100*y[narrow & ~crossed].mean():.1f}%")

    out = "\n".join(L)
    print(out)
    with open(os.path.join(HERE, "novelty_test_output.txt"), "w") as f:
        f.write(out + "\n")


if __name__ == "__main__":
    main(sys.argv[1])

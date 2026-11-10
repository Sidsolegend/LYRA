#!/usr/bin/env python3
"""
margin_fix_and_trees.py - two follow-up tests on REALDISP.

Design fixed before running.

Common set-up
  Windows: 2 s, single-activity, from both lower-arm sensors (RLA, LLA) at the
  same time; a window is dropped if either sensor reads zero. Features (8):
  accStd, accPeak, gyrPeak, gyrMean for each sensor.
  Leave-one-subject-out: everything is fitted on the OTHER subjects' ideal
  sessions and tested on the held-out subject's ideal session ("before") and
  each of that subject's displaced sessions ("after"). Same subject/session
  pairs as critical_gain_realdisp.py (>= 25 shared activities).

TEST 1 - a fix: place thresholds for margin, not for the training split
  For every activity pair x feature (8 features), two single thresholds:
    gini  the best Gini split on the training subjects (what a learner does)
    mid   the geometric midpoint of the two classes' training medians,
          sqrt(med_a * med_b): it gives both classes the same margin
          |ln k*| = |ln(thr/median)|, the largest it can be for both at once.
  Only pairs the gini split separates reasonably on training data are used
  (balanced accuracy >= 0.80), so the test is about usable boundaries.
  Measured on the held-out subject: balanced accuracy before and after, and the
  drop. Compared gini vs mid, paired, with a subject-cluster bootstrap.
  Success = mid drops less after displacement AND loses at most ~1 point of
  "before" accuracy. Anything else is reported as it comes out.

TEST 2 - whole classifiers: does a tree's margin predict how much it loses?
  For each held-out subject: 40 decision trees on the other subjects' ideal
  windows (all activities), each on a bootstrap resample with a random depth
  (3-8) and min_samples_leaf (1-20), so they differ.
  Tree margin (label-free, computed on the held-out subject's "before"
  windows only): for each window, the smallest |ln(value / threshold)| over
  the splits on its decision path; the tree's margin = median over windows.
  Small margin = many windows sit close to some threshold.
  Outcome: accuracy before minus accuracy after, per displaced session.
  Prediction: within each displaced session, trees with smaller margin lose
  more (Spearman(margin, drop) < 0). Counted over sessions, sign test.
  Control: depth changes both margin and drop, so the same correlation is
  also computed within each depth and averaged.

Usage: python3 -I margin_fix_and_trees.py <cache_dir_from_extract.py>
"""
import glob, math, os, re, sys
from collections import defaultdict
import numpy as np
from sklearn.tree import DecisionTreeClassifier

HERE = os.path.dirname(os.path.abspath(__file__))
WIN = 100
FEATS = ("accStd", "accPeak", "gyrPeak", "gyrMean")
NAMES = [f"{s}_{f}" for s in ("RLA", "LLA") for f in FEATS]
MIN_SHARED = 25
N_TREES = 40


def feats(w):
    am = np.linalg.norm(w[:, :3], axis=1)
    gm = np.linalg.norm(w[:, 3:6], axis=1)
    return [am.std(), am.max(), gm.max(), gm.mean()], np.median(am)


def load(cache):
    data = {}
    for p in sorted(glob.glob(os.path.join(cache, "*.npz"))):
        m = re.match(r"subject(\d+)_(\w+)\.npz", os.path.basename(p))
        d = np.load(p)
        lab, R, Lf = d["label"], d["RLA"], d["LLA"]
        X, y = [], []
        n, i = len(lab), 0
        while i < n:
            j = i
            while j < n and lab[j] == lab[i]:
                j += 1
            if lab[i] > 0:
                for s in range(i, j - WIN + 1, WIN):
                    fr, mr = feats(R[s:s + WIN])
                    fl, ml = feats(Lf[s:s + WIN])
                    if mr < 1.0 or ml < 1.0:
                        continue
                    X.append(fr + fl)
                    y.append(int(lab[i]))
            i = j
        data[(int(m.group(1)), m.group(2))] = (np.array(X), np.array(y))
    return data


def pairs_of(data):
    out = []
    for (subj, sess), (X, y) in sorted(data.items()):
        if sess == "ideal" or (subj, "ideal") not in data:
            continue
        yi = data[(subj, "ideal")][1]
        if len(set(yi) & set(y)) >= MIN_SHARED:
            out.append((subj, sess))
    return out


def gini_thr(a, b):
    v = np.concatenate([a, b]); t = np.concatenate([np.ones(len(a)), np.zeros(len(b))])
    o = np.argsort(v); v, t = v[o], t[o]
    n, na = len(v), t.sum()
    cl = np.cumsum(t)[:-1]; nl = np.arange(1, n); nr = n - nl; cr = na - cl
    gl = 1 - (cl / nl) ** 2 - ((nl - cl) / nl) ** 2
    gr = 1 - (cr / nr) ** 2 - ((nr - cr) / nr) ** 2
    imp = np.where(v[1:] > v[:-1], (nl * gl + nr * gr) / n, np.inf)
    if not np.isfinite(imp).any():
        return None
    k = int(np.argmin(imp))
    return (v[k] + v[k + 1]) / 2


def bal_acc(a, b, thr, a_high):
    """Balanced accuracy of 'class a if value >= thr' (a_high) or '<= thr'."""
    if a_high:
        return 0.5 * (np.mean(a >= thr) + np.mean(b < thr))
    return 0.5 * (np.mean(a <= thr) + np.mean(b > thr))


def cluster_boot(by_subj, reps=2000, seed=3):
    rng = np.random.default_rng(seed)
    subs = list(by_subj)
    est = []
    for _ in range(reps):
        pick = rng.choice(len(subs), len(subs), replace=True)
        v = np.concatenate([by_subj[subs[i]] for i in pick])
        est.append(v.mean())
    est = np.sort(est)
    allv = np.concatenate(list(by_subj.values()))
    return float(allv.mean()), float(est[int(0.025 * reps)]), float(est[int(0.975 * reps)])


def sign_p(k, n):
    tail = sum(math.comb(n, i) for i in range(k, n + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def spearman(x, y):
    if len(set(x)) < 2 or len(set(y)) < 2:
        return float("nan")
    rx = np.argsort(np.argsort(x)).astype(float); ry = np.argsort(np.argsort(y)).astype(float)
    return float(np.corrcoef(rx, ry)[0, 1])


def test1(data, pairs, P):
    P("=== TEST 1: margin-placed (mid) vs learned (gini) thresholds, leave-one-subject-out ===")
    rec = defaultdict(lambda: defaultdict(list))  # metric -> subj -> list
    subjects = sorted({s for s, _ in pairs})
    n_bounds = 0
    for subj in subjects:
        trainX = np.concatenate([X for (s, ss), (X, y) in data.items() if ss == "ideal" and s != subj and len(X)])
        trainy = np.concatenate([y for (s, ss), (X, y) in data.items() if ss == "ideal" and s != subj and len(X)])
        Xi, yi = data[(subj, "ideal")]
        sessions = [ss for s, ss in pairs if s == subj]
        acts = sorted(a for a in set(trainy) if (trainy == a).sum() >= 20)
        for f in range(len(NAMES)):
            for ii, a in enumerate(acts):
                for b in acts[ii + 1:]:
                    va, vb = trainX[trainy == a, f], trainX[trainy == b, f]
                    g = gini_thr(va, vb)
                    if g is None:
                        continue
                    ma, mb = np.median(va), np.median(vb)
                    if ma <= 0 or mb <= 0 or ma == mb:
                        continue
                    a_high = ma > mb
                    if bal_acc(va, vb, g, a_high) < 0.80:
                        continue
                    mid = math.sqrt(ma * mb)
                    ia, ib = Xi[yi == a, f], Xi[yi == b, f]
                    if len(ia) < 5 or len(ib) < 5:
                        continue
                    for ss in sessions:
                        Xd, yd = data[(subj, ss)]
                        da, db = Xd[yd == a, f], Xd[yd == b, f]
                        if len(da) < 5 or len(db) < 5:
                            continue
                        n_bounds += 1
                        res = {}
                        for name, thr in (("gini", g), ("mid", mid)):
                            before = bal_acc(ia, ib, thr, a_high)
                            after = bal_acc(da, db, thr, a_high)
                            res[name] = (before, after)
                            rec[f"{name}_before"][subj].append(before)
                            rec[f"{name}_after"][subj].append(after)
                            rec[f"{name}_drop"][subj].append(before - after)
                            rec[f"{name}_margin"][subj].append(min(abs(math.log(thr / ma)), abs(math.log(thr / mb))) if thr > 0 else 0)
                        rec["before_mid_minus_gini"][subj].append(res["mid"][0] - res["gini"][0])
                        rec["after_mid_minus_gini"][subj].append(res["mid"][1] - res["gini"][1])
                        rec["drop_gini_minus_mid"][subj].append((res["gini"][0] - res["gini"][1]) - (res["mid"][0] - res["mid"][1]))
                        rec["self"][subj].append(ss == "self")
    R = {k: {s: np.array(v) for s, v in d.items()} for k, d in rec.items()}
    P(f"  units (boundary x held-out subject x displaced session): {n_bounds}; subjects {len(subjects)}")
    for name in ("gini", "mid"):
        P(f"  {name:4s}: median margin |ln k*| {np.median(np.concatenate(list(R[name+'_margin'].values()))):.3f};"
          f" balanced accuracy before {100*cluster_boot(R[name+'_before'])[0]:.1f}%, after {100*cluster_boot(R[name+'_after'])[0]:.1f}%,"
          f" drop {100*cluster_boot(R[name+'_drop'])[0]:.1f} points")
    for key, text in (("before_mid_minus_gini", "before: mid minus gini"),
                      ("after_mid_minus_gini", "after: mid minus gini"),
                      ("drop_gini_minus_mid", "drop: gini minus mid (positive = mid drops less)")):
        m, lo, hi = cluster_boot(R[key])
        P(f"  {text}: {100*m:+.2f} points [95% CI {100*lo:+.2f}, {100*hi:+.2f}]")
    # per subject sign
    up = sum(R["drop_gini_minus_mid"][s].mean() > 0 for s in R["drop_gini_minus_mid"])
    ns = len(R["drop_gini_minus_mid"])
    P(f"  mid dropped less for {up} of {ns} held-out subjects (sign test p = {sign_p(max(up, ns-up), ns):.4f})")
    for lab_, sel in (("self sessions", True), ("mutual sessions", False)):
        by = {s: R["drop_gini_minus_mid"][s][R["self"][s] == sel] for s in R["self"]}
        by = {s: v for s, v in by.items() if len(v)}
        if by:
            m, lo, hi = cluster_boot(by)
            ba = {s: R["after_mid_minus_gini"][s][R["self"][s] == sel] for s in by}
            m2, lo2, hi2 = cluster_boot(ba)
            P(f"    {lab_}: drop gini minus mid {100*m:+.2f} [{100*lo:+.2f}, {100*hi:+.2f}];"
              f" after mid minus gini {100*m2:+.2f} [{100*lo2:+.2f}, {100*hi2:+.2f}] ({len(by)} subjects)")


def path_margin(tree, X):
    """Per window: smallest |ln(value/threshold)| over the splits on its decision path."""
    t = tree.tree_
    ind = tree.decision_path(X)
    out = np.full(len(X), np.inf)
    for i in range(len(X)):
        nodes = ind.indices[ind.indptr[i]:ind.indptr[i + 1]]
        for nd in nodes:
            f = t.feature[nd]
            if f < 0:
                continue
            thr, v = t.threshold[nd], X[i, f]
            if thr > 0 and v > 0:
                out[i] = min(out[i], abs(math.log(v / thr)))
    return out


def test2(data, pairs, P):
    P("\n=== TEST 2: does a tree's margin (label-free) predict how much accuracy it loses? ===")
    rng = np.random.default_rng(7)
    subjects = sorted({s for s, _ in pairs})
    rows = []
    for subj in subjects:
        trainX = np.concatenate([X for (s, ss), (X, y) in data.items() if ss == "ideal" and s != subj and len(X)])
        trainy = np.concatenate([y for (s, ss), (X, y) in data.items() if ss == "ideal" and s != subj and len(X)])
        Xi, yi = data[(subj, "ideal")]
        sessions = [ss for s, ss in pairs if s == subj]
        for t in range(N_TREES):
            depth = int(rng.integers(3, 9)); leaf = int(rng.integers(1, 21))
            idx = rng.integers(0, len(trainX), len(trainX))
            clf = DecisionTreeClassifier(max_depth=depth, min_samples_leaf=leaf, random_state=int(rng.integers(1e9)))
            clf.fit(trainX[idx], trainy[idx])
            margin = float(np.median(path_margin(clf, Xi)))
            shared_i = np.isin(yi, list(set(trainy)))
            acc_b = float(np.mean(clf.predict(Xi[shared_i]) == yi[shared_i]))
            for ss in sessions:
                Xd, yd = data[(subj, ss)]
                keep = np.isin(yd, list(set(yi) & set(trainy)))
                keep_i = np.isin(yi, list(set(yd) & set(trainy)))
                b = float(np.mean(clf.predict(Xi[keep_i]) == yi[keep_i]))
                a = float(np.mean(clf.predict(Xd[keep]) == yd[keep]))
                rows.append(dict(subj=subj, sess=ss, depth=depth, margin=margin, before=b, after=a, drop=b - a))
    groups = defaultdict(list)
    for r in rows:
        groups[(r["subj"], r["sess"])].append(r)
    rhos, rhos_d = [], []
    for k in sorted(groups):
        g = groups[k]
        rho = spearman([r["margin"] for r in g], [r["drop"] for r in g])
        # within-depth: average rho over depths with >= 4 trees
        byd = defaultdict(list)
        for r in g:
            byd[r["depth"]].append(r)
        rd = [spearman([r["margin"] for r in v], [r["drop"] for r in v]) for v in byd.values() if len(v) >= 4]
        rd = [x for x in rd if not math.isnan(x)]
        rhos.append((k, rho, float(np.mean(rd)) if rd else float("nan")))
    neg = sum(r[1] < 0 for r in rhos)
    negd = [r for r in rhos if not math.isnan(r[2])]
    negd_n = sum(r[2] < 0 for r in negd)
    P(f"  trees: {N_TREES} per held-out subject; displaced sessions: {len(rhos)}")
    allr = np.array([r["drop"] for r in rows]); allb = np.array([r["before"] for r in rows])
    P(f"  accuracy (33-class, lower-arm features only): before median {100*np.median(allb):.1f}%,"
      f" drop median {100*np.median(allr):.1f} points (range {100*allr.min():.1f} to {100*allr.max():.1f})")
    P(f"  Spearman(margin, drop) < 0 in {neg} of {len(rhos)} sessions (sign test p = {sign_p(max(neg, len(rhos)-neg), len(rhos)):.4f});"
      f" median rho {np.median([r[1] for r in rhos]):.2f}")
    P(f"  within depth (controls for depth): negative in {negd_n} of {len(negd)} sessions"
      f" (sign test p = {sign_p(max(negd_n, len(negd)-negd_n), len(negd)):.4f}); median rho {np.median([r[2] for r in negd]):.2f}")
    P(f"  depth alone: Spearman(depth, drop) median over sessions "
      f"{np.median([spearman([r['depth'] for r in g], [r['drop'] for r in g]) for g in groups.values()]):.2f};"
      f" Spearman(depth, margin) pooled {spearman([r['depth'] for r in rows], [r['margin'] for r in rows]):.2f}")
    for k, r, rd in rhos:
        P(f"    subject{k[0]:<2d} {k[1]:8s} rho {r:+.2f}  within-depth {rd:+.2f}")


def main(cache):
    data = load(cache)
    pairs = pairs_of(data)
    L = []
    P = L.append
    P(f"subject/session pairs used: {len(pairs)}: " + ", ".join(f"s{s} {ss}" for s, ss in pairs))
    test1(data, pairs, P)
    test2(data, pairs, P)
    out = "\n".join(L)
    print(out)
    with open(os.path.join(HERE, "margin_fix_and_trees_output.txt"), "w") as f:
        f.write(out + "\n")


if __name__ == "__main__":
    main(sys.argv[1])

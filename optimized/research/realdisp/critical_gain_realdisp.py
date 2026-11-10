#!/usr/bin/env python3
"""
critical_gain_realdisp.py - test the critical-gain model on a public
sensor-displacement dataset (REALDISP, Banos et al., UbiComp 2012).

The LYRA result: a single-feature threshold survives a mounting change when the
observed signal gain k does not cross its critical gain k* = thr / median(class).
On LYRA the gain was measured on the same 10 people the model predicted; this
script asks whether the same check works on data nobody on this project
recorded, with displacements nobody on this project chose.

Design (fixed before looking at any displaced-session result):
  Sensors    RLA and LLA (right and left lower arm), the closest to a wrist.
  Sessions   ideal = reference.  self (17 subjects) and mutual4-7 (subjects 2,
             5, 15) = displaced.  Each displaced session is compared with the
             SAME subject's ideal session.
  Windows    non-overlapping 2 s (100 samples at 50 Hz) inside runs of one
             activity label (1-33). Windows where the sensor reads zero
             (median |a| < 1 m/s^2, a dropped sensor) are discarded.
  Features   rotation-invariant magnitudes, like LYRA's:
             accStd (std of |a|), accPeak (max |a|),
             gyrPeak (max |w|), gyrMean (mean |w|).
  Boundaries for every pair of activities and every feature, per sensor:
             (a) Gini: the single best split on pooled ideal windows (all
                 subjects), i.e. a learned threshold;
             (b) edge: the threshold at the kept class's 25th percentile
                 (lower bound) or 75th (upper bound), i.e. a threshold placed
                 near the edge of the class, like LYRA's hand-set rules.
             A boundary counts for a class only if it keeps >= 70% of that
             class's pooled ideal windows (it is a real boundary for it).
  Unit       (boundary, kept class, subject, displaced session), with >= 5
             windows of that class in both sessions.
  Gain       LABEL-FREE: median of the feature over all of that subject's
             activity windows in the displaced session / same in ideal.
             (E11-style: no per-window labels used.) Session pairs that share
             fewer than 25 activities are dropped, so the activity mix is
             comparable.
  Predictions per unit
             model  fraction of the subject's ideal class windows still kept
                    after multiplying the feature by the gain (E8 method)
             null   fraction kept in the ideal session (= "nothing changes")
             truth  fraction kept in the displaced session
  Fail       truth < 50% for a unit that keeps >= 50% in ideal. The model
             predicts fail when its prediction < 50%; the null never does.

Outputs plain numbers only (realdisp_output.txt, realdisp_results.json).

Usage: python3 -I critical_gain_realdisp.py <cache_dir_from_extract.py>
"""
import glob, json, math, os, re, sys
from collections import defaultdict
import numpy as np

WIN = 100
SENSORS = ("RLA", "LLA")
FEATURES = ("accStd", "accPeak", "gyrPeak", "gyrMean")
MIN_KEEP_IDEAL_POOLED = 0.70
MIN_WIN = 5
MIN_SHARED_ACTS = 25
HERE = os.path.dirname(os.path.abspath(__file__))


def windows(arr, label):
    """Yield (activity, feature dict) for non-overlapping 2 s windows in single-label runs."""
    out = []
    n = len(label)
    i = 0
    while i < n:
        j = i
        while j < n and label[j] == label[i]:
            j += 1
        act = int(label[i])
        if act > 0:
            for s in range(i, j - WIN + 1, WIN):
                w = arr[s:s + WIN]
                am = np.linalg.norm(w[:, :3], axis=1)
                gm = np.linalg.norm(w[:, 3:6], axis=1)
                if np.median(am) < 1.0:
                    continue                      # dropped sensor
                out.append((act, dict(accStd=float(am.std()), accPeak=float(am.max()),
                                      gyrPeak=float(gm.max()), gyrMean=float(gm.mean()))))
        i = j
    return out


def load(cache):
    data = {}   # (subject, session, sensor) -> list of (act, feats)
    for p in sorted(glob.glob(os.path.join(cache, "*.npz"))):
        m = re.match(r"subject(\d+)_(\w+)\.npz", os.path.basename(p))
        subj, sess = int(m.group(1)), m.group(2)
        d = np.load(p)
        for s in SENSORS:
            data[(subj, sess, s)] = windows(d[s], d["label"])
    return data


def gini_split(a, b):
    """Best single threshold separating value lists a and b. Returns (thr, a_side) with a_side '>=' or '<='."""
    v = np.concatenate([a, b])
    y = np.concatenate([np.ones(len(a)), np.zeros(len(b))])
    o = np.argsort(v)
    v, y = v[o], y[o]
    n, na = len(v), y.sum()
    cl = np.cumsum(y)[:-1]
    nl = np.arange(1, n)
    nr = n - nl
    cr = na - cl
    gl = 1 - (cl / nl) ** 2 - ((nl - cl) / nl) ** 2
    gr = 1 - (cr / nr) ** 2 - ((nr - cr) / nr) ** 2
    imp = (nl * gl + nr * gr) / n
    valid = v[1:] > v[:-1]
    if not valid.any():
        return None
    imp = np.where(valid, imp, np.inf)
    k = int(np.argmin(imp))
    thr = (v[k] + v[k + 1]) / 2
    # side where class a is the majority on the right -> a kept by '>='
    a_right = (na - cl[k]) / nr[k]
    a_left = cl[k] / nl[k]
    return thr, (">=" if a_right >= a_left else "<=")


def kept(vals, thr, side):
    vals = np.asarray(vals)
    return float(np.mean(vals >= thr) if side == ">=" else np.mean(vals <= thr))


def build_boundaries(data):
    """Boundaries fitted on pooled ideal windows, per sensor."""
    bounds = []
    for s in SENSORS:
        pooled = defaultdict(lambda: defaultdict(list))   # act -> feat -> values
        for (subj, sess, sen), wins in data.items():
            if sess != "ideal" or sen != s:
                continue
            for act, f in wins:
                for k in FEATURES:
                    pooled[act][k].append(f[k])
        acts = sorted(a for a in pooled if len(pooled[a]["accStd"]) >= 20)
        for f in FEATURES:
            for i, a in enumerate(acts):
                for b in acts[i + 1:]:
                    va, vb = np.array(pooled[a][f]), np.array(pooled[b][f])
                    g = gini_split(va, vb)
                    if g is None:
                        continue
                    thr, side_a = g
                    side_b = "<=" if side_a == ">=" else ">="
                    for cls, side, vals in ((a, side_a, va), (b, side_b, vb)):
                        if kept(vals, thr, side) >= MIN_KEEP_IDEAL_POOLED:
                            bounds.append(dict(kind="gini", sensor=s, feat=f, cls=cls, other=b if cls == a else a,
                                               thr=thr, side=side, med=float(np.median(vals))))
                        # edge-placed counterpart for the same class and side
                        q = 25 if side == ">=" else 75
                        ethr = float(np.percentile(vals, q))
                        bounds.append(dict(kind="edge", sensor=s, feat=f, cls=cls, other=b if cls == a else a,
                                           thr=ethr, side=side, med=float(np.median(vals))))
    # edge boundaries are generated once per (pair, class); deduplicate identical ones
    seen, out = set(), []
    for bd in bounds:
        key = (bd["kind"], bd["sensor"], bd["feat"], bd["cls"], bd["side"], round(bd["thr"], 9))
        if key not in seen:
            seen.add(key)
            out.append(bd)
    return out


def spearman(x, y):
    rx = np.argsort(np.argsort(x)).astype(float)
    ry = np.argsort(np.argsort(y)).astype(float)
    return float(np.corrcoef(rx, ry)[0, 1])


def evaluate(data, bounds):
    subjects = sorted({k[0] for k in data})
    pairs = []
    for subj in subjects:
        for (s2, sess, sen) in data:
            if s2 == subj and sess != "ideal" and sen == "RLA":
                pairs.append((subj, sess))
    pairs = sorted(set(pairs))

    gains, dropped, units = {}, [], []
    for subj, sess in pairs:
        for s in SENSORS:
            iw, dw = data.get((subj, "ideal", s), []), data.get((subj, sess, s), [])
            shared = {a for a, _ in iw} & {a for a, _ in dw}
            if len(shared) < MIN_SHARED_ACTS:
                dropped.append(dict(subject=subj, session=sess, sensor=s, shared=len(shared),
                                    ideal_windows=len(iw), displaced_windows=len(dw)))
                continue
            g = {f: float(np.median([w[f] for _, w in dw]) / np.median([w[f] for _, w in iw])) for f in FEATURES}
            gains[(subj, sess, s)] = g
    for bd in bounds:
        for subj, sess in pairs:
            key = (subj, sess, bd["sensor"])
            if key not in gains:
                continue
            iv = [w[bd["feat"]] for a, w in data[(subj, "ideal", bd["sensor"])] if a == bd["cls"]]
            dv = [w[bd["feat"]] for a, w in data[(subj, sess, bd["sensor"])] if a == bd["cls"]]
            if len(iv) < MIN_WIN or len(dv) < MIN_WIN:
                continue
            k = gains[key][bd["feat"]]
            # class-conditional gain (uses labels) for comparison
            kc = float(np.median(dv) / np.median(iv)) if np.median(iv) > 0 else float("nan")
            units.append(dict(kind=bd["kind"], sensor=bd["sensor"], feat=bd["feat"], cls=bd["cls"],
                              subject=subj, session=sess, side=bd["side"],
                              kstar=bd["thr"] / bd["med"] if bd["med"] > 0 else float("nan"),
                              gain=k, gain_cls=kc,
                              null=kept(iv, bd["thr"], bd["side"]),
                              model=kept(np.asarray(iv) * k, bd["thr"], bd["side"]),
                              model_cls=kept(np.asarray(iv) * kc, bd["thr"], bd["side"]),
                              truth=kept(dv, bd["thr"], bd["side"])))
    return gains, dropped, units, pairs


def summarise(units, label):
    if not units:
        return None
    u = units
    t = np.array([x["truth"] for x in u])
    m = np.array([x["model"] for x in u])
    mc = np.array([x["model_cls"] for x in u])
    n0 = np.array([x["null"] for x in u])
    eligible = n0 >= 0.5
    fail = (t < 0.5) & eligible
    pred = (m < 0.5) & eligible
    tp = int((fail & pred).sum()); fp = int((~fail & pred & eligible).sum())
    fn = int((fail & ~pred).sum()); tn = int((~fail & ~pred & eligible).sum())
    return dict(label=label, units=len(u),
                mae_model=float(np.mean(np.abs(m - t))), mae_null=float(np.mean(np.abs(n0 - t))),
                mae_model_cls=float(np.mean(np.abs(mc - t))),
                model_closer=float(np.mean(np.abs(m - t) < np.abs(n0 - t))),
                null_closer=float(np.mean(np.abs(m - t) > np.abs(n0 - t))),
                eligible=int(eligible.sum()), fails=int(fail.sum()),
                tp=tp, fp=fp, fn=fn, tn=tn,
                fail_rate=float(fail.sum() / max(1, eligible.sum())))


def bootstrap_mae_diff(units, reps=2000, seed=1):
    """Subject-cluster bootstrap of MAE(null) - MAE(model). Positive = model better."""
    rng = np.random.default_rng(seed)
    by = defaultdict(list)
    for x in units:
        by[x["subject"]].append((abs(x["null"] - x["truth"]), abs(x["model"] - x["truth"])))
    subs = list(by)
    diffs = []
    for _ in range(reps):
        pick = rng.choice(len(subs), len(subs), replace=True)
        e = [v for i in pick for v in by[subs[i]]]
        e = np.array(e)
        diffs.append(e[:, 0].mean() - e[:, 1].mean())
    diffs = np.sort(diffs)
    return float(np.mean(diffs)), float(diffs[int(0.025 * reps)]), float(diffs[int(0.975 * reps)])


def main(cache):
    data = load(cache)
    bounds = build_boundaries(data)
    gains, dropped, units, pairs = evaluate(data, bounds)
    lines = []
    P = lines.append

    P("=== Data ===")
    P(f"session pairs (subject, displaced session vs same subject's ideal): {len(pairs)}")
    P(f"pairs x sensors kept: {len(gains)}; dropped (fewer than {MIN_SHARED_ACTS} shared activities or dead sensor): {len(dropped)}")
    for d in dropped:
        P(f"  dropped subject{d['subject']} {d['session']} {d['sensor']}: shared activities {d['shared']}, "
          f"windows ideal {d['ideal_windows']} / displaced {d['displaced_windows']}")
    nwin = sum(len(v) for v in data.values())
    P(f"windows (both sensors, all sessions): {nwin}")
    P(f"boundaries: gini {sum(b['kind']=='gini' for b in bounds)}, edge {sum(b['kind']=='edge' for b in bounds)}")

    P("\n=== Label-free gains per subject and session (displaced / ideal median) ===")
    for (subj, sess, s), g in sorted(gains.items()):
        P(f"  subject{subj:<2d} {sess:8s} {s}  " + "  ".join(f"{f} x{g[f]:.2f}" for f in FEATURES))
    allg = np.array([[g[f] for f in FEATURES] for g in gains.values()])
    for j, f in enumerate(FEATURES):
        lg = np.abs(np.log(allg[:, j]))
        P(f"  {f}: gain range x{allg[:, j].min():.2f}-x{allg[:, j].max():.2f}, median |change| {100*(np.exp(np.median(lg))-1):.1f}%,"
          f" {np.mean(lg > math.log(1.1))*100:.0f}% of session-sensor pairs changed by more than 10%")

    P("\n=== Prediction of the fraction each boundary keeps (E8 method, label-free gain) ===")
    P("MAE = mean absolute error in percentage points; null = assume nothing changes.")
    res = {}
    groups = [("all", units),
              ("gini (learned)", [u for u in units if u["kind"] == "gini"]),
              ("edge (hand-set-like)", [u for u in units if u["kind"] == "edge"]),
              ("self sessions", [u for u in units if u["session"] == "self"]),
              ("mutual sessions", [u for u in units if u["session"].startswith("mutual")]),
              ("gain changed > 10%", [u for u in units if abs(math.log(u["gain"])) > math.log(1.1)]),
              ("gain changed > 20%", [u for u in units if abs(math.log(u["gain"])) > math.log(1.2)]),
              ("edge, gain changed > 10%", [u for u in units if u["kind"] == "edge" and abs(math.log(u["gain"])) > math.log(1.1)])]
    for name, us in groups:
        s = summarise(us, name)
        if not s:
            continue
        res[name] = s
        mb = bootstrap_mae_diff(us)
        s["boot_null_minus_model"] = mb
        P(f"\n[{name}] units {s['units']} (subjects {len({u['subject'] for u in us})})")
        P(f"  MAE model {100*s['mae_model']:.1f}  null {100*s['mae_null']:.1f}  "
          f"(class-conditional gain, uses labels: {100*s['mae_model_cls']:.1f})")
        P(f"  null minus model, subject-cluster bootstrap: {100*mb[0]:.1f} points [95% CI {100*mb[1]:.1f}, {100*mb[2]:.1f}]")
        P(f"  model closer than null on {100*s['model_closer']:.0f}% of units, null closer on {100*s['null_closer']:.0f}%")
        P(f"  failures (kept >=50% in ideal, <50% displaced): {s['fails']} of {s['eligible']} ({100*s['fail_rate']:.1f}%)")
        P(f"  model fail prediction: TP {s['tp']}  FP {s['fp']}  FN {s['fn']}  TN {s['tn']}"
          + (f"  precision {s['tp']/(s['tp']+s['fp']):.2f}" if s['tp'] + s['fp'] else "")
          + (f"  recall {s['tp']/(s['tp']+s['fn']):.2f}" if s['tp'] + s['fn'] else ""))

    P("\n=== Margin: is a threshold near its class median more fragile? ===")
    for kind in ("gini", "edge"):
        us = [u for u in units if u["kind"] == kind and u["null"] >= 0.5]
        margin = np.array([abs(math.log(u["kstar"])) for u in us])
        drop = np.array([u["null"] - u["truth"] for u in us])
        failed = np.array([u["truth"] < 0.5 for u in us])
        P(f"  {kind}: units {len(us)}, median margin |ln k*| {np.median(margin):.3f} (k* within x{np.exp(np.median(margin)):.2f} of 1),"
          f" fail rate {100*failed.mean():.1f}%, mean drop {100*drop.mean():.1f} points")
    us = [u for u in units if u["null"] >= 0.5]
    margin = np.array([abs(math.log(u["kstar"])) for u in us])
    failed = np.array([u["truth"] < 0.5 for u in us])
    drop = np.array([u["null"] - u["truth"] for u in us])
    P(f"  all: Spearman(margin, drop) = {spearman(margin, drop):.2f}")
    edges = [0, 0.05, 0.1, 0.2, 0.4, 0.8, 10]
    for lo, hi in zip(edges[:-1], edges[1:]):
        sel = (margin >= lo) & (margin < hi)
        if sel.sum():
            P(f"    margin {lo:.2f}-{hi:.2f} (k* within x{np.exp(lo):.2f}-x{np.exp(hi):.2f} of 1): "
              f"units {int(sel.sum())}, fail rate {100*failed[sel].mean():.1f}%, mean drop {100*drop[sel].mean():.1f} points")

    P("\n=== Critical-gain rule on the class median (does gain cross k*?) ===")
    us = [u for u in units if u["null"] >= 0.5]
    cross = np.array([(u["gain"] < u["kstar"]) if u["side"] == ">=" else (u["gain"] > u["kstar"]) for u in us])
    failed = np.array([u["truth"] < 0.5 for u in us])
    P(f"  label-free gain crosses k*: {int(cross.sum())} units; of these {int((cross & failed).sum())} failed"
      f" ({100*(cross & failed).sum()/max(1, cross.sum()):.0f}%)")
    P(f"  gain does not cross k*: {int((~cross).sum())} units; of these {int((~cross & failed).sum())} failed"
      f" ({100*(~cross & failed).sum()/max(1, (~cross).sum()):.1f}%)")

    out = "\n".join(lines)
    print(out)
    with open(os.path.join(HERE, "realdisp_output.txt"), "w") as f:
        f.write(out + "\n")
    with open(os.path.join(HERE, "realdisp_results.json"), "w") as f:
        json.dump(dict(summary=res, gains={f"{k[0]}_{k[1]}_{k[2]}": v for k, v in gains.items()},
                       dropped=dropped), f, indent=1)


if __name__ == "__main__":
    main(sys.argv[1])

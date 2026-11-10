#!/usr/bin/env python3
"""
placement_vs_behaviour.py - is the spread of per-activity gains on REALDISP
caused by the sensor moving, or by people doing the exercises differently in
the second recording?

Idea: behaviour change is shared by every sensor in a session (the same person
did the same repetitions), but only the sensors that were actually moved
change their placement. So, WITHIN one displaced session, sensors that moved
more should show more gain spread than sensors that barely moved. Comparing
sensors inside the same session holds behaviour roughly constant.

How much a sensor moved is measured from the data (the manual does not list
which sensors were displaced): for each activity, the mean acceleration
vector (mostly gravity) in sensor coordinates; the angle between ideal and
displaced, median over shared activities. A rotated sensor sees gravity from
a different direction. (A pure slide along the limb with no rotation is
invisible to this measure, which can only make the test weaker.)
Noise baseline: the same angle for the ideal session against itself, odd vs
even windows.

Checks
  0  the angle detects displacement: in mutual4..7 the instructor moved 4..7
     sensors, so the number of sensors with a large angle should rise.
  1  within each displaced session, Spearman(angle, gain spread) across its
     sensors; how many sessions are positive (sign test).
  2  pooled: spread of moved vs barely-moved sensors, and vs the noise baseline.

Usage: python3 -I placement_vs_behaviour.py <cache_dir_with_all_nine_sensors>
"""
import glob, math, os, re, sys
from collections import defaultdict
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ALL = ("RLA", "RUA", "BACK", "LUA", "LLA", "RC", "RT", "LT", "LC")
FEATURES = ("accStd", "accPeak", "gyrPeak", "gyrMean")
WIN, MIN_WIN, MIN_SHARED = 100, 5, 20


def windows(arr, label):
    out, n, i = [], len(label), 0
    while i < n:
        j = i
        while j < n and label[j] == label[i]:
            j += 1
        act = int(label[i])
        if act > 0:
            for s in range(i, j - WIN + 1, WIN):
                w = arr[s:s + WIN]
                am = np.linalg.norm(w[:, :3], axis=1)
                if np.median(am) < 1.0:
                    continue
                gm = np.linalg.norm(w[:, 3:6], axis=1)
                out.append((act, dict(accStd=am.std(), accPeak=am.max(), gyrPeak=gm.max(), gyrMean=gm.mean(),
                                      g=w[:, :3].mean(axis=0))))
        i = j
    return out


def by_act(wins):
    d = defaultdict(list)
    for a, w in wins:
        d[a].append(w)
    return {a: v for a, v in d.items() if len(v) >= MIN_WIN}


def compare(A, B):
    """Return (angle in degrees, spread = mean over features of SD of ln class gain), or None."""
    shared = sorted(set(A) & set(B))
    if len(shared) < MIN_SHARED:
        return None
    angles = []
    lg = defaultdict(list)
    for a in shared:
        ga = np.mean([w["g"] for w in A[a]], axis=0)
        gb = np.mean([w["g"] for w in B[a]], axis=0)
        c = np.dot(ga, gb) / (np.linalg.norm(ga) * np.linalg.norm(gb))
        angles.append(math.degrees(math.acos(max(-1.0, min(1.0, c)))))
        for f in FEATURES:
            ma, mb = np.median([w[f] for w in A[a]]), np.median([w[f] for w in B[a]])
            if ma > 0 and mb > 0:
                lg[f].append(math.log(mb / ma))
    spread = float(np.mean([np.std(lg[f]) for f in FEATURES]))
    return float(np.median(angles)), spread


def odd_even(wins):
    seen, e, o = defaultdict(int), [], []
    for a, w in wins:
        (o if seen[a] % 2 else e).append((a, w))
        seen[a] += 1
    return e, o


def spearman(x, y):
    rx = np.argsort(np.argsort(x)).astype(float)
    ry = np.argsort(np.argsort(y)).astype(float)
    return float(np.corrcoef(rx, ry)[0, 1])


def sign_p(k, n):
    tail = sum(math.comb(n, i) for i in range(k, n + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def main(cache):
    sess = defaultdict(dict)  # (subj, session) -> sensor -> by_act
    for p in sorted(glob.glob(os.path.join(cache, "*.npz"))):
        m = re.match(r"subject(\d+)_(\w+)\.npz", os.path.basename(p))
        subj, s = int(m.group(1)), m.group(2)
        d = np.load(p)
        for sen in ALL:
            sess[(subj, s)][sen] = windows(d[sen], d["label"])

    L = []
    P = L.append
    rows = []    # (subj, session, sensor, angle, spread)
    noise = []   # (subj, sensor, angle, spread)
    for (subj, s), sensors in sorted(sess.items()):
        if s == "ideal":
            for sen, wins in sensors.items():
                e, o = odd_even(wins)
                r = compare(by_act(e), by_act(o))
                if r:
                    noise.append((subj, sen) + r)
            continue
        if (subj, "ideal") not in sess:
            continue
        for sen, wins in sensors.items():
            r = compare(by_act(sess[(subj, "ideal")][sen]), by_act(wins))
            if r:
                rows.append((subj, s, sen) + r)

    na = np.array([x[2] for x in noise]); ns = np.array([x[3] for x in noise])
    P("=== Noise baseline (ideal vs itself, odd vs even windows) ===")
    P(f"  sensor-sessions {len(noise)}; angle median {np.median(na):.1f} deg, 95th pct {np.percentile(na, 95):.1f}, max {na.max():.1f};"
      f" spread median x{math.exp(np.median(ns)):.2f}")
    thr = float(np.percentile(na, 99))
    P(f"  'moved' threshold used below = 99th percentile of noise angle = {thr:.1f} deg")

    P("\n=== Per displaced session: angle (deg) and gain spread per sensor ===")
    groups = defaultdict(list)
    for r in rows:
        groups[(r[0], r[1])].append(r)
    for k in sorted(groups):
        g = groups[k]
        P(f"  subject{k[0]:<2d} {k[1]:8s} " + "  ".join(f"{r[2]} {r[3]:.0f}deg/x{math.exp(r[4]):.2f}" for r in g))

    P("\n=== Check 0: does the angle detect displacement? (mutual4..7 = 4..7 sensors moved by the instructor) ===")
    for subj in (2, 5, 15):
        for s in ("self", "mutual4", "mutual5", "mutual6", "mutual7"):
            g = groups.get((subj, s))
            if g:
                P(f"  subject{subj:<2d} {s:8s} sensors with data {len(g)}, above {thr:.0f} deg: {sum(r[3] > thr for r in g)}"
                  f"  (above 20 deg: {sum(r[3] > 20 for r in g)})")
    selfm = [sum(r[3] > thr for r in g) for k, g in groups.items() if k[1] == "self"]
    P(f"  self sessions: sensors above threshold per session: {sorted(selfm)} (manual: subjects self-placed 3 sensors)")

    P("\n=== Check 1: within each session, do sensors that moved more show more gain spread? ===")
    rhos = []
    for k in sorted(groups):
        g = groups[k]
        if len(g) >= 5:
            rho = spearman([r[3] for r in g], [r[4] for r in g])
            if not math.isnan(rho):
                rhos.append((k, rho))
    pos = sum(r > 0 for _, r in rhos)
    P(f"  sessions with >= 5 usable sensors: {len(rhos)}; Spearman positive in {pos} (sign test p = {sign_p(max(pos, len(rhos)-pos), len(rhos)):.4f});"
      f" median rho {np.median([r for _, r in rhos]):.2f}")
    for k, r in rhos:
        P(f"    subject{k[0]:<2d} {k[1]:8s} rho {r:+.2f}")

    P("\n=== Check 2: moved vs barely-moved sensors, inside the same sessions ===")
    diffs = []
    for k, g in groups.items():
        mv = [r[4] for r in g if r[3] > thr]
        st = [r[4] for r in g if r[3] <= thr]
        if mv and st:
            diffs.append(np.mean(mv) - np.mean(st))
    up = sum(d > 0 for d in diffs)
    P(f"  sessions with both kinds: {len(diffs)}; moved sensors had larger spread in {up}"
      f" (sign test p = {sign_p(max(up, len(diffs)-up), len(diffs)):.4f}); median difference in SD {np.median(diffs):+.3f}")
    allm = np.array([r[4] for r in rows if r[3] > thr]); alls = np.array([r[4] for r in rows if r[3] <= thr])
    P(f"  pooled spread: moved x{math.exp(np.median(allm)):.2f} (n={len(allm)}), barely moved x{math.exp(np.median(alls)):.2f}"
      f" (n={len(alls)}), same-recording noise x{math.exp(np.median(ns)):.2f} (n={len(ns)})")
    P("  reading: barely-moved minus noise ~ behaviour/recording change; moved minus barely-moved ~ placement")
    a = np.array([r[3] for r in rows]); s_ = np.array([r[4] for r in rows])
    P(f"  pooled Spearman(angle, spread) over all {len(rows)} sensor-sessions: {spearman(a, s_):.2f}")

    # POST HOC (chosen after seeing the angles): the 99th-percentile noise threshold is
    # too tight, because posture differs between two recordings by a few degrees anyway.
    # 20 deg sits in the gap between the cluster of small angles and the large ones.
    P("\n=== POST HOC: Check 0 and 2 with a 20 deg 'moved' threshold (chosen after seeing the angles) ===")
    T = 20.0
    for label, keep in (("all sessions", lambda k: True),
                        ("without subject15 mutual7 (spread x2.5-3.8 on most sensors, likely a recording problem)",
                         lambda k: k != (15, "mutual7"))):
        diffs, mv_all, st_all = [], [], []
        for k, g in groups.items():
            if not keep(k):
                continue
            mv = [r[4] for r in g if r[3] > T]
            st = [r[4] for r in g if r[3] <= T]
            mv_all += mv
            st_all += st
            if mv and st:
                diffs.append(np.mean(mv) - np.mean(st))
        up = sum(d > 0 for d in diffs)
        P(f"  [{label}] sessions with both kinds {len(diffs)}; moved sensors had larger spread in {up}"
          f" (sign test p = {sign_p(max(up, len(diffs)-up), len(diffs)):.4f}); median difference in SD {np.median(diffs):+.3f}")
        P(f"    pooled spread: moved x{math.exp(np.median(mv_all)):.2f} (n={len(mv_all)}),"
          f" not moved x{math.exp(np.median(st_all)):.2f} (n={len(st_all)}), same-recording noise x{math.exp(np.median(ns)):.2f}")
    rh = [r for k, r in rhos if k != (15, "mutual7")]
    P(f"  Check 1 without subject15 mutual7: positive in {sum(r > 0 for r in rh)} of {len(rh)}"
      f" (sign test p = {sign_p(max(sum(r > 0 for r in rh), len(rh) - sum(r > 0 for r in rh)), len(rh)):.4f})")
    sc = sorted(sum(r[3] > T for r in g) for k, g in groups.items() if k[1] == "self")
    mc = sorted(sum(r[3] > T for r in g) for k, g in groups.items() if k[1].startswith("mutual"))
    P(f"  sensors above 20 deg per session: self {sc} (manual: 3 self-placed); mutual {mc} (instructor moved 4-7)")

    out = "\n".join(L)
    print(out)
    with open(os.path.join(HERE, "placement_vs_behaviour_output.txt"), "w") as f:
        f.write(out + "\n")


if __name__ == "__main__":
    main(sys.argv[1])

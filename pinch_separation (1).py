#!/usr/bin/env python3
"""
Pinch-vs-Garbage separability analysis.

Question: is there a feature (or threshold) that cleanly tells a real PINCH
apart from incidental GARBAGE motion? If no single feature separates them,
a more complex model (decision tree, etc.) on the SAME features will mostly
just memorize -- it can't invent a boundary that isn't in the data.

For each numeric feature it prints:
  - the distribution for PINCH vs GARBAGE (min / 25% / median / 75% / max)
  - the best single-threshold split ("decision stump") and how well it does

Header-driven: if the CSV has a header line, it analyzes every numeric column
present (so when you add accel columns later, this auto-includes them).
Falls back to the default 7-column schema for headerless logs.

Usage: python3 pinch_separation.py lyra_log.csv
"""

import sys

DEFAULT_COLS = ["label", "peakGyro", "ratio", "durationCount",
                "gySigned", "gzSigned", "classified"]
NON_FEATURE = {"subject", "label", "classified"}


def read(path):
    cols = None
    data_lines = []
    with open(path) as f:
        for raw in f:
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            parts = [p.strip() for p in line.split(",")]
            if "label" in [p.lower() for p in parts] and cols is None:
                cols = [p.strip() for p in parts]  # header
                continue
            data_lines.append(parts)
    if cols is None:  # headerless -> assume default schema by column count
        n = len(data_lines[0]) if data_lines else len(DEFAULT_COLS)
        cols = (["subject"] + DEFAULT_COLS) if n == 8 else DEFAULT_COLS
    label_i = [c.lower() for c in cols].index("label")
    rows = []
    for parts in data_lines:
        if len(parts) != len(cols):
            continue
        rows.append(dict(zip(cols, parts)))
    return cols, rows, cols[label_i]


def numeric_features(cols, rows):
    feats = []
    for c in cols:
        if c.lower() in NON_FEATURE:
            continue
        try:
            for r in rows:
                float(r[c])
            feats.append(c)
        except ValueError:
            pass
    return feats


def pct(sv, p):
    if not sv:
        return float("nan")
    k = (len(sv) - 1) * p
    f = int(k); c = min(f + 1, len(sv) - 1)
    if f == c:
        return sv[f]
    return sv[f] + (sv[c] - sv[f]) * (k - f)


def summary(vals):
    sv = sorted(vals)
    return (min(sv), pct(sv, .25), pct(sv, .5), pct(sv, .75), max(sv))


def best_stump(pos, neg):
    allv = sorted(set(pos + neg))
    if len(allv) < 2:
        return None
    thr = [(allv[i] + allv[i + 1]) / 2 for i in range(len(allv) - 1)]
    best = None
    for t in thr:
        for d in (">=", "<"):
            if d == ">=":
                keep = sum(1 for v in pos if v >= t)
                leak = sum(1 for v in neg if v >= t)
            else:
                keep = sum(1 for v in pos if v < t)
                leak = sum(1 for v in neg if v < t)
            acc = (keep + (len(neg) - leak)) / (len(pos) + len(neg))
            if best is None or acc > best["acc"]:
                best = {"t": t, "d": d, "acc": acc,
                        "keep": keep, "ptot": len(pos),
                        "leak": leak, "gtot": len(neg)}
    return best


def main():
    if len(sys.argv) < 2:
        print("usage: python3 pinch_separation.py <log.csv>")
        sys.exit(1)
    cols, rows, lab = read(sys.argv[1])

    def feat_vals(name, label):
        out = []
        for r in rows:
            if r[lab].upper() == label:
                try:
                    out.append(float(r[name]))
                except ValueError:
                    pass
        return out

    feats = numeric_features(cols, rows)
    # add magnitude versions of any *Signed columns (direction-agnostic)
    abs_feats = [c for c in feats if c.lower().endswith("signed")]

    n_p = sum(1 for r in rows if r[lab].upper() == "PINCH")
    n_g = sum(1 for r in rows if r[lab].upper() == "GARBAGE")
    print(f"PINCH reps: {n_p}    GARBAGE reps: {n_g}")
    print(f"features in log: {', '.join(feats)}")
    print(f"(majority-class baseline accuracy: {max(n_p, n_g)/(n_p+n_g)*100:.1f}%)\n")

    results = []
    print(f"{'feature':<16}{'PINCH (min/25/med/75/max)':<34}{'GARBAGE (min/25/med/75/max)':<34}")
    print("-" * 84)

    def show(name, p, g):
        if not p or not g:
            return
        ps = summary(p); gs = summary(g)
        pstr = "/".join(f"{x:.0f}" for x in ps)
        gstr = "/".join(f"{x:.0f}" for x in gs)
        print(f"{name:<16}{pstr:<34}{gstr:<34}")
        stump = best_stump(p, g)
        if stump:
            results.append((name, stump))

    for fcol in feats:
        show(fcol, feat_vals(fcol, "PINCH"), feat_vals(fcol, "GARBAGE"))
    for fcol in abs_feats:
        p = [abs(v) for v in feat_vals(fcol, "PINCH")]
        g = [abs(v) for v in feat_vals(fcol, "GARBAGE")]
        show("|" + fcol + "|", p, g)

    print("\nbest single-threshold split per feature (how separable is it alone?)")
    print("-" * 70)
    results.sort(key=lambda x: -x[1]["acc"])
    for name, s in results:
        print(f"{name:<16} {s['d']} {s['t']:7.1f} -> acc {s['acc']*100:5.1f}%   "
              f"(keeps {s['keep']}/{s['ptot']} pinch, leaks {s['leak']}/{s['gtot']} garbage)")

    print("\nVERDICT")
    top = results[0] if results else None
    if top:
        a = top[1]["acc"] * 100
        if a >= 97:
            print(f"-> '{top[0]}' separates them cleanly ({a:.1f}%). A simple threshold may be enough.")
        elif a >= 92:
            print(f"-> '{top[0]}' helps ({a:.1f}%) but isn't clean. A 1-2 split tree on the top few features might close the gap.")
        else:
            print(f"-> Best single feature only reaches {a:.1f}%. No clean separator in these features --")
            print("   the pinch and garbage clouds overlap. A model on THESE features would overfit,")
            print("   not separate. You need a NEW feature (accel?) before any classifier helps.")


if __name__ == "__main__":
    main()

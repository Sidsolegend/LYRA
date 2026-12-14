#!/usr/bin/env python3
"""
optimized/research/lyra_ml.py — extended LOSO harness for the LYRA dataset.

This is the improved companion to research/lyra_ml.py. It IMPORTS the original
as its engine (single source of truth for parsing, the CART builder, logistic
regression, and the LOSO loop — zero risk of the two drifting apart) and adds
what a paper reader / reviewer actually wants:

  * Confusion matrices (counts + row-normalised) for every classifier.
  * `--markdown`: regenerates the paper's Table 1 and Table 2 as paste-ready
    Markdown, so the paper can never silently diverge from the data again.
  * Per-held-out-subject LOSO breakdown (the paper's §6.1 "participant B rises
    under the hybrid" claim, as a table instead of prose).
  * Machine-readable `--json` dump of every number for figure scripts / CI.

REPRODUCIBILITY NOTE (honest): the stage-2 CART's `min_leaf` (minimum rows per
leaf) is the hidden hyperparameter that decides which of two real trees you get.
The paper's Table 2 and the DEPLOYED firmware were both built with min_leaf=3;
this wrapper therefore DEFAULTS to --min-leaf 3, so a single command
(`python3 optimized/research/lyra_ml.py --depth 4 --emit`) reproduces the paper's
Table 2 hybrid row (Pinch 79 / Flick 99 / Twist 76 / FP 10) and the firmware's
exact stage-2 tree (including the high-branch `peakGyro <= 422.05` split and the
`spikeCount <= 2.5` refinement, both of which only appear at --depth 4). At the
research/lyra_ml.py engine default (min_leaf=4) the same data instead yields
Twist 83 and a high-branch split of 490.1 — a real but NON-deployed tree, because
the perfect 422.05 split leaves only 3 rows in one branch (one below min_leaf=4).
See the paper repo (lyra-imu-gesture) for the full derivation.

Usage:
  python3 optimized/research/lyra_ml.py optimized/research/data_anon/lyra_multisubject_anon.csv
  python3 optimized/research/lyra_ml.py optimized/research/data_anon/lyra_multisubject_anon.csv --markdown
  python3 optimized/research/lyra_ml.py optimized/research/data_anon/lyra_multisubject_anon.csv --json out.json
  python3 optimized/research/lyra_ml.py optimized/research/data_anon/lyra_multisubject_anon.csv --depth 4
  python3 optimized/research/lyra_ml.py --depth 4 --emit        # firmware tree as C++
  python3 optimized/research/lyra_ml.py --min-leaf 4            # the non-deployed variant
"""

import argparse
import json
import os
import sys

# --------------------------------------------------------------------------- #
# Import the verified original harness as the engine.
# --------------------------------------------------------------------------- #
_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.abspath(os.path.join(_HERE, "..", ".."))
_RESEARCH = os.path.join(_ROOT, "research")
if _RESEARCH not in sys.path:
    sys.path.insert(0, _RESEARCH)

import lyra_ml as core  # noqa: E402  (research/lyra_ml.py)

GESTURES = ["FLICK", "TWIST", "PINCH", "NONE"]
DEFAULT_CSV = os.path.join(_HERE, "data_anon", "lyra_multisubject_anon.csv")

# Minimum-leaf-size the paper's tree and the DEPLOYED firmware were built with
# (T6). The engine (research/lyra_ml.py) hard-codes 4 in build_tree(); this
# wrapper threads a configurable value through so one command reproduces the
# committed model. See the reproducibility note in the module docstring.
DEFAULT_MIN_LEAF = 3


# --------------------------------------------------------------------------- #
# min_leaf-aware classifier builders (T6)
# --------------------------------------------------------------------------- #
# The engine's core.clf_tree / core.clf_hybrid call build_tree() at its default
# min_leaf=4. build_tree() itself accepts a min_leaf argument, so these thin
# wrappers rebuild the same two classifiers while threading min_leaf through —
# without editing the engine (which stays the single source of truth for the
# CART maths, the residual definition, and the stage-1 gates).
def clf_tree_ml(depth, min_leaf):
    def run(train, test):
        ys = [r["truth"] for r in train]
        node = core.build_tree(train, core.FEATURES, ys, 0, depth, min_leaf)
        return [core.tree_predict(node, r) for r in test]
    return run


def _residual(rows):
    """Stage-1 residual (non-NONE, non-obvious-FLICK) — identical rule to
    core.clf_hybrid, factored so --emit and the hybrid share one definition."""
    return [r for r in rows
            if not (r["peakGyro"] < core.GYRO_FLOOR
                    or (r["peakGyro"] >= core.FLICK_GYRO
                        and r["ratio"] >= core.RATIO_CUT))]


def clf_hybrid_ml(depth, min_leaf):
    def run(train, test):
        residual = _residual(train)
        ys = [r["truth"] for r in residual]
        node = (core.build_tree(residual, core.FEATURES, ys, 0, depth, min_leaf)
                if len(set(ys)) > 1 else None)
        preds = []
        for r in test:
            if r["peakGyro"] < core.GYRO_FLOOR:
                preds.append("NONE")
            elif r["peakGyro"] >= core.FLICK_GYRO and r["ratio"] >= core.RATIO_CUT:
                preds.append("FLICK")
            elif node is not None:
                preds.append(core.tree_predict(node, r))
            else:
                preds.append("TWIST")
        return preds
    return run


def emit_stage2_cpp(lrows, depth, min_leaf):
    """Emit the stage-2 tree (trained on every complete-subject residual) as C++,
    at the given depth/min_leaf. At --depth 4 --min-leaf 3 this reproduces the
    deployed firmware's stage2()."""
    residual = _residual(lrows)
    ys = [r["truth"] for r in residual]
    if len(set(ys)) <= 1:
        return None
    node = core.build_tree(residual, core.FEATURES, ys, 0, depth, min_leaf)
    return "const char* stage2() {\n" + core.emit_cpp(node) + "}"


# --------------------------------------------------------------------------- #
# Confusion matrices
# --------------------------------------------------------------------------- #
def confusion(pairs):
    """pairs: [(truth, pred)] -> {truth: {pred: count}} over GESTURES."""
    m = {t: {p: 0 for p in GESTURES} for t in GESTURES}
    for t, p in pairs:
        if t in m and p in m[t]:
            m[t][p] += 1
    return m


def print_confusion(pairs, name):
    m = confusion(pairs)
    w = 7
    print(f"\n  Confusion matrix — {name}  (rows = truth, cols = predicted)")
    print("  " + " " * 8 + "".join(f"{g:>{w}}" for g in GESTURES) + "   recall")
    for t in GESTURES:
        row = m[t]
        total = sum(row.values())
        rec = "  n/a" if total == 0 else f"{100.0 * row[t] / total:4.0f}%"
        cells = "".join(f"{row[p]:>{w}}" for p in GESTURES)
        print(f"  {t:>8}{cells}   {rec}")


def confusion_as_dict(pairs):
    m = confusion(pairs)
    return {t: dict(m[t]) for t in GESTURES}


# --------------------------------------------------------------------------- #
# Summary rows (same maths as core.summarize, but returned instead of printed)
# --------------------------------------------------------------------------- #
def summary_row(pairs):
    def acc(g):
        sub = [(t, p) for (t, p) in pairs if t == g]
        return None if not sub else sum(1 for t, p in sub if p == g) / len(sub)
    noise = [(t, p) for (t, p) in pairs if t == "NONE"]
    fp = None if not noise else sum(1 for t, p in noise if p != "NONE") / len(noise)
    return {"pinch": acc("PINCH"), "flick": acc("FLICK"),
            "twist": acc("TWIST"), "fp": fp}


def pct(x):
    return "n/a" if x is None else f"{100 * x:.0f}%"


# --------------------------------------------------------------------------- #
# Per-held-out-subject LOSO breakdown (paper §6.1 as a table)
# --------------------------------------------------------------------------- #
def loso_per_subject(rows, subjects, classifier):
    """{held_out_subject: summary_row over that fold only}."""
    out = {}
    for held in subjects:
        train = [r for r in rows if r["subject"] != held]
        test = [r for r in rows if r["subject"] == held]
        preds = classifier(train, test)
        out[held] = summary_row(list(zip((r["truth"] for r in test), preds)))
    return out


# --------------------------------------------------------------------------- #
# Markdown table regeneration (paper Tables 1 & 2)
# --------------------------------------------------------------------------- #
def table1_markdown(rows, subjects):
    lines = ["| Participant | Pinch | Flick | Twist |", "|---|---|---|---|"]
    for s in subjects:
        srows = [r for r in rows if r["subject"] == s]
        a = core.per_gesture_accuracy(srows, "device")
        lines.append(f"| {s} | {pct(a['PINCH'])} | {pct(a['FLICK'])} | {pct(a['TWIST'])} |")
    return "\n".join(lines)


def table2_markdown(results):
    lines = ["| Classifier | Pinch | Flick | Twist | False-positive |",
             "|---|---|---|---|---|"]
    for name, s in results:
        b = "**" if "Hybrid" in name else ""
        lines.append(f"| {b}{name}{b} | {b}{pct(s['pinch'])}{b} | {b}{pct(s['flick'])}{b} "
                     f"| {b}{pct(s['twist'])}{b} | {b}{pct(s['fp'])}{b} |")
    return "\n".join(lines)


# --------------------------------------------------------------------------- #
def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("csv", nargs="?", default=DEFAULT_CSV,
                    help="dataset (default: optimized/research/data_anon/lyra_multisubject_anon.csv)")
    ap.add_argument("--depth", type=int, default=3, help="stage-2 tree max depth")
    ap.add_argument("--min-leaf", type=int, default=DEFAULT_MIN_LEAF,
                    dest="min_leaf",
                    help="stage-2 CART minimum rows per leaf (default %d = the "
                         "paper/firmware setting; 4 = the engine default / "
                         "non-deployed variant)" % DEFAULT_MIN_LEAF)
    ap.add_argument("--emit", action="store_true",
                    help="emit the stage-2 tree as C++ (use with --depth 4 to "
                         "reproduce the deployed firmware's stage2())")
    ap.add_argument("--markdown", action="store_true",
                    help="emit paper Table 1 / Table 2 as Markdown")
    ap.add_argument("--json", metavar="OUT",
                    help="dump every computed number as JSON")
    ap.add_argument("--no-confusion", action="store_true",
                    help="skip the confusion matrices")
    args = ap.parse_args()

    rows, n_dupes = core.load(args.csv)
    subjects = sorted(set(r["subject"] for r in rows))
    print(f"\nLoaded {len(rows)} unique rows (dropped {n_dupes} exact duplicates)")
    print(f"Subjects: {', '.join(subjects)}")

    # Complete subjects = usable LOSO folds (same rule as the original).
    full = [s for s in subjects
            if all(any(r["subject"] == s and r["truth"] == g for r in rows)
                   for g in ["FLICK", "TWIST", "PINCH"])]
    lrows = [r for r in rows if r["subject"] in full]
    print(f"LOSO folds (complete subjects): {', '.join(full)}")
    print(f"Stage-2 CART: depth {args.depth}, min_leaf {args.min_leaf}"
          f"{'  (paper/firmware setting)' if args.min_leaf == DEFAULT_MIN_LEAF else ''}\n")

    # ---- Table 1 -----------------------------------------------------------
    print("=== Table 1: per-participant on-device rule accuracy ===")
    if args.markdown:
        print(table1_markdown(rows, subjects))
    else:
        for s in subjects:
            srows = [r for r in rows if r["subject"] == s]
            a = core.per_gesture_accuracy(srows, "device")
            print(f"  {s:10s} Pinch {pct(a['PINCH']):>4}  Flick {pct(a['FLICK']):>4}"
                  f"  Twist {pct(a['TWIST']):>4}")

    # ---- Table 2 -----------------------------------------------------------
    device_pairs = [(r["truth"], r["device"]) for r in lrows]
    tree_pairs = core.loso(lrows, full, clf_tree_ml(args.depth, args.min_leaf))
    logreg_pairs = core.loso(lrows, full, core.clf_logreg)
    hybrid_pairs = core.loso(lrows, full, clf_hybrid_ml(args.depth, args.min_leaf))
    results = [
        ("Rules only", summary_row(device_pairs)),
        (f"Decision tree (depth {args.depth})", summary_row(tree_pairs)),
        ("Logistic regression", summary_row(logreg_pairs)),
        ("Hybrid (deployed)", summary_row(hybrid_pairs)),
    ]

    print("\n=== Table 2: pooled LOSO across complete subjects ===")
    if args.markdown:
        print(table2_markdown(results))
    else:
        for name, s in results:
            print(f"  {name:24s} Pinch {pct(s['pinch']):>4}  Flick {pct(s['flick']):>4}"
                  f"  Twist {pct(s['twist']):>4}  FP {pct(s['fp']):>4}")

    # ---- Confusion matrices -------------------------------------------------
    if not args.no_confusion:
        print_confusion(device_pairs, "Rules (device)")
        print_confusion(hybrid_pairs, f"Hybrid (LOSO, depth {args.depth})")

    # ---- Per-held-out-subject hybrid vs rules (paper §6.1) ------------------
    per_subj = loso_per_subject(lrows, full,
                                clf_hybrid_ml(args.depth, args.min_leaf))
    print("\n=== Per-held-out-subject LOSO (hybrid) vs on-device rules ===")
    print("  held-out    rules twist -> hybrid twist   rules pinch -> hybrid pinch")
    per_subj_rules = {}
    for s in full:
        srows = [r for r in lrows if r["subject"] == s]
        a = core.per_gesture_accuracy(srows, "device")
        per_subj_rules[s] = a
        h = per_subj[s]
        print(f"  {s:10s}   {pct(a['TWIST']):>4}  ->  {pct(h['twist']):>4}"
              f"          {pct(a['PINCH']):>4}  ->  {pct(h['pinch']):>4}")
    print("\n  (Recognition-limited vs anatomy-limited: the subject whose twist")
    print("   does NOT rise under the hybrid is the anatomy-limited case.)")

    # ---- Stage-2 tree as C++ (reproduces the firmware at --depth 4) ---------
    if args.emit:
        cpp = emit_stage2_cpp(lrows, args.depth, args.min_leaf)
        print(f"\n=== Stage-2 tree as C++ (depth {args.depth}, "
              f"min_leaf {args.min_leaf}) ===")
        print(cpp if cpp is not None else "  (residual has a single class; no tree)")

    # ---- JSON dump ----------------------------------------------------------
    if args.json:
        payload = {
            "csv": os.path.abspath(args.csv),
            "n_rows": len(rows), "n_dupes": n_dupes,
            "subjects": subjects, "loso_subjects": full,
            "depth": args.depth, "min_leaf": args.min_leaf,
            "table1": {s: core.per_gesture_accuracy(
                [r for r in rows if r["subject"] == s], "device")
                for s in subjects},
            "table2": {name: s for name, s in results},
            "confusion": {
                "rules": confusion_as_dict(device_pairs),
                "hybrid": confusion_as_dict(hybrid_pairs),
                "tree": confusion_as_dict(tree_pairs),
                "logreg": confusion_as_dict(logreg_pairs),
            },
            "per_subject_hybrid": per_subj,
            "per_subject_rules": {
                s: {"pinch": per_subj_rules[s]["PINCH"],
                    "flick": per_subj_rules[s]["FLICK"],
                    "twist": per_subj_rules[s]["TWIST"]} for s in full},
        }
        with open(args.json, "w") as f:
            json.dump(payload, f, indent=2)
        print(f"\nWrote {args.json}")


if __name__ == "__main__":
    main()

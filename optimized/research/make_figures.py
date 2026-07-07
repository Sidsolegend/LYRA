#!/usr/bin/env python3
"""
make_figures.py — regenerate the LYRA paper/README figures from the committed
dataset. Every number in every figure is computed live from
research/lyra_multisubject.csv by the same code path as the paper tables
(research/lyra_ml.py engine + optimized/research/lyra_ml.py extensions).
No hardcoded results.

Outputs (into optimized/research/figures/):
  fig1_loso_comparison.png    Table 2 as a grouped bar chart (4 classifiers)
  fig2_confusion.png          Rules vs Hybrid confusion heatmaps (LOSO, pooled)
  fig3_twist_per_subject.png  Per-held-out-subject twist: rules vs hybrid
                              (the recognition-limited vs anatomy-limited story)
  fig4_feature_space.png      Real feature space with the deployed stage-2
                              split lines overlaid

Usage:  python3 optimized/research/make_figures.py [csv] [--depth 3]
"""

import argparse
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.abspath(os.path.join(_HERE, "..", ".."))
# _HERE is appended (not prepended) so `import lyra_ml` resolves to the
# research/ engine, not this directory's extended harness of the same name.
sys.path.insert(0, os.path.join(_ROOT, "research"))
sys.path.append(_HERE)

import lyra_ml as core            # noqa: E402  research/lyra_ml.py (engine)
import firmware_port as fw        # noqa: E402  deployed-constant reference

# Import the extended helpers from the optimized harness by path (both files
# are named lyra_ml.py; load explicitly to avoid the research/ shadow).
import importlib.util
_spec = importlib.util.spec_from_file_location(
    "lyra_ml_ext", os.path.join(_HERE, "lyra_ml.py"))
ext = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ext)

FIGDIR = os.path.join(_HERE, "figures")
DEFAULT_CSV = os.path.join(_ROOT, "research", "lyra_multisubject.csv")

COLORS = {"FLICK": "#2f6fde", "TWIST": "#d95f02", "PINCH": "#1b9e77",
          "NONE": "#999999"}


def save(fig, name):
    path = os.path.join(FIGDIR, name)
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)
    print(f"wrote {path}")


# --------------------------------------------------------------------------- #
def fig1_loso(results):
    names = [n for n, _ in results]
    metrics = [("pinch", "Pinch"), ("flick", "Flick"),
               ("twist", "Twist"), ("fp", "False-positive")]
    fig, ax = plt.subplots(figsize=(8.5, 4.2))
    w = 0.19
    for i, (key, label) in enumerate(metrics):
        xs = [j + (i - 1.5) * w for j in range(len(names))]
        ys = [100 * (s[key] if s[key] is not None else 0) for _, s in results]
        bars = ax.bar(xs, ys, width=w, label=label,
                      color=["#2f6fde", "#1b9e77", "#d95f02", "#888888"][i])
        for b, y in zip(bars, ys):
            ax.text(b.get_x() + b.get_width() / 2, y + 1.2, f"{y:.0f}",
                    ha="center", fontsize=8)
    ax.set_xticks(range(len(names)))
    ax.set_xticklabels(names, fontsize=9)
    ax.set_ylabel("% (accuracy; FP = misfire rate)")
    ax.set_ylim(0, 112)
    ax.set_title("LOSO comparison, pooled over complete subjects "
                 "(regenerated from committed data)")
    ax.legend(ncol=4, fontsize=9, loc="upper center")
    ax.spines[["top", "right"]].set_visible(False)
    save(fig, "fig1_loso_comparison.png")


def fig2_confusion(device_pairs, hybrid_pairs, depth):
    fig, axes = plt.subplots(1, 2, figsize=(9.2, 4.0))
    for ax, (pairs, title) in zip(axes, [
            (device_pairs, "Rules (on-device call)"),
            (hybrid_pairs, f"Hybrid (LOSO, stage-2 depth {depth})")]):
        m = ext.confusion(pairs)
        g = ext.GESTURES
        data = [[m[t][p] for p in g] for t in g]
        norm = [[(c / sum(row) if sum(row) else 0) for c in row] for row in data]
        im = ax.imshow(norm, cmap="Blues", vmin=0, vmax=1)
        ax.set_xticks(range(4), g, fontsize=8)
        ax.set_yticks(range(4), g, fontsize=8)
        ax.set_xlabel("predicted")
        ax.set_ylabel("truth")
        ax.set_title(title, fontsize=10)
        for i in range(4):
            for j in range(4):
                if data[i][j]:
                    ax.text(j, i, str(data[i][j]), ha="center", va="center",
                            fontsize=9,
                            color="white" if norm[i][j] > 0.55 else "black")
    fig.suptitle("Pooled confusion matrices (counts; shade = row-normalised)")
    fig.colorbar(im, ax=axes, fraction=0.03, label="row fraction")
    save(fig, "fig2_confusion.png")


def fig3_twist_per_subject(lrows, full, depth):
    per_hybrid = ext.loso_per_subject(lrows, full, core.clf_hybrid(depth))
    fig, ax = plt.subplots(figsize=(6.4, 4.0))
    w = 0.35
    rules_y, hyb_y = [], []
    for s in full:
        srows = [r for r in lrows if r["subject"] == s]
        a = core.per_gesture_accuracy(srows, "device")
        rules_y.append(100 * (a["TWIST"] or 0))
        hyb_y.append(100 * (per_hybrid[s]["twist"] or 0))
    xs = range(len(full))
    b1 = ax.bar([x - w / 2 for x in xs], rules_y, w, label="Rules (device)",
                color="#9ecae1")
    b2 = ax.bar([x + w / 2 for x in xs], hyb_y, w, label="Hybrid (held out)",
                color="#d95f02")
    for bars in (b1, b2):
        for b in bars:
            ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 1.5,
                    f"{b.get_height():.0f}", ha="center", fontsize=9)
    # anonymise for the figure, matching the paper: A = developer ("me"),
    # then B, C for the remaining subjects in order.
    ordered = (["me"] if "me" in full else []) + [s for s in full if s != "me"]
    label_map = {s: chr(ord("A") + i) for i, s in enumerate(ordered)}
    ax.set_xticks(list(xs))
    ax.set_xticklabels([f"held-out {label_map[s]}" for s in full])
    ax.set_ylabel("twist recall (%)")
    ax.set_ylim(0, 112)
    ax.set_title("Twist per held-out subject: recognition-limited error is\n"
                 "corrected by the hybrid; anatomy-limited error is not")
    ax.legend(fontsize=9)
    ax.spines[["top", "right"]].set_visible(False)
    save(fig, "fig3_twist_per_subject.png")


def fig4_feature_space(lrows):
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.4))

    # Left: accelMean vs accelStd — the pinch/scratch boundary.
    ax = axes[0]
    for g in ["NONE", "TWIST", "PINCH", "FLICK"]:
        rs = [r for r in lrows if r["truth"] == g]
        ax.scatter([r["accelMean"] for r in rs], [r["accelStd"] for r in rs],
                   s=14, alpha=0.6, color=COLORS[g], label=g,
                   edgecolors="none")
    ax.axvline(fw.TREE["aMeanSplit"], color="k", ls="--", lw=1)
    ax.axhline(fw.TREE["aStdSplit"], color="k", ls=":", lw=1)
    ax.text(fw.TREE["aMeanSplit"] + 0.02, ax.get_ylim()[1] * 0.93,
            f"accelMean = {fw.TREE['aMeanSplit']}", fontsize=8)
    ax.text(ax.get_xlim()[1] * 0.72, fw.TREE["aStdSplit"] + 0.02,
            f"accelStd = {fw.TREE['aStdSplit']}", fontsize=8)
    ax.set_xlabel("accelMean (g)")
    ax.set_ylabel("accelStd (g)")
    ax.set_title("Deployed pinch splits over the real data", fontsize=10)
    ax.legend(fontsize=8)

    # Right: durationCount vs peakGyro — the twist/none boundary.
    ax = axes[1]
    for g in ["NONE", "TWIST", "PINCH", "FLICK"]:
        rs = [r for r in lrows if r["truth"] == g]
        ax.scatter([r["durationCount"] for r in rs], [r["peakGyro"] for r in rs],
                   s=14, alpha=0.6, color=COLORS[g], label=g,
                   edgecolors="none")
    ax.axvline(fw.TREE["durSplit"], color="k", ls="--", lw=1)
    ax.axhline(fw.GYRO_FLOOR, color="k", ls=":", lw=1)
    ax.axhline(fw.FLICK_GYRO, color="#2f6fde", ls=":", lw=1)
    ax.text(fw.TREE["durSplit"] + 0.5, ax.get_ylim()[1] * 0.93,
            f"durationCount = {fw.TREE['durSplit']}", fontsize=8)
    ax.text(41, fw.GYRO_FLOOR + 25, "stage-1 floor 220", fontsize=8)
    ax.text(41, fw.FLICK_GYRO + 25, "flick gate 700", fontsize=8, color="#2f6fde")
    ax.set_xlabel("durationCount (samples above floor)")
    ax.set_ylabel("peakGyro (dps)")
    ax.set_title("Stage-1 gates + duration split over the real data", fontsize=10)
    ax.legend(fontsize=8)
    fig.suptitle("Committed dataset in the deployed classifier's feature space")
    save(fig, "fig4_feature_space.png")


# --------------------------------------------------------------------------- #
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv", nargs="?", default=DEFAULT_CSV)
    ap.add_argument("--depth", type=int, default=3)
    args = ap.parse_args()
    os.makedirs(FIGDIR, exist_ok=True)

    rows, _ = core.load(args.csv)
    subjects = sorted(set(r["subject"] for r in rows))
    full = [s for s in subjects
            if all(any(r["subject"] == s and r["truth"] == g for r in rows)
                   for g in ["FLICK", "TWIST", "PINCH"])]
    lrows = [r for r in rows if r["subject"] in full]

    device_pairs = [(r["truth"], r["device"]) for r in lrows]
    hybrid_pairs = core.loso(lrows, full, core.clf_hybrid(args.depth))
    results = [
        ("Rules only", ext.summary_row(device_pairs)),
        (f"Tree (d{args.depth})",
         ext.summary_row(core.loso(lrows, full, core.clf_tree(args.depth)))),
        ("Logistic reg.",
         ext.summary_row(core.loso(lrows, full, core.clf_logreg))),
        ("Hybrid (deployed)", ext.summary_row(hybrid_pairs)),
    ]

    fig1_loso(results)
    fig2_confusion(device_pairs, hybrid_pairs, args.depth)
    fig3_twist_per_subject(lrows, full, args.depth)
    fig4_feature_space(lrows)
    print("done.")


if __name__ == "__main__":
    main()

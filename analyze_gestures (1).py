#!/usr/bin/env python3
"""
LYRA gesture-log analyzer (standard library only -- no pip install needed).

Reads the 'classified' result vs the ground-truth 'label' and prints a
confusion matrix, per-gesture accuracy, false-positive and miss rates, and a
per-subject breakdown when more than one person contributed.

Column handling:
  - If the log has a header line, columns are read BY NAME (so extra feature
    columns like peakAccel/accelStd/spikeCount don't break anything, and
    'classified' can sit anywhere).
  - If there's no header (older pastes), falls back to the positional schema:
      7 cols: label,...,classified     8 cols: subject,label,...,classified

Usage: python3 analyze_gestures.py lyra_log.csv
"""

import sys
from collections import defaultdict, Counter

REAL_GESTURES = {"FLICK", "TWIST", "PINCH"}


def load(path):
    cols = None
    data = []
    with open(path) as f:
        for raw in f:
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            parts = [p.strip() for p in line.split(",")]
            low = [p.lower() for p in parts]
            if "label" in low and "classified" in low and cols is None:
                cols = low  # header
                continue
            data.append(parts)

    rows = []
    if cols is not None:
        li, ci = cols.index("label"), cols.index("classified")
        si = cols.index("subject") if "subject" in cols else None
        for p in data:
            if len(p) != len(cols):
                continue
            subj = p[si] if si is not None else "me"
            label, classified = p[li].upper(), p[ci].upper()
            if label == "UNLABELED":
                continue
            rows.append((subj, label, classified))
    else:  # headerless positional fallback
        for p in data:
            n = len(p)
            if n == 7:
                subj, label, classified = "me", p[0].upper(), p[6].upper()
            elif n >= 8:
                subj, label, classified = p[0], p[1].upper(), p[7].upper()
            else:
                continue
            if label == "UNLABELED":
                continue
            rows.append((subj, label, classified))
    return rows


def main():
    if len(sys.argv) < 2:
        print("usage: python3 analyze_gestures.py <log.csv>")
        sys.exit(1)

    rows = load(sys.argv[1])
    if not rows:
        print("No labeled rows found. Check the file has gesture rows in it.")
        sys.exit(0)

    pairs = [(lab, cl) for (_, lab, cl) in rows]
    intended = sorted({lab for (lab, _) in pairs})
    cols = sorted({lab for (lab, _) in pairs} | {cl for (_, cl) in pairs})

    matrix = defaultdict(Counter)
    for lab, cl in pairs:
        matrix[lab][cl] += 1

    w = max([len(x) for x in cols + intended] + [len("intended\\got"), 5]) + 2
    header = "intended\\got".ljust(w) + "".join(c.ljust(w) for c in cols) + "total"
    print("\n" + header)
    print("-" * len(header))
    for lab in intended:
        total = sum(matrix[lab].values())
        line = lab.ljust(w) + "".join(str(matrix[lab].get(c, 0)).ljust(w) for c in cols) + str(total)
        print(line)
    print(f"\ntotal reps: {len(rows)}")

    print("\nper-gesture results (all subjects pooled)")
    print("-" * 44)
    for lab in intended:
        total = sum(matrix[lab].values())
        correct = matrix[lab].get(lab, 0)
        acc = 100 * correct / total if total else 0
        print(f"{lab:<10} n={total:<4} correct={correct:<4} acc={acc:5.1f}%")

    non_gesture = [lab for lab in intended if lab not in REAL_GESTURES]
    fp = fp_total = 0
    fp_into = Counter()
    for lab in non_gesture:
        for c, n in matrix[lab].items():
            fp_total += n
            if c in REAL_GESTURES:
                fp += n
                fp_into[c] += n
    print()
    if fp_total:
        breakdown = ", ".join(f"{n} as {g}" for g, n in fp_into.most_common()) or "none"
        print(f"false positives (noise classified as a real gesture): "
              f"{fp}/{fp_total} = {100*fp/fp_total:.1f}%   [{breakdown}]")
    else:
        print("no non-gesture ('GARBAGE') reps logged -- add some to measure false-positive rate")

    miss = real_total = 0
    miss_by = Counter()
    for lab in (set(intended) & REAL_GESTURES):
        for c, n in matrix[lab].items():
            real_total += n
            if c == "NONE":
                miss += n
                miss_by[lab] += n
    if real_total:
        breakdown = ", ".join(f"{n} {g}" for g, n in miss_by.most_common()) or "none"
        print(f"missed gestures (real gesture classified as NONE): "
              f"{miss}/{real_total} = {100*miss/real_total:.1f}%   [{breakdown}]")

    subjects = sorted({sub for (sub, _, _) in rows})
    if len(subjects) > 1:
        print("\nPER-SUBJECT (generalization / per-user-calibration readout)")
        print("-" * 60)
        print(f"{'subject':<12}{'gesture acc':<18}{'false-pos rate':<18}")
        for s in subjects:
            real = [(lab, cl) for (sub, lab, cl) in rows if sub == s and lab in REAL_GESTURES]
            garb = [(lab, cl) for (sub, lab, cl) in rows if sub == s and lab not in REAL_GESTURES]
            gc = sum(1 for (lab, cl) in real if lab == cl)
            gacc = f"{100*gc/len(real):4.0f}%  (n={len(real)})" if real else "   -"
            fpn = sum(1 for (lab, cl) in garb if cl in REAL_GESTURES)
            fps = f"{100*fpn/len(garb):4.0f}%  (n={len(garb)})" if garb else "   -"
            print(f"{s:<12}{gacc:<18}{fps:<18}")


if __name__ == "__main__":
    main()

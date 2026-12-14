"""
test_classifier.py — tests for the LOSO harness / classifier logic in
research/lyra_ml.py, runnable against optimized/research/data_anon/lyra_multisubject_anon.csv.

Covers:
  * load(): exact-duplicate de-duplication + GARBAGE->NONE truth normalization,
    on both a synthetic file and the committed multi-subject CSV.
  * per_gesture_accuracy(): per-class hit rate arithmetic.
  * false_positive_rate(): GARBAGE misfire rate.
  * the hybrid stage-1 rule boundaries (gyro floor -> NONE; high-gyro + high-ratio
    -> FLICK; boundaries are exclusive/AND'd as designed).

Run:  pytest optimized/tests/test_classifier.py
"""

import os
import sys

# lyra_ml.py lives in the (un-duplicated) research/ tree.
_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
_RESEARCH = os.path.join(_ROOT, "research")
sys.path.insert(0, _RESEARCH)

import lyra_ml  # noqa: E402

CSV = os.path.join(_ROOT, "optimized", "research", "data_anon", "lyra_multisubject_anon.csv")

HEADER = ("subject,label,peakGyro,ratio,durationCount,gySigned,gzSigned,"
          "peakAccel,accelMean,accelStd,spikeCount,classified")


def _row(truth="TWIST", **kw):
    """Build a full feature-complete row dict as load() would produce."""
    r = {f: 0.0 for f in lyra_ml.FEATURES}
    r["subject"] = "S"
    r["truth"] = truth
    r["device"] = truth
    r.update(kw)
    return r


# --------------------------------------------------------------------------- #
# load()
# --------------------------------------------------------------------------- #
def test_load_dedups_exact_duplicates(tmp_path):
    data = HEADER + "\n"
    line = "papa,TWIST,708.6,1.527,9,-299.5,-164.5,3.348,1.121,0.380,2,FLICK"
    data += line + "\n"
    data += line + "\n"          # exact duplicate -> dropped
    data += "# a comment\n\n"    # skipped
    data += "papa,PINCH,300.0,1.0,10,1,1,2.0,1.0,0.5,3,PINCH\n"
    p = tmp_path / "d.csv"
    p.write_text(data)

    rows, n_dupes = lyra_ml.load(str(p))
    assert n_dupes == 1
    assert len(rows) == 2


def test_load_normalizes_garbage_to_none(tmp_path):
    data = (HEADER + "\n" +
            "s1,GARBAGE,50.0,1.0,5,0,0,1.0,1.0,0.1,0,NONE\n")
    p = tmp_path / "g.csv"
    p.write_text(data)
    rows, _ = lyra_ml.load(str(p))
    assert len(rows) == 1
    assert rows[0]["truth"] == "NONE"        # GARBAGE label -> NONE truth


def test_load_real_csv():
    assert os.path.exists(CSV), "committed dataset missing"
    rows, n_dupes = lyra_ml.load(CSV)
    assert len(rows) > 0
    assert isinstance(n_dupes, int) and n_dupes >= 0
    # every row has numeric features and a valid truth label
    for r in rows[:50]:
        assert r["truth"] in ("FLICK", "TWIST", "PINCH", "NONE")
        for f in lyra_ml.FEATURES:
            assert isinstance(r[f], float)


# --------------------------------------------------------------------------- #
# metrics
# --------------------------------------------------------------------------- #
def test_per_gesture_accuracy_arithmetic():
    rows = [
        _row(truth="PINCH", **{}), _row(truth="PINCH"),   # 2 pinch
        _row(truth="FLICK"),                              # 1 flick
    ]
    # device predictions: 1/2 pinch correct, flick correct, twist absent
    rows[0]["device"] = "PINCH"
    rows[1]["device"] = "TWIST"
    rows[2]["device"] = "FLICK"
    acc = lyra_ml.per_gesture_accuracy(rows, "device")
    assert acc["PINCH"] == 0.5
    assert acc["FLICK"] == 1.0
    assert acc["TWIST"] is None            # no TWIST samples


def test_false_positive_rate():
    rows = [_row(truth="NONE") for _ in range(4)]
    rows[0]["device"] = "FLICK"    # misfire
    for r in rows[1:]:
        r["device"] = "NONE"
    assert lyra_ml.false_positive_rate(rows, "device") == 0.25
    # no noise rows -> None
    assert lyra_ml.false_positive_rate([_row(truth="TWIST")], "device") is None


# --------------------------------------------------------------------------- #
# hybrid stage-1 rule boundaries
# --------------------------------------------------------------------------- #
def _twist_train():
    # Residual rows (between the gyro floor and flick gate, low ratio) all TWIST,
    # so the stage-2 tree collapses to a single class -> node is None and any
    # stage-2 fall-through deterministically yields "TWIST". This isolates the
    # stage-1 rule behaviour under test.
    mid = (lyra_ml.GYRO_FLOOR + lyra_ml.FLICK_GYRO) / 2.0
    return [_row(truth="TWIST", peakGyro=mid, ratio=1.0) for _ in range(6)]


def test_hybrid_below_gyro_floor_is_none():
    hybrid = lyra_ml.clf_hybrid(3)
    # below the floor -> NONE, even with a flick-like ratio.
    low = _row(peakGyro=lyra_ml.GYRO_FLOOR - 1.0, ratio=5.0)
    assert hybrid(_twist_train(), [low]) == ["NONE"]


def test_hybrid_high_gyro_high_ratio_is_flick():
    hybrid = lyra_ml.clf_hybrid(3)
    flick = _row(peakGyro=lyra_ml.FLICK_GYRO + 50.0, ratio=lyra_ml.RATIO_CUT + 0.1)
    assert hybrid(_twist_train(), [flick]) == ["FLICK"]


def test_hybrid_flick_requires_both_gyro_and_ratio():
    hybrid = lyra_ml.clf_hybrid(3)
    # high gyro but LOW ratio -> NOT the flick fast-path -> routed to stage-2 (TWIST).
    not_flick = _row(peakGyro=lyra_ml.FLICK_GYRO + 50.0, ratio=lyra_ml.RATIO_CUT - 0.1)
    assert hybrid(_twist_train(), [not_flick]) == ["TWIST"]


def test_hybrid_gyro_floor_is_exclusive():
    hybrid = lyra_ml.clf_hybrid(3)
    # exactly AT the floor is NOT below it -> not forced NONE -> stage-2 (TWIST).
    at_floor = _row(peakGyro=lyra_ml.GYRO_FLOOR, ratio=1.0)
    assert hybrid(_twist_train(), [at_floor]) == ["TWIST"]

"""
test_firmware_parity.py — NONE-rejection behaviour, deployed-tree parity with
the committed dataset, and GTemplate serialization round-trips.

The reference model is optimized/research/firmware_port.py (a transcription of
the deployed newlyra_final.ino constants, including the 422.05 high-branch
split and the spikeCount<=2.5 refinement).
"""

import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.abspath(os.path.join(_HERE, "..", ".."))
sys.path.insert(0, os.path.join(_ROOT, "research"))
sys.path.insert(0, os.path.abspath(os.path.join(_HERE, "..", "research")))

import firmware_port as fw  # noqa: E402
import lyra_ml as core      # noqa: E402  (research/ engine)

CSV = os.path.join(_ROOT, "optimized", "research", "data_anon", "lyra_multisubject_anon.csv")


def _feat(**kw):
    f = {"peakGyro": 0.0, "ratio": 1.0, "durationCount": 10.0,
         "absGy": 0.0, "absGz": 0.0, "peakAccel": 1.5,
         "accelMean": 1.0, "accelStd": 0.3, "spikeCount": 1.0}
    f.update(kw)
    return f


# --------------------------------------------------------------------------- #
# NONE-rejection paths (every branch of stage 1 + stage 2 that rejects)
# --------------------------------------------------------------------------- #
def test_none_below_stage1_floor():
    assert fw.classify_hybrid(_feat(peakGyro=219.9, ratio=9.9)) == "NONE"


def test_none_quiet_short_window():
    # short, low-gyro, low-accel residual -> tree low branch -> NONE
    f = _feat(peakGyro=300.0, durationCount=5, accelMean=1.0)
    assert fw.classify_hybrid(f) == "NONE"


def test_none_scratch_high_variance():
    # the documented scratch/garbage rejection: energetic accel (mean > 1.159)
    # but HIGH variance -> NONE, not PINCH
    f = _feat(peakGyro=400.0, durationCount=8, accelMean=1.4, accelStd=0.9)
    assert fw.classify_hybrid(f) == "NONE"


def test_pinch_requires_low_variance():
    f = _feat(peakGyro=400.0, durationCount=8, accelMean=1.4, accelStd=0.4)
    assert fw.classify_hybrid(f) == "PINCH"


def test_none_sustained_but_weak_gyro():
    # long window, but gyro below the high-branch split -> NONE
    f = _feat(peakGyro=400.0, durationCount=25)
    assert fw.classify_hybrid(f) == "NONE"


def test_twist_sustained_with_real_gyro():
    f = _feat(peakGyro=500.0, durationCount=25)
    assert fw.classify_hybrid(f) == "TWIST"


def test_none_spiky_short_twist_candidate():
    # spikeCount refinement: mid-gyro short window with many accel bursts
    # is rejected as garbage, not called TWIST
    f = _feat(peakGyro=400.0, durationCount=8, accelMean=1.0,
              spikeCount=3.0)
    assert fw.classify_hybrid(f) == "NONE"
    f["spikeCount"] = 2.0
    assert fw.classify_hybrid(f) == "TWIST"


def test_flick_gate_requires_both_conditions():
    assert fw.classify_hybrid(
        _feat(peakGyro=900.0, ratio=1.5, durationCount=5)) == "FLICK"
    # high gyro, low ratio: NOT a flick; falls to the tree
    assert fw.classify_hybrid(
        _feat(peakGyro=900.0, ratio=1.0, durationCount=25)) == "TWIST"
    # ratio exactly AT the cut is not a flick (strict > in firmware)
    assert fw.classify_hybrid(
        _feat(peakGyro=900.0, ratio=fw.RATIO_CUT, durationCount=25)) == "TWIST"


# --------------------------------------------------------------------------- #
# deployed tree vs the committed dataset (real data, no fabrication)
# --------------------------------------------------------------------------- #
def test_deployed_classifier_on_committed_data():
    """The deployed constants must beat the rules' twist recall on the real
    CSV and keep flick >= 99% — the qualitative claim of the paper, checked
    against the actual data rather than quoted numbers."""
    rows, _ = core.load(CSV)
    lrows = [r for r in rows if r["subject"] in ("A", "B", "C")]
    pairs = [(r["truth"], fw.classify_hybrid(r)) for r in lrows]

    def recall(g):
        sub = [(t, p) for t, p in pairs if t == g]
        return sum(1 for t, p in sub if p == g) / len(sub)

    device_twist = [r for r in lrows if r["truth"] == "TWIST"]
    device_twist_acc = (sum(1 for r in device_twist if r["device"] == "TWIST")
                        / len(device_twist))

    assert recall("FLICK") >= 0.99
    assert recall("TWIST") > device_twist_acc     # hybrid beats rules on twist
    noise = [(t, p) for t, p in pairs if t == "NONE"]
    fp = sum(1 for t, p in noise if p != "NONE") / len(noise)
    assert fp <= 0.15                             # bounded false-positive rate


def test_stage1_none_and_flick_never_reach_stage2():
    """Stage-1 decisions are final: perturbing every tree split must not
    change a stage-1 NONE or FLICK."""
    crazy_tree = {k: -1e9 for k in fw.TREE}
    assert fw.classify_hybrid(_feat(peakGyro=100.0), tree=crazy_tree) == "NONE"
    assert fw.classify_hybrid(
        _feat(peakGyro=900.0, ratio=2.0), tree=crazy_tree) == "FLICK"


# --------------------------------------------------------------------------- #
# GTemplate serialization round-trips
# --------------------------------------------------------------------------- #
# All values chosen binary-exact in float32 so the NVS blob round-trip can be
# asserted with equality (the blob stores IEEE-754 single precision, exactly
# as the ESP32 does).
MEAN = [512.25, 1.5, 12.0, 300.5, 210.25, 2.5, 1.25, 0.5, 2.0]
STD = [50.5, 0.25, 3.0, 40.0, 30.5, 0.5, 0.125, 0.0625, 1.0]


def test_gtemplate_blob_layout_is_96_bytes():
    # char[16] + char + 3 pad + 9f + 9f + f = 96: the exact NVS blob size the
    # two firmware builds must agree on.
    assert fw.GTEMPLATE_SIZE == 96


def test_gtemplate_nvs_blob_roundtrip():
    blob = fw.pack_gtemplate("wave", "U", MEAN, STD, 2.25)
    assert len(blob) == 96
    name, action, mean, std, thresh = fw.unpack_gtemplate(blob)
    assert name == "wave" and action == "U"
    assert mean == MEAN and std == STD          # binary-exact float32 values
    assert thresh == 2.25


def test_gtemplate_nvs_record_is_versioned_and_roundtrips():
    # saveCustomNVS frames each blob as [schemaVersion][GTemplate] = 97 bytes;
    # the version stamp lives AROUND the struct so the struct stays exactly 96.
    rec = fw.pack_gtemplate_record("wave", "U", MEAN, STD, 2.25)
    assert len(rec) == fw.GTEMPLATE_RECORD_SIZE == 97
    assert rec[0] == fw.GTEMPLATE_SCHEMA_VERSION
    name, action, mean, std, thresh = fw.load_gtemplate_record(rec)
    assert name == "wave" and action == "U"
    assert mean == MEAN and std == STD and thresh == 2.25


def test_gtemplate_nvs_record_rejects_wrong_version_and_length():
    # a record stamped with a different (old-firmware) schema version is rejected
    stale = fw.pack_gtemplate_record("wave", "U", MEAN, STD, 2.25,
                                     version=fw.GTEMPLATE_SCHEMA_VERSION + 1)
    assert fw.load_gtemplate_record(stale) is None
    # a legacy bare-struct blob (no version byte, 96 bytes) is also rejected
    bare = fw.pack_gtemplate("wave", "U", MEAN, STD, 2.25)
    assert fw.load_gtemplate_record(bare) is None


def test_gtemplate_name_truncates_to_15_plus_nul():
    # firmware uses toCharArray(name, 16): at most 15 chars + NUL
    blob = fw.pack_gtemplate("averyveryverylongname", "P", MEAN, STD, 2.2)
    name, *_ = fw.unpack_gtemplate(blob)
    assert name == "averyveryverylongname"[:15]
    assert len(name) == 15


def test_gtemplate_wire_roundtrip_matches_app_and_firmware():
    """App emits the ASCII G line; firmware parses 22 tokens. Round-trip must
    preserve values to the app's %.3f precision."""
    line = fw.gtemplate_to_wire("air tap", "N", MEAN, STD, 2.2)
    assert len(line.split(",")) == 22            # the firmware's n >= 22 gate
    name, action, mean, std, thresh = fw.gtemplate_from_wire(line)
    assert name == "air tap" and action == "N"
    for a, b in zip(mean, MEAN):
        assert abs(a - b) < 6e-4                 # %.3f wire precision (half-ulp + fp)
    for a, b in zip(std, STD):
        assert abs(a - b) < 6e-4
    assert abs(thresh - 2.2) < 6e-4


def test_gtemplate_wire_sanitizes_commas_in_name():
    # a comma in the name would shift every token; the app replaces it
    line = fw.gtemplate_to_wire("a,b", "P", MEAN, STD, 2.2)
    assert len(line.split(",")) == 22
    name, *_ = fw.gtemplate_from_wire(line)
    assert "," not in name


# --------------------------------------------------------------------------- #
# custom matcher
# --------------------------------------------------------------------------- #
def test_custom_matcher_std_floor_prevents_nan():
    zero_std = [0.0] * 9
    d = fw.custom_distance([0.0] * 9, zero_std, [1.0] * 9)
    assert d == d                    # not NaN
    assert d > 0


def test_custom_match_respects_per_template_threshold():
    feat = [float(i) for i in range(9)]
    tight = ("tight", "P", [v + 10 for v in feat], [1.0] * 9, 0.5)   # far, tight
    loose = ("loose", "N", [v + 1 for v in feat], [1.0] * 9, 2.0)    # near, loose
    assert fw.match_custom([tight, loose], feat) == 1
    assert fw.match_custom([tight], feat) == -1                       # no match


# --------------------------------------------------------------------------- #
# MPU WHO_AM_I bring-up diagnostic (lyra_imu.h whoAmIOK / mpuBringUp)
# --------------------------------------------------------------------------- #
def test_who_am_i_rejects_no_ack_and_blank():
    assert fw.who_am_i_ok(0x00) is False
    assert fw.who_am_i_ok(0xFF) is False


def test_who_am_i_accepts_genuine_and_clones():
    assert fw.who_am_i_ok(0x68) is True             # genuine MPU-6050
    for clone in (0x70, 0x71, 0x72, 0x98):
        assert fw.who_am_i_ok(clone) is True

"""
test_features.py — edge-case tests for the feature-extraction maths, run
against the Python reference port of the firmware DSP
(optimized/research/firmware_port.py, a line-faithful transcription of
newlyra_final.ino analyzeAndAct / optimized lyra_features.h).

Covers:
  * degenerate windows (all-zero, constant, single-spike)
  * the ratio epsilon guard and axis-concentration behaviour
  * spike counting as *bursts*, not samples
  * durationCount floor semantics
  * Δt count normalisation (change #2) identity + scaling
"""

import math
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(_HERE, "..", "research")))

import firmware_port as fw  # noqa: E402

W = fw.WINDOW


def _window(accel=1.0, gx=0.0, gy=0.0, gz=0.0):
    """Constant 60-sample window."""
    mk = lambda v: [float(v)] * W
    return mk(accel), mk(gx), mk(gy), mk(gz)


# --------------------------------------------------------------------------- #
# degenerate windows
# --------------------------------------------------------------------------- #
def test_all_zero_window():
    a, x, y, z = _window(0.0)
    f = fw.extract_features(a, x, y, z)
    assert f["peakGyro"] == 0.0
    assert f["accelMean"] == 0.0
    assert f["accelStd"] == 0.0
    assert f["durationCount"] == 0
    assert f["spikeCount"] == 0
    # zero peaks -> ratio = 0/(0+0+0.001) = 0, not a NaN/inf
    assert f["ratio"] == 0.0
    assert math.isfinite(f["ratio"])


def test_constant_still_window_is_rejected_as_none():
    # wrist at rest: 1 g, no rotation -> classifier must say NONE
    a, x, y, z = _window(1.0)
    f = fw.extract_features(a, x, y, z)
    assert f["accelStd"] == 0.0
    assert fw.classify_hybrid(f) == "NONE"


def test_single_axis_energy_maximises_ratio():
    # all gyro energy in one axis -> ratio is huge (flick signature)
    a, x, y, z = _window(1.0, gy=800.0)
    f = fw.extract_features(a, x, y, z)
    assert f["peakGyro"] == 800.0
    assert f["ratio"] > 100.0        # 800 / (0 + 0 + 0.001) is enormous
    assert fw.classify_hybrid(f) == "FLICK"


def test_energy_spread_across_axes_lowers_ratio():
    # equal energy on all three axes -> ratio ~= 0.5 (twist-like spread)
    a, x, y, z = _window(1.0, gx=500.0, gy=500.0, gz=500.0)
    f = fw.extract_features(a, x, y, z)
    assert abs(f["ratio"] - 0.5) < 0.01
    # spread energy at 500 dps must NOT take the stage-1 flick path
    assert fw.classify_hybrid(f) != "FLICK"


# --------------------------------------------------------------------------- #
# spike counting (bursts, not samples)
# --------------------------------------------------------------------------- #
def test_spike_count_counts_bursts_not_samples():
    buf = [1.0] * W
    buf[5:10] = [2.0] * 5          # one sustained burst of 5 samples
    buf[30] = 2.0                  # second, single-sample burst
    assert fw.count_accel_spikes(buf, fw.TRIGGER_THRESHOLD) == 2


def test_spike_count_boundary_is_exclusive():
    # exactly AT the threshold does not count (strict >)
    buf = [fw.TRIGGER_THRESHOLD] * W
    assert fw.count_accel_spikes(buf, fw.TRIGGER_THRESHOLD) == 0


def test_window_starting_above_threshold_is_one_burst():
    # capture is triggered at >1.35 g, so sample 0 is typically above threshold:
    # the leading edge must still count as exactly one burst.
    buf = [2.0] * 10 + [1.0] * (W - 10)
    assert fw.count_accel_spikes(buf, fw.TRIGGER_THRESHOLD) == 1


# --------------------------------------------------------------------------- #
# durationCount semantics
# --------------------------------------------------------------------------- #
def test_duration_count_uses_max_axis():
    gx = [0.0] * W
    gy = [0.0] * W
    gz = [0.0] * W
    gy[3] = 300.0                       # only one axis, one sample above 220
    assert fw.count_above_floor(gx, gy, gz, fw.GYRO_FLOOR) == 1


def test_duration_count_floor_is_exclusive():
    gx = [fw.GYRO_FLOOR] * W            # exactly at the floor: strict >
    gy = [0.0] * W
    gz = [0.0] * W
    assert fw.count_above_floor(gx, gy, gz, fw.GYRO_FLOOR) == 0


# --------------------------------------------------------------------------- #
# Δt normalisation (optimized change #2)
# --------------------------------------------------------------------------- #
def test_dt_identity_on_reference_board():
    a, x, y, z = _window(1.5, gy=400.0)
    f_ref = fw.extract_features(a, x, y, z, dt=0.010, dt_train=0.010)
    f_same = fw.extract_features(a, x, y, z)
    assert f_ref == f_same              # scale factor exactly 1.0


def test_dt_scaling_rescales_count_features_only():
    a, x, y, z = _window(1.5, gy=400.0)
    f10 = fw.extract_features(a, x, y, z, dt=0.010)
    f20 = fw.extract_features(a, x, y, z, dt=0.020)   # board sampling 2x slower
    assert f20["durationCount"] == 2 * f10["durationCount"]
    assert f20["spikeCount"] == 2 * f10["spikeCount"]
    # non-count features are untouched by Δt
    for k in ["peakGyro", "ratio", "peakAccel", "accelMean", "accelStd"]:
        assert f20[k] == f10[k]


# --------------------------------------------------------------------------- #
# signed peaks (direction source)
# --------------------------------------------------------------------------- #
def test_signed_peaks_carry_direction():
    a, x, y, z = _window(1.0)
    y[10] = -900.0                       # left flick: dominant negative gy
    z[12] = 250.0
    f = fw.extract_features(a, x, y, z)
    assert f["peakGYSigned"] == -900.0   # sign preserved for L/R decision
    assert f["peakGZSigned"] == 250.0
    assert f["absGy"] == 900.0           # magnitude used by the tree

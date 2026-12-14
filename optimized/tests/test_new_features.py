"""
test_new_features.py — tests for the work added in the AI-doable pass:

  * T6      : --min-leaf flag in optimized/research/lyra_ml.py reproduces the
              paper/firmware tree at min_leaf=3 and the non-deployed one at 4.
  * T12     : optimized/ev3/lyra_config.py shared constants + gesture mapping
              parity with the bridge.
  * T13/E7  : bridge parse_event_line() (structured "EVT " + legacy "->").
  * #8      : PreTrigRing pre-trigger ring buffer semantics.
  * #10     : hid_action() twist<->flick remap table.
"""

import importlib.util
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_OPT = os.path.abspath(os.path.join(_HERE, ".."))
_ROOT = os.path.abspath(os.path.join(_OPT, ".."))

sys.path.insert(0, os.path.join(_ROOT, "research"))          # engine
sys.path.insert(0, os.path.join(_OPT, "research"))           # firmware_port
sys.path.insert(0, os.path.join(_OPT, "ev3"))                # lyra_config
sys.path.insert(0, os.path.join(_OPT, "bridge"))             # lyra_to_ev3

import firmware_port as fw   # noqa: E402
import lyra_ml as core       # noqa: E402  (research engine)
import lyra_config           # noqa: E402
import lyra_to_ev3 as bridge # noqa: E402

CSV = os.path.join(_ROOT, "optimized", "research", "data_anon", "lyra_multisubject_anon.csv")


# --------------------------------------------------------------------------- #
# Load the optimized extended harness (has a dash in no name, import by path).
# --------------------------------------------------------------------------- #
def _load_mlext():
    path = os.path.join(_OPT, "research", "lyra_ml.py")
    spec = importlib.util.spec_from_file_location("lyra_ml_ext", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


mlext = _load_mlext()


def _loso_twist(clf):
    rows, _ = core.load(CSV)
    full = [s for s in sorted(set(r["subject"] for r in rows))
            if all(any(r["subject"] == s and r["truth"] == g for r in rows)
                   for g in ["FLICK", "TWIST", "PINCH"])]
    lrows = [r for r in rows if r["subject"] in full]
    pairs = core.loso(lrows, full, clf)
    tw = [(t, p) for t, p in pairs if t == "TWIST"]
    return round(100 * sum(1 for t, p in tw if p == "TWIST") / len(tw))


# --------------------------------------------------------------------------- #
# T6 — --min-leaf flag
# --------------------------------------------------------------------------- #
def test_min_leaf_default_is_three_the_deployed_setting():
    assert mlext.DEFAULT_MIN_LEAF == 3


def test_hybrid_twist_matches_paper_at_min_leaf_3():
    # 76% is the paper's Table 2 / firmware value (ERRATA.md).
    assert _loso_twist(mlext.clf_hybrid_ml(3, 3)) == 76


def test_hybrid_twist_is_the_nondeployed_83_at_min_leaf_4():
    # 83% is the engine-default (min_leaf=4) artifact, NOT deployed.
    assert _loso_twist(mlext.clf_hybrid_ml(3, 4)) == 83


def test_emit_reproduces_firmware_high_branch_split_at_depth4_minleaf3():
    rows, _ = core.load(CSV)
    full = [s for s in sorted(set(r["subject"] for r in rows))
            if all(any(r["subject"] == s and r["truth"] == g for r in rows)
                   for g in ["FLICK", "TWIST", "PINCH"])]
    lrows = [r for r in rows if r["subject"] in full]
    cpp = mlext.emit_stage2_cpp(lrows, 4, 3)
    # the deployed firmware's high-branch split (firmware_port.TREE pgHighSplit)
    assert "422.05" in cpp
    assert "490.1" not in cpp
    # and the spikeCount<=2.5 refinement that only appears at depth 4
    assert "spikeCount <= 2.5" in cpp


def test_emit_gives_the_nondeployed_high_split_at_min_leaf_4():
    rows, _ = core.load(CSV)
    full = [s for s in sorted(set(r["subject"] for r in rows))
            if all(any(r["subject"] == s and r["truth"] == g for r in rows)
                   for g in ["FLICK", "TWIST", "PINCH"])]
    lrows = [r for r in rows if r["subject"] in full]
    cpp = mlext.emit_stage2_cpp(lrows, 4, 4)
    assert "490.1" in cpp and "422.05" not in cpp


# --------------------------------------------------------------------------- #
# T12 — shared EV3 config
# --------------------------------------------------------------------------- #
def test_config_gesture_mapping_matches_bridge():
    assert lyra_config.GESTURE_TO_COMMAND == bridge.MAPPING


def test_config_limits_are_ordered_and_sane():
    assert lyra_config.BASE_MIN < lyra_config.BASE_MAX
    assert lyra_config.LIFT_TOP < lyra_config.LIFT_TRAVEL < 0
    assert lyra_config.LIFT_BOTTOM == 0
    # clamp helper matches the ev3 scripts' behaviour
    assert lyra_config.clamp(500, lyra_config.BASE_MIN, lyra_config.BASE_MAX) == lyra_config.BASE_MAX
    assert lyra_config.clamp(-999, lyra_config.BASE_MIN, lyra_config.BASE_MAX) == lyra_config.BASE_MIN
    assert lyra_config.clamp(10, -100, 100) == 10


def test_config_command_vocabulary_covers_all_mapped_commands():
    for cmd in lyra_config.GESTURE_TO_COMMAND.values():
        assert cmd in lyra_config.COMMANDS


# --------------------------------------------------------------------------- #
# T13 / E7 — bridge event-line parsing
# --------------------------------------------------------------------------- #
def test_parse_structured_event_prefix():
    assert bridge.parse_event_line("EVT FLICK,R") == "FLICK,R"
    assert bridge.parse_event_line("EVT TWIST,CCW") == "TWIST,CCW"
    assert bridge.parse_event_line("EVT ARMED") == "ARMED"


def test_parse_legacy_arrow_prefix_still_works():
    assert bridge.parse_event_line("-> FLICK,L") == "FLICK,L"
    assert bridge.parse_event_line("->PINCH") == "PINCH"


def test_parse_ignores_firmware_debug_lines():
    for junk in ["# booting", "gesture: TWIST (peakGyro=500)", "", "   ",
                 "subject,label,peakGyro", "WHO_AM_I 0x70"]:
        assert bridge.parse_event_line(junk) is None


def test_parse_structured_event_maps_through_the_bridge_table():
    ev = bridge.parse_event_line("EVT TWIST,CW")
    assert bridge.MAPPING[ev] == "LIFT+"


# --------------------------------------------------------------------------- #
# ROADMAP #8 — pre-trigger ring buffer
# --------------------------------------------------------------------------- #
def test_pretrig_ring_retains_last_n_oldest_first():
    r = fw.PreTrigRing(size=fw.PRETRIGGER)
    for i in range(15):                       # push more than it holds
        r.push(float(i), float(i), float(i), float(i))
    drained = r.drain()
    assert r.count == fw.PRETRIGGER == 10
    # oldest-first: samples 5..14 survived (0..4 were overwritten)
    assert [a for (a, _x, _y, _z) in drained] == [float(i) for i in range(5, 15)]


def test_pretrig_ring_partial_fill():
    r = fw.PreTrigRing()
    r.push(1, 1, 1, 1); r.push(2, 2, 2, 2); r.push(3, 3, 3, 3)
    assert r.count == 3
    assert [a for (a, *_r) in r.drain()] == [1, 2, 3]
    r.reset()
    assert r.count == 0 and r.drain() == []


# --------------------------------------------------------------------------- #
# ROADMAP #10 — twist<->flick remap action table
# --------------------------------------------------------------------------- #
def test_hid_action_normal_mode():
    assert fw.hid_action("TWIST", False, True, remap=False) == "volume up"
    assert fw.hid_action("TWIST", False, False, remap=False) == "volume down"
    assert fw.hid_action("FLICK", True, False, remap=False) == "next track"
    assert fw.hid_action("FLICK", False, False, remap=False) == "previous track"
    assert fw.hid_action("PINCH", False, False, remap=False) == "play/pause"


def test_hid_action_remap_swaps_volume_onto_flick():
    # the accessibility case: volume rides on the flick, track-skip on the twist
    assert fw.hid_action("FLICK", True, False, remap=True) == "volume up"
    assert fw.hid_action("FLICK", False, False, remap=True) == "volume down"
    assert fw.hid_action("TWIST", False, True, remap=True) == "next track"
    assert fw.hid_action("TWIST", False, False, remap=True) == "previous track"
    # pinch is unaffected by the remap
    assert fw.hid_action("PINCH", False, False, remap=True) == "play/pause"

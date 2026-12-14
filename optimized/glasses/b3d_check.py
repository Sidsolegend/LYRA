#!/usr/bin/env python3
"""
b3d_check.py -- second-kernel check of the C3 build of the glasses module, in build123d (OpenCascade),
next to the OpenSCAD fit checks in verify.py. Slow (several minutes): run it in the background.

    ../../ring/.venv/bin/python b3d_check.py | tee b3d_check.log

  1 every print part (C3 build): one valid closed solid, on the bed, fits a 175 mm bed
  2 print pose: CANIS print_check.py, unsupported overhangs (top / bottom are meant to print without supports)
  3 assembled: every bought part, solder-joint and wire keep-out overlaps NO printed or loose part
  4 retention: each bought part is moved 0.6 mm in all six directions; it must hit plastic every time
    (it can't rattle or fall out), except the directions listed in FREE (tape, crush ribs, the switch lever)
Every move check is backed by a positive control (a 3 mm move must hit). Exit 1 on FAIL or ERROR.
"""
import os, sys, subprocess, tempfile, time, importlib.util, gc, warnings
warnings.filterwarnings("ignore")
import numpy as np
from build123d import Mesher, Pos

HERE = os.path.dirname(os.path.abspath(__file__))
SCAD = os.path.join(HERE, "temple_module.scad")
OPENSCAD = os.environ.get("OPENSCAD", "openscad")
PRINT_CHECK = os.path.expanduser("~/Desktop/CANIS/hardware/cad/print_check.py")
DEFS = {"vision": "true", "c3": "true", "round_speaker": "true"}
PRINT = ["top_print", "bottom_print", "cage_print", "ear_pod_print", "c3_shim", "c3_spacer", "batt_lid", "lens_plug", "led_plug"]
PLASTIC = ["top", "bottom", "cage", "at_spacer", "at_shim", "at_lid"]
GHOSTS = ["g_oled", "g_mirror", "g_lens", "g_comb", "g_c3", "g_batt", "g_amp", "g_switch", "g_joints"]
HELD = ["g_oled", "g_mirror", "g_lens", "g_comb", "g_c3", "g_batt", "g_amp", "g_switch"]
FREE = {  # direction -> why it is fine
    ("g_lens", "+Y"): "held by the three crush ribs (friction), not a wall",
    ("g_comb", "-X"): "slides out of its groove's open front edge: held by tape",
    ("g_comb", "+Y"): "along the groove: held by tape",
    ("g_comb", "-Z"): "hangs in the upper groove only, so nothing sits in front of your eye: held by tape",
    ("g_switch", "-X"): "held by its lever in the roof slot (lever not modelled)",
    ("g_switch", "+X"): "held by its lever in the roof slot (lever not modelled)",
}
MOVE, CONTROL, MIN_OV = 0.6, 3.0, 0.001
BED = 175.0

T0 = time.time(); RES = []
def log(level, block, msg):
    RES.append(level); print("[%5.0fs] %-5s %-14s %s" % (time.time() - T0, level, block, msg), flush=True)
def section(t): print("\n=== %s" % t, flush=True)

def export(part, out):
    cmd = [OPENSCAD, "-o", out, "-D", 'part="%s"' % part] + sum([["-D", "%s=%s" % kv] for kv in DEFS.items()], []) + [SCAD]
    r = subprocess.run(cmd, capture_output=True, text=True)
    return "top level object is empty" not in r.stderr and os.path.exists(out)

def load(path):
    # lib3mf (build123d's reader) can't read OpenSCAD's ASCII STL: rewrite it as binary first (no geometry change)
    import trimesh
    m = trimesh.load(path, force="mesh", process=False); m.export(path)
    shapes = Mesher().read(path)
    return shapes[0] if len(shapes) == 1 else None, shapes

def bb(s):
    b = s.bounding_box(); return np.array([b.min.X, b.min.Y, b.min.Z]), np.array([b.max.X, b.max.Y, b.max.Z])

def overlap(a, b):
    r = a & b
    return float(r.volume) if r is not None else 0.0

tmp = tempfile.mkdtemp(prefix="glasses_b3d_")
print("LYRA glasses, C3 build: build123d (OpenCascade) check\nscratch: %s" % tmp, flush=True)

section("1. print parts: valid closed solids, on the bed, size")
for p in PRINT:
    f = os.path.join(tmp, p + ".stl")
    if not export(p, f): log("ERROR", p, "OpenSCAD exported nothing"); continue
    try:
        s, shapes = load(f)
    except Exception as e:
        log("ERROR", p, "build123d could not import it: %s" % e); continue
    if s is None: log("FAIL", p, "%d bodies, expected 1" % len(shapes)); continue
    lo, hi = bb(s); ext = hi - lo; probs = []
    if type(s).__name__ != "Solid": probs.append("not a closed solid (%s)" % type(s).__name__)
    if not s.is_valid: probs.append("OpenCascade says invalid")
    if abs(lo[2]) > 0.01: probs.append("not on the bed (z min %.3f)" % lo[2])
    if ext.max() > BED: probs.append("bigger than the bed")
    log("FAIL" if probs else "PASS", p, "; ".join(probs) if probs else
        "valid solid, %.2f cm3, %s mm, on the bed" % (s.volume / 1000, np.round(ext, 1)))
    del s, shapes; gc.collect()

section("2. print pose (CANIS print_check.py, 0.1 mm grid)")
try:
    spec = importlib.util.spec_from_file_location("print_check", PRINT_CHECK)
    pc = importlib.util.module_from_spec(spec); spec.loader.exec_module(pc)
    pc.PITCH, pc.MIN_AREA = 0.1, 1.0
    for p in PRINT:
        f = os.path.join(tmp, p + ".stl")
        if not os.path.exists(f): continue
        st = pc.support_analysis(pc.load_stl(f))
        bad = [r for r in st["midair"] if r["cantilever_mm2"] > pc.MIN_AREA and (r["reach_mm"] or 99) > pc.SAFE_DIST]
        msg = "bed contact %.1f of %.1f mm2" % (st["bed_contact_mm2"], st["footprint_mm2"])
        if st["bed_contact_mm2"] < 2.0: log("FAIL", p, msg + ": barely touches the bed")
        elif bad: log("WARN", p, msg + "; overhang needing support: " + ", ".join(
            "z %.1f: %.1f mm2" % (r["z"], r["cantilever_mm2"]) for r in bad[:4]))
        else: log("PASS", p, msg + "; nothing hangs in mid-air beyond a short overhang or bridge")
except Exception as e:
    log("ERROR", "print pose", "print_check.py failed: %s" % e)

section("3. assembled: bought parts and keep-outs vs printed and loose parts")
plastic = {}
for p in PLASTIC:
    f = os.path.join(tmp, "asm_" + p + ".stl")
    if not export(p, f): log("ERROR", p, "OpenSCAD exported nothing"); continue
    s, shapes = load(f)
    if s is None or not s.is_valid: log("ERROR", p, "not one valid solid (%d bodies)" % len(shapes)); continue
    plastic[p] = (s, *bb(s))
ghosts = {}
for g in GHOSTS:
    f = os.path.join(tmp, "asm_" + g + ".stl")
    if not export(g, f): log("ERROR", g, "OpenSCAD exported nothing"); continue
    ghosts[g] = load(f)[1]

def near(gs, pad):
    lo = np.min([bb(x)[0] for x in gs], 0) - pad; hi = np.max([bb(x)[1] for x in gs], 0) + pad
    return [(k, v[0]) for k, v in plastic.items() if np.all(v[1] <= hi) and np.all(v[2] >= lo)]

def hit(gs, pad, d=(0, 0, 0), only=None):
    tot = 0.0
    for k, s in near(gs, pad + max(abs(np.array(d)))):
        if only is not None and k not in only: continue
        for x in gs:
            tot += overlap(s, Pos(*d) * x)
    return tot

for g, gs in ghosts.items():
    try:
        ov = hit(gs, 0.1)
        # positive control: moved 3 mm, some direction must hit plastic, or the test above proves nothing
        ctl = max(hit(gs, 0.1, tuple(CONTROL * np.array(v))) for v in [(1,0,0),(-1,0,0),(0,1,0),(0,-1,0),(0,0,1),(0,0,-1)])
        if ctl <= MIN_OV: log("ERROR", g, "positive control failed: a 3 mm move hits nothing, so the clear result means nothing"); continue
        log("FAIL" if ov > MIN_OV else "PASS", g, "overlaps plastic by %.3f mm3" % ov if ov > MIN_OV else "clear of every printed and loose part (control hits)")
    except Exception as e:
        log("ERROR", g, "boolean failed: %s" % e)

section("4. retention: move each bought part %.1f mm each way, it must hit plastic" % MOVE)
AX = {"+X": (1, 0, 0), "-X": (-1, 0, 0), "+Y": (0, 1, 0), "-Y": (0, -1, 0), "+Z": (0, 0, 1), "-Z": (0, 0, -1)}
for g in HELD:
    if g not in ghosts: continue
    gs = ghosts[g]; free = []; held = []
    try:
        for name, v in AX.items():
            ov = hit(gs, 0.1, tuple(MOVE * np.array(v)))
            if ov > MIN_OV: held.append(name); continue
            ctl = hit(gs, 0.1, tuple(CONTROL * np.array(v)))      # positive control: a long move must hit something
            why = FREE.get((g, name))
            free.append("%s%s" % (name, " (ok: %s)" % why if why else "" if ctl > MIN_OV else " (nothing within %.0f mm)" % CONTROL))
        bad = [f for f in free if "(ok:" not in f]
        log("FAIL" if bad else "PASS", g, ("held %s" % " ".join(held)) + (("; free " + ", ".join(free)) if free else ""))
    except Exception as e:
        log("ERROR", g, "boolean failed: %s" % e)

# the battery lid is plastic, but it is held too: moved up, its two bumps must catch under the roof
try:
    lid = [plastic["at_lid"][0]]
    up = hit(lid, 0.1, (0, 0, MOVE), only={"top"})
    log("PASS" if up > MIN_OV else "FAIL", "at_lid", "held +Z by its snap bumps" if up > MIN_OV else "lifts out freely: the bumps don't catch")
except Exception as e:
    log("ERROR", "at_lid", "boolean failed: %s" % e)

section("5. in and out: each part slides along its way in, with only the pieces already in place")
# (moving piece, direction it comes OUT, distance, pieces present, allowed overlap mm3 for a designed snap or None)
PATHS = [
    ("g_batt",    (0, 0, 1),  22, {"top", "bottom", "at_spacer", "at_shim"}, None, "lid off: lifts out through the roof hatch"),
    ("at_lid",    (0, 0, 1),   5, {"top", "bottom"}, 3.0, "snaps out of the roof slot (bumps)"),
    ("g_amp",     (0, 0, 1),  22, {"bottom"}, None, "top half off: lifts out of its slots"),
    ("at_spacer", (0, 0, 1),  25, {"bottom"}, None, "top half off: lifts out"),
    ("at_shim",   (0, 0, 1),  25, {"bottom"}, None, "top half off: lifts out"),
    ("g_c3",      (0, 0, 1),  25, {"bottom"}, None, "top half off, spacer and shim out: lifts out"),
    ("g_oled",    (0, 0, 1),  14, {"bottom"}, None, "top half off: lifts out of its pocket"),
    ("g_mirror",  (0, 0, 1),  14, {"bottom"}, None, "top half off: lifts out of its slot"),
    ("g_switch",  (0, 0, -1), 10, {"top"}, 3.0, "top half off and upside down: pulls out past its detent ridge"),
    ("cage",      (0, -1, 0), 16, {"top", "bottom"}, 6.0, "slides out of the housing (its tongue bump drags)"),
    ("g_lens",    (0, 1, 0),   5, {"cage"}, None, "pushes out of its ring toward the fold"),
]
for name, v, L, present, snap, how in PATHS:
    try:
        mv = [plastic[name][0]] if name in plastic else ghosts[name]
        peak, at = 0.0, None
        for k in range(1, int(L / 0.5) + 1):
            d = tuple(0.5 * k * np.array(v))
            ov = 0.0
            for pn in present:
                if pn == name or pn not in plastic: continue
                for x in mv: ov += overlap(plastic[pn][0], Pos(*d) * x)
            if ov > peak: peak, at = ov, 0.5 * k
        if peak <= MIN_OV: log("PASS", name, "%s, nothing in the way" % how)
        elif snap is not None and peak <= snap: log("PASS", name, "%s; snap drag %.2f mm3 at %.1f mm (designed)" % (how, peak, at))
        else: log("FAIL", name, "%s: blocked, %.2f mm3 at %.1f mm" % (how, peak, at))
    except Exception as e:
        log("ERROR", name, "boolean failed: %s" % e)

n = {k: RES.count(k) for k in ("PASS", "WARN", "FAIL", "ERROR")}
print("\n%d pass, %d warn, %d fail, %d error (%.0f s)" % (n["PASS"], n["WARN"], n["FAIL"], n["ERROR"], time.time() - T0))
sys.exit(1 if n["FAIL"] or n["ERROR"] else 0)

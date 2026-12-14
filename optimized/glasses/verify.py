#!/usr/bin/env python3
"""
verify.py -- export and check the glasses temple module (temple_module.scad).

  python3 verify.py            export the STLs into stl/ and run every check
  python3 verify.py --quick    checks only, default measurements only

What it checks:
  1. every print part renders without OpenSCAD warnings and is one closed,
     manifold shell sitting on the bed (z_min = 0);
  2. the fit checks render EMPTY for the default measurements and for five
     other sets (f=25 lens, a mid-mounted temple, a chunky frame, and the
     camera version on two frames):
       fc_parts  printed plastic vs the bought parts in their pockets
       fc_frame  printed plastic vs your temple arm, end piece and lens
       fc_beam   printed plastic vs the light path, OLED to pupil
       fc_pod    the ear pod vs the transducer and the arm
       fc_loose  the C3 build's loose parts (spacer, shim, battery lid) vs the housing and cage
   fc_parts also covers the keep-outs: solder joints behind the OLED, C3 and amp, the battery plug pair,
   and the wire runs between the bays.
Faces that only touch export as zero-volume slivers, so "empty" means a volume
under 0.01 mm^3.

Needs OpenSCAD on the PATH (or OPENSCAD=/path/to/openscad) and numpy.
"""

import os
import subprocess
import sys
import tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SCAD = os.path.join(HERE, "temple_module.scad")
OPENSCAD = os.environ.get("OPENSCAD", "openscad")

PRINT_PARTS = ["top_print", "bottom_print", "cage_print",
               "head_top_print", "head_bottom_print", "clip_coupon"]
# the camera version: same file with vision=true, exported as temple_vision_*.stl
VISION_PARTS = ["top_print", "bottom_print", "ear_pod_print"]
FIT_CHECKS = ["fc_parts", "fc_frame", "fc_beam", "fc_pod", "fc_loose"]
CONFIGS = {
    "default (f=40)": {},
    "f=25 lens": {"focus": 23},
    "mid-mounted temple": {"pupil_down": 6, "image_up": 5},
    "chunky frame": {"arm_t": 6, "arm_h": 12, "end_out": 3, "front_clear": 5, "pupil_in": 42},
    "vision": {"vision": "true"},
    "vision, chunky frame": {"vision": "true", "arm_t": 6, "arm_h": 12, "end_out": 3, "front_clear": 5, "pupil_in": 42},
    "vision, C3 + round speaker": {"vision": "true", "c3": "true", "round_speaker": "true"},
}
# the camera-version housing carrying a C3 SuperMini: print parts (spacer, shim, lid and the two plugs are small, loose parts)
C3_DEFS = {"vision": "true", "c3": "true", "round_speaker": "true"}
C3_PARTS = ["top_print", "bottom_print", "ear_pod_print", "c3_shim", "c3_spacer", "lens_plug", "led_plug", "batt_lid"]


def render(part, out, defs=None):
    """Run OpenSCAD; returns (stderr text, True if the top-level object was empty)."""
    cmd = [OPENSCAD, "-o", out, "-D", 'part="%s"' % part]
    for k, v in (defs or {}).items():
        cmd += ["-D", "%s=%s" % (k, v)]
    r = subprocess.run(cmd + [SCAD], capture_output=True, text=True)
    return r.stderr, "top level object is empty" in r.stderr


def load(path):
    """ASCII STL (what OpenSCAD writes) -> (n, 3, 3) array of triangles."""
    v = [l.split()[1:4] for l in open(path) if l.lstrip().startswith("vertex")]
    return np.array(v, dtype=float).reshape(-1, 3, 3)


def volume(tris):
    if not len(tris):
        return 0.0
    return abs(np.einsum("ij,ij->i", tris[:, 0], np.cross(tris[:, 1], tris[:, 2])).sum() / 6)


def mesh_report(tris):
    """(open edges, non-manifold edges, shells) after welding vertices at 1 um."""
    pts, idx = np.unique(np.round(tris.reshape(-1, 3), 3), axis=0, return_inverse=True)
    f = idx.reshape(-1, 3)
    edges = np.sort(np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]), axis=1)
    _, counts = np.unique(edges, axis=0, return_counts=True)
    parent = list(range(len(pts)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for a, b, c in f:
        ra, rb, rc = find(a), find(b), find(c)
        parent[rb] = ra
        parent[find(rc)] = ra
    shells = len({find(i) for i in set(f.ravel())})
    return int((counts == 1).sum()), int((counts > 2).sum()), shells


def main():
    quick = "--quick" in sys.argv
    failures = []
    tmp = tempfile.mkdtemp(prefix="glasses_verify_")
    out_dir = tmp if quick else os.path.join(HERE, "stl")

    print("print parts")
    jobs = ([(p, {}, "temple_") for p in PRINT_PARTS] + [(p, {"vision": "true"}, "temple_vision_") for p in VISION_PARTS]
            + [(p, C3_DEFS, "temple_c3_") for p in C3_PARTS])
    for part, defs, prefix in jobs:
        path = os.path.join(out_dir, prefix + part.replace("_print", "") + ".stl")
        err, empty = render(part, path, defs)
        part = prefix[7:] + part                 # label: "vision_top_print"
        warns = [l for l in err.splitlines() if "WARNING" in l and "Fontconfig" not in l]
        if empty or warns:
            failures.append(part)
            print("  FAIL %-22s %s" % (part, "empty" if empty else warns[0]))
            continue
        t = load(path)
        open_e, bad_e, shells = mesh_report(t)
        zmin = t[:, :, 2].min()
        size = t.reshape(-1, 3).max(0) - t.reshape(-1, 3).min(0)
        ok = open_e == 0 and bad_e == 0 and shells == 1 and abs(zmin) < 1e-3
        if not ok:
            failures.append(part)
        print("  %s %-22s %5.1f x %4.1f x %4.1f mm  %5.2f cm3  shells=%d open=%d nonmanifold=%d zmin=%.2f"
              % ("ok  " if ok else "FAIL", part, size[0], size[1], size[2], volume(t) / 1000,
                 shells, open_e, bad_e, zmin))
        if part in ("top_print", "vision_top_print"):
            for l in err.splitlines():
                if l.startswith("ECHO:"):
                    print("       " + l[7:-1])

    print("fit checks (each must be empty)")
    for name, defs in CONFIGS.items():
        if quick and defs:
            continue
        results = []
        for fc in FIT_CHECKS:
            path = os.path.join(tmp, fc + ".stl")
            if os.path.exists(path):
                os.remove(path)
            err, empty = render(fc, path, defs)
            if "ERROR" in err and not empty:
                results.append("%s ERROR" % fc)
                failures.append("%s / %s" % (name, fc))
                print("    " + [l for l in err.splitlines() if "ERROR" in l][0])
                continue
            vol = 0.0 if empty or not os.path.exists(path) else volume(load(path))
            if vol >= 0.01:
                failures.append("%s / %s" % (name, fc))
                t = load(path).reshape(-1, 3)
                results.append("%s %.2f mm3 near x %.1f..%.1f y %.1f..%.1f z %.1f..%.1f"
                               % (fc, vol, *np.ravel(list(zip(t.min(0), t.max(0))))))
            else:
                results.append("%s empty" % fc)
        print("  %s %-20s %s" % ("FAIL" if any("empty" not in r for r in results) else "ok  ",
                                 name, ", ".join(results)))

    print("\n%d failure(s)%s" % (len(failures), ": " + "; ".join(failures) if failures else ""))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())

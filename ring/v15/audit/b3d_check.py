"""build123d (OpenCascade) checks, written for this audit.

1. every STL -> OCC solid (Mesher sewing): valid?, volume (compare with trimesh numbers in mesh_check.out)
2. board fit: fresh KiCad STEP (native B-rep parts) placed in the ring, against the band / face plate / diffuser /
   lens / gems / motor lid solids; bought parts (301012 cell, LCM04084521 motor, 2.0 mm brass rods, 3x1 magnet)
   as boxes / cylinders at the listing sizes.
usage: python b3d_check.py <board.step> <board_only.step> <out/A dir>
"""
import sys, json, time, math
import build123d as b
import numpy as np
from shapely.geometry import Polygon

STEP, STEP_BOARD, A = sys.argv[1:4]
t0 = time.time()
def log(*a): print(f"[{time.time()-t0:6.0f}s]", *a, flush=True)

meta = json.load(open(f"{A}/board.json"))  # used only for WHERE the designer meant things to go; every fit is tested here
parts = {}
for p in ["band", "face_plate", "diffuser", "lens", "gems", "motor_lid"]:
    s = b.Mesher().read(f"{A}/{p}.stl")
    sol = s[0] if len(s) == 1 else b.Compound(s)
    parts[p] = sol
    log(f"STL->OCC {p}: {len(s)} shape(s), valid={all(x.is_valid for x in s)}, volume={sum(x.volume for x in s):.3f}")

# ---- board outline: KiCad vs the ring's board polygon ----
bo = b.import_step(STEP_BOARD)
bbb = bo.bounding_box()
top_face = max(bo.faces(), key=lambda f: f.area)
kpts = [(v.X, v.Y) for v in top_face.outer_wire().positions(np.linspace(0, 1, 800))]
kpoly = Polygon(kpts)
rpoly = Polygon(meta["board"])
dx = rpoly.centroid.x - kpoly.centroid.x; dy = rpoly.centroid.y - kpoly.centroid.y
from shapely import affinity
kpl = affinity.translate(kpoly, dx, dy)
haus = kpl.exterior.hausdorff_distance(rpoly.exterior)
log(f"board outline: KiCad {kpoly.area:.2f} mm2 vs ring's board polygon {rpoly.area:.2f} mm2; best shift ({dx:.3f},{dy:.3f}); "
    f"Hausdorff {haus:.3f} mm; symmetric difference {kpl.symmetric_difference(rpoly).area:.3f} mm2")
zb = meta["pcb_bot"] - bbb.min.Z
log(f"board slab z {bbb.min.Z:.3f}..{bbb.max.Z:.3f} in STEP -> placed at {meta['pcb_bot']:.3f}..{meta['pcb_bot']+bbb.max.Z-bbb.min.Z:.3f}")
shift = b.Location((dx, dy, zb))

asm = b.import_step(STEP)
comps = []
for ch in asm.children:
    comps.append((ch.label, ch.moved(shift)))
# U6 TPS7A2033 X2SON-4: KiCad has no 3D model -> 1.0 x 1.0 x 0.40 (max) box at its CPL position
u6 = b.Box(1.0, 1.0, 0.40, align=(b.Align.CENTER, b.Align.CENTER, b.Align.MIN)).moved(
    b.Location((102.82 + dx, -94.54 + dy, bbb.max.Z + zb)))
comps.append(("U6_X2SON4_box(no KiCad model)", u6))
slab = bo.moved(shift)
comps.append(("PCB_slab", slab))

# bought parts
bx, by = meta["bc"]; pb = meta["pcb_bot"]
CX, CY = 0.02, 0.0  # measured pocket centre (slicing band.stl: x -6.18..6.22, y -5.20..5.20)
cell = b.Box(12.0, 10.0, 3.0, align=(b.Align.CENTER, b.Align.CENTER, b.Align.MAX)).moved(b.Location((CX, CY, pb - 0.06)))
m = meta["motor"]
motor = b.Box(m[1] - m[0], m[3] - m[2], m[5] - m[4], align=(b.Align.MIN,) * 3).moved(b.Location((m[0], m[2], m[4])))
rods = []
for (rx, ry) in meta["charge"]:
    zlo = math.sqrt(max(meta["rb"] ** 2 - rx ** 2, 0))  # bore surface under the rod (bore axis along y)
    rods.append(b.Cylinder(1.0, pb - zlo, align=(b.Align.CENTER, b.Align.CENTER, b.Align.MIN)).moved(b.Location((rx, ry, zlo))))
mg = meta["magnet"]
magnet = b.Cylinder(1.5, 1.0, align=(b.Align.CENTER, b.Align.CENTER, b.Align.MIN)).moved(b.Location((mg[0], mg[1], mg[3])))
log(f"cell box 12x10x3 at ({CX:.2f},{CY:.2f}) z {pb-3.06:.2f}..{pb-0.06:.2f} (0.06 Kapton gap); motor {m}; rods at {meta['charge']}; magnet at {mg}")
bought = [("cell_301012_12x10x3", cell), ("motor_4.5x4.5x11.6", motor), ("rod+", rods[0]), ("rod-", rods[1]), ("magnet_3x1", magnet)]

def inter(a, s):
    try:
        if not a.bounding_box().overlaps(s.bounding_box()) if hasattr(a.bounding_box(), "overlaps") else False:
            pass
        r = a & s
        return r.volume if r else 0.0
    except Exception as e:
        return f"ERR {e}"

def bbox_hit(a, s, pad=0.0):
    A_, S_ = a.bounding_box(), s.bounding_box()
    return not (A_.max.X + pad < S_.min.X or S_.max.X + pad < A_.min.X or A_.max.Y + pad < S_.min.Y or
                S_.max.Y + pad < A_.min.Y or A_.max.Z + pad < S_.min.Z or S_.max.Z + pad < A_.min.Z)

log("== collisions (OCC boolean volume, mm3) and clearance (OCC distance, mm) ==")
rows = []
for name, c in comps + bought:
    for pn, ps in parts.items():
        if not bbox_hit(c, ps, 0.5):
            continue
        v = inter(c, ps)
        d = None
        if v == 0.0 or (isinstance(v, float) and v < 1e-6):
            try: d = c.distance_to(ps)
            except Exception as e: d = f"ERR {e}"
        rows.append((name, pn, v, d))
        flag = "COLLIDES" if isinstance(v, float) and v > 1e-4 else ("ERR" if isinstance(v, str) else "")
        log(f"  {name:38s} vs {pn:10s} overlap={v if isinstance(v,str) else round(v,4)}  gap={d if not isinstance(d,float) else round(d,3)} {flag}")
# bought parts vs board components
log("== bought parts vs board parts ==")
for bn, bs in bought:
    for name, c in comps:
        if bbox_hit(bs, c, 0.3):
            v = inter(bs, c); d = bs.distance_to(c) if (isinstance(v, float) and v < 1e-6) else None
            log(f"  {bn:22s} vs {name:38s} overlap={v if isinstance(v,str) else round(v,4)} gap={None if d is None else round(d,3)}")
# headroom summary: for each top component, gap to the nearest printed part above
log("== tightest gaps ==")
gaps = sorted([r for r in rows if isinstance(r[3], float)], key=lambda r: r[3])[:15]
for r in gaps: log(f"  {r[0]:38s} -> {r[1]:10s} {r[3]:.3f} mm")
bad = [r for r in rows if isinstance(r[2], float) and r[2] > 1e-4]
log(f"RESULT: {len(bad)} collisions", bad)

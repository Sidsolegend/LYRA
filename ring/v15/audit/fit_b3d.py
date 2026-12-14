"""build123d (OpenCascade), light version for 8 GB: KiCad STEP -> board outline fit vs the ring's board polygon,
then every board component (native B-rep) and the bought parts placed in the ring frame and saved as STL in audit/fit/
for fit_collide.py. No printed-part B-reps are built here (the 90k-triangle band as OCC faces is what ate the RAM)."""
import json, math, os, re, time
import build123d as b, numpy as np
from shapely.geometry import Polygon
from shapely import affinity
A = "v15/audit"; OA = "v15/out/A"; F = f"{A}/fit"; os.makedirs(F, exist_ok=True)
t0 = time.time(); log = lambda *a: print(f"[{time.time()-t0:5.0f}s]", *a, flush=True)
meta = json.load(open(f"{OA}/board.json"))
bo = b.import_step(f"{A}/step/board_only.step"); bbb = bo.bounding_box()
log(f"board_only.step valid={bo.is_valid} bbox z {bbb.min.Z:.3f}..{bbb.max.Z:.3f}")
top = max(bo.faces(), key=lambda f: f.area)
kpoly = Polygon([(v.X, v.Y) for v in top.outer_wire().positions(np.linspace(0, 1, 800))])
rpoly = Polygon(meta["board"])
dx, dy = rpoly.centroid.x - kpoly.centroid.x, rpoly.centroid.y - kpoly.centroid.y
kpl = affinity.translate(kpoly, dx, dy)
log(f"outline: KiCad {kpoly.area:.3f} mm2 vs ring board polygon {rpoly.area:.3f} mm2; shift ({dx:.3f},{dy:.3f}); "
    f"Hausdorff {kpl.exterior.hausdorff_distance(rpoly.exterior):.3f} mm; sym diff {kpl.symmetric_difference(rpoly).area:.3f} mm2")
# is the ring's polygon mirrored/rotated vs KiCad? compare to a mirrored fit too
km = affinity.scale(kpl, -1, 1, origin=kpl.centroid)
log(f"  (mirrored-X fit for comparison: Hausdorff {km.exterior.hausdorff_distance(rpoly.exterior):.3f} mm)")
zb = meta["pcb_bot"] - bbb.min.Z; shift = b.Location((dx, dy, zb))
log(f"board placed z {meta['pcb_bot']:.3f}..{meta['pcb_bot']+bbb.max.Z-bbb.min.Z:.3f}")
b.export_stl(bo.moved(shift), f"{F}/PCB_slab.stl", tolerance=0.005)
del bo
asm = b.import_step(f"{A}/step/board.step"); n = 0
for ch in asm.children:
    lab = re.sub(r"[^A-Za-z0-9_.+-]", "_", ch.label or f"part{n}")
    if "board" in lab.lower() and abs(ch.bounding_box().size.X - (bbb.max.X - bbb.min.X)) < 0.01: continue  # the slab itself
    s = ch.moved(shift); bb = s.bounding_box()
    b.export_stl(s, f"{F}/C_{n:02d}_{lab}.stl", tolerance=0.005); n += 1
    log(f"  comp {lab:40s} valid={s.is_valid} z {bb.min.Z:.3f}..{bb.max.Z:.3f} vol={s.volume:.4f}")
del asm
u6 = b.Box(1.0, 1.0, 0.40, align=(b.Align.CENTER, b.Align.CENTER, b.Align.MIN)).moved(
    b.Location((102.82 + dx, -94.54 + dy, meta["pcb_bot"] + bbb.max.Z - bbb.min.Z)))
b.export_stl(u6, f"{F}/C_U6_box_no_kicad_model.stl")
pb = meta["pcb_bot"]
bought = {"B_cell_301012_12x10x3": b.Box(12.0, 10.0, 3.0, align=(b.Align.CENTER, b.Align.CENTER, b.Align.MAX)).moved(b.Location((0.02, 0.0, pb - 0.06)))}
m = meta["motor"]
bought["B_motor_4.5x4.5x11.6"] = b.Box(m[1]-m[0], m[3]-m[2], m[5]-m[4], align=(b.Align.MIN,)*3).moved(b.Location((m[0], m[2], m[4])))
for i, (rx, ry) in enumerate(meta["charge"]):
    zlo = math.sqrt(max(meta["rb"]**2 - rx**2, 0))
    bought[f"B_rod{i}_d2.0"] = b.Cylinder(1.0, pb - zlo, align=(b.Align.CENTER, b.Align.CENTER, b.Align.MIN)).moved(b.Location((rx, ry, zlo)))
mg = meta["magnet"]
bought["B_magnet_3x1"] = b.Cylinder(mg[2]/2, mg[4]-mg[3], align=(b.Align.CENTER, b.Align.CENTER, b.Align.MIN)).moved(b.Location((mg[0], mg[1], mg[3])))
for k, s in bought.items():
    b.export_stl(s, f"{F}/{k}.stl"); bb = s.bounding_box()
    log(f"  bought {k:28s} x {bb.min.X:.2f}..{bb.max.X:.2f} y {bb.min.Y:.2f}..{bb.max.Y:.2f} z {bb.min.Z:.2f}..{bb.max.Z:.2f}")
log(f"wrote {n} component STLs + U6 box + {len(bought)} bought parts to {F}")

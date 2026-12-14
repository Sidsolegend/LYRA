"""manifold3d collisions / gaps: placed board components + bought parts (from fit_b3d.py) vs every printed ring part."""
import glob, os, numpy as np, trimesh, manifold3d
F = "v15/audit/fit"; OA = "v15/out/A"
def man(f):
    m = trimesh.load(f); return manifold3d.Manifold(manifold3d.Mesh(vert_properties=np.asarray(m.vertices, np.float32), tri_verts=np.asarray(m.faces, np.uint32)))
ring = {p: man(f"{OA}/{p}.stl") for p in ["band", "face_plate", "diffuser", "gems", "lens", "motor_lid"]}
rows = []
items = sorted(glob.glob(f"{F}/*.stl"))
for f in items:
    k = os.path.basename(f)[:-4]; c = man(f); st = str(c.status()).split(".")[-1]
    for p, r in ring.items():
        ov = (c ^ r).volume() if st == "NoError" else float("nan"); g = c.min_gap(r, 3.0)
        rows.append((k, p, ov, g))
        if ov > 1e-4 or g < 0.3: print(f"{k:45s} x {p:10s} overlap={ov:.4f} mm3 gap={g:.3f}{'  COLLIDES' if ov > 1e-4 else ''}", flush=True)
    if st != "NoError": print(f"{k}: manifold status {st}", flush=True)
# bought parts vs board components
B = [f for f in items if os.path.basename(f).startswith("B_")]; C = [f for f in items if not os.path.basename(f).startswith("B_")]
cm = {f: man(f) for f in C}
print("== bought parts vs board components (gap < 0.3 mm or overlap) ==")
for bf in B:
    bm = man(bf)
    for f, c in cm.items():
        ov = (bm ^ c).volume(); g = bm.min_gap(c, 1.0)
        if ov > 1e-4 or g < 0.3: print(f"{os.path.basename(bf)[:-4]:28s} x {os.path.basename(f)[:-4]:40s} overlap={ov:.4f} gap={g:.3f}", flush=True)
print("== tightest 15 component/bought -> printed part gaps ==")
for r in sorted(rows, key=lambda r: (r[2] <= 1e-4, r[3]))[:15]: print(f"  {r[0]:45s} -> {r[1]:10s} overlap={r[2]:.4f} gap={r[3]:.3f}")
bad = [r for r in rows if r[2] > 1e-4]
print(f"RESULT: {len(bad)} collisions", [(r[0], r[1], round(r[2], 4)) for r in bad])

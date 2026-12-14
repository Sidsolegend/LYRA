"""Own mesh checks (trimesh + manifold3d): validity, print pose, mid-air islands, wall thickness, PRINT-vs-assembly pose.

usage: python mesh_check.py file.stl [...]          (print-pose checks run for *_PRINT / t* files)
       python mesh_check.py --pose PRINT.stl ASSEMBLY.stl
"""
import sys, numpy as np, trimesh, manifold3d
from shapely.geometry import Polygon, MultiPolygon
from shapely.ops import unary_union

LAYER = 0.2


def validity(m):
    bodies = m.split(only_watertight=False)
    out = dict(tris=len(m.faces), watertight=m.is_watertight, winding=m.is_winding_consistent,
               bodies=len(bodies), volume=round(float(m.volume), 3) if m.is_watertight else None,
               bbox=[round(float(v), 2) for v in m.extents])
    try:
        man = manifold3d.Manifold(manifold3d.Mesh(vert_properties=np.asarray(m.vertices, np.float32),
                                                  tri_verts=np.asarray(m.faces, np.uint32)))
        out["manifold3d"] = str(man.status()).split(".")[-1]
        out["manifold_vol"] = round(man.volume(), 3)
        # bodies overlapping each other (would print as one merged lump, or hide a modelling error)
        if len(bodies) > 1:
            parts = [manifold3d.Manifold(manifold3d.Mesh(vert_properties=np.asarray(b.vertices, np.float32),
                                                         tri_verts=np.asarray(b.faces, np.uint32))) for b in bodies]
            ov = 0.0
            for i in range(len(parts)):
                for j in range(i + 1, len(parts)):
                    ov += (parts[i] ^ parts[j]).volume()
            out["body_overlap_mm3"] = round(ov, 4)
    except Exception as e:
        out["manifold3d"] = f"ERR {e}"
    return out, bodies


def to_polys(sec):
    if sec is None: return Polygon()
    try:
        return unary_union(sec.polygons_full).buffer(0)
    except Exception:
        return Polygon()


def print_pose(m):
    zmin = m.bounds[0][2]
    res = {"zmin": round(float(zmin), 4)}
    # bed contact: downward faces lying on z=zmin
    fz = m.triangles[:, :, 2].max(axis=1)
    down = m.face_normals[:, 2] < -0.99
    res["bed_contact_mm2"] = round(float(m.area_faces[down & (fz < zmin + 0.01)].sum()), 2)
    # overhang faces steeper than 45 deg below horizontal, not on the bed
    ov = (m.face_normals[:, 2] < -0.7071) & (fz > zmin + 0.05)
    res["overhang>45_mm2"] = round(float(m.area_faces[ov].sum()), 2)
    zs = np.arange(zmin + LAYER / 2, m.bounds[1][2], LAYER)
    secs = m.section_multiplane(plane_origin=[0, 0, 0], plane_normal=[0, 0, 1], heights=list(zs))
    prev = None; unsup = 0.0; islands = []; worst = (0, None)
    for z, s in zip(zs, secs):
        cur = to_polys(s)
        if prev is not None and not cur.is_empty:
            supported = prev.buffer(LAYER * 1.0)  # 45 deg self-support
            un = cur.difference(supported)
            a = un.area
            if a > 0.01:
                unsup += a * LAYER
                if a > worst[0]: worst = (a, round(float(z), 2))
            geoms = cur.geoms if isinstance(cur, MultiPolygon) else [cur]
            for g in geoms:
                if g.area > 0.02 and g.intersection(prev).area < 1e-4:
                    islands.append((round(float(z), 2), round(g.area, 2), [round(c, 1) for c in g.centroid.coords[0]]))
        prev = cur
    res["unsupported_vol_mm3"] = round(unsup, 2)
    res["worst_unsupported_layer"] = (round(worst[0], 2), worst[1])
    res["new_islands"] = islands[:8] + (["..."] if len(islands) > 8 else [])
    res["n_islands"] = len(islands)
    return res


def wall_thickness(m, n=4000, reach=5.0):
    """inward ray from n area-weighted surface samples to the opposite wall, own Moller-Trumbore on rtree candidates
    within `reach` mm only (trimesh's ray engine tests whole-part-length rays and ran out of memory on 8 GB)."""
    rng = np.random.default_rng(1)
    idx = rng.choice(len(m.faces), size=min(n, len(m.faces)), replace=False, p=m.area_faces / m.area_faces.sum())
    O = m.triangles_center[idx] - m.face_normals[idx] * 1e-4
    D = -m.face_normals[idx]
    tri = m.triangles; tree = m.triangles_tree
    t = np.full(len(idx), np.inf)
    for k in range(len(idx)):
        o, d = O[k], D[k]; e = o + d * reach
        lo = np.minimum(o, e); hi = np.maximum(o, e)
        c = np.fromiter(tree.intersection(np.r_[lo, hi]), dtype=np.int64)
        c = c[c != idx[k]]
        if len(c) == 0: continue
        v0, v1, v2 = tri[c, 0], tri[c, 1], tri[c, 2]
        e1, e2 = v1 - v0, v2 - v0
        p = np.cross(d, e2); det = (e1 * p).sum(1)
        ok = np.abs(det) > 1e-12; inv = np.where(ok, 1.0 / np.where(ok, det, 1), 0)
        s_ = o - v0; u = (s_ * p).sum(1) * inv
        q = np.cross(s_, e1); v = (q * d).sum(1) * inv; tt = (e2 * q).sum(1) * inv
        hit = ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (tt > 1e-6) & (tt <= reach)
        if hit.any(): t[k] = tt[hit].min()
    f = t[np.isfinite(t)]
    return dict(samples=len(idx), min=round(float(f.min()), 3), p1=round(float(np.percentile(f, 1)), 3),
                frac_lt_0p8=round(float((t < 0.8).mean()), 4), frac_lt_0p4=round(float((t < 0.4).mean()), 4),
                frac_ge_5mm=round(float((~np.isfinite(t)).mean()), 4))


def pose(a, b):
    A = trimesh.load(a, process=False); Bm = trimesh.load(b, process=False)
    if len(A.vertices) != len(Bm.vertices):
        # fall back: ICP on samples
        mat, cost = trimesh.registration.mesh_other(A, Bm, samples=3000, scale=False)
        return dict(method="icp", cost=round(float(cost), 5), det=round(float(np.linalg.det(mat[:3, :3])), 4))
    P = A.vertices - A.vertices.mean(0); Q = Bm.vertices - Bm.vertices.mean(0)
    U, S, Vt = np.linalg.svd(P.T @ Q)
    D = np.diag([1, 1, np.sign(np.linalg.det(Vt.T @ U.T))])
    R = Vt.T @ D @ U.T
    resid = np.abs((R @ P.T).T - Q).max()
    return dict(method="vertex-kabsch", max_residual_mm=float(f"{resid:.2e}"), det=round(float(np.linalg.det(R)), 4),
                volume_diff=round(float(abs(A.volume) - abs(Bm.volume)), 5))


if __name__ == "__main__":
    if sys.argv[1] == "--pose":
        print(sys.argv[2].split("/")[-1], "vs", sys.argv[3].split("/")[-1], pose(sys.argv[2], sys.argv[3]))
        sys.exit()
    valid_only = "--valid-only" in sys.argv; force_pose = "--print-pose" in sys.argv
    for f in [a for a in sys.argv[1:] if not a.startswith("--")]:
        m = trimesh.load(f)  # merges duplicate STL vertices
        v, bodies = validity(m)
        print(f"\n## {f}\n  validity: {v}")
        if valid_only: continue
        name = f.split("/")[-1]
        if force_pose or "PRINT" in name or name.startswith("t") or "_print" in name.lower():
            print("  print pose:", print_pose(m))
        if len(m.faces) < 400000 or force_pose:
            try: print("  wall thickness:", wall_thickness(m))
            except Exception as e: print("  wall thickness: ERR", e)

# Printability scan: find walls thinner than a 0.4 mm nozzle can print. Samples each part's surface, shoots a ray
# inward along the normal, and reports clusters where the wall is under THIN mm (ring coords for out/A parts).
#   python3 sim/thin_walls.py out/A/band.stl out/A/motor_lid.stl ...
import sys, numpy as np, trimesh
THIN = 0.45
def scan(path, n=60000):
    m = trimesh.load(path, force='mesh'); m.merge_vertices()
    pts, fi = trimesh.sample.sample_surface(m, n, seed=1)
    nrm = m.face_normals[fi]; o = pts - nrm * 1e-3
    t = np.full(len(pts), np.inf)
    for i in range(0, len(pts), 5000):                      # batches: whole-set ray tests run out of memory
        loc, ri, _ = m.ray.intersects_location(o[i:i + 5000], -nrm[i:i + 5000], multiple_hits=False)
        t[i + ri] = np.linalg.norm(loc - o[i + ri], axis=1)
    bad = t < THIN
    print('%s: %d bodies, watertight %s, %s mm | %.1f%% of the surface is on walls < %.2f mm (thinnest %.2f)' % (
        path.split('/')[-1], len(m.split(only_watertight=False)), m.is_watertight, m.extents.round(1), 100 * bad.mean(), THIN, t.min()))
    if bad.sum() > 30:
        P, T = pts[bad], t[bad]
        key = np.floor(P / 2.0).astype(int); u, inv, cnt = np.unique(key, axis=0, return_inverse=True, return_counts=True)
        inv = inv.ravel()
        for k in np.argsort(-cnt)[:8]:
            sel = inv == k
            print('    %4d samples near (%.1f, %.1f, %.1f): wall %.2f-%.2f mm' % (cnt[k], *P[sel].mean(0), T[sel].min(), np.median(T[sel])))
    return bad.mean()
if __name__ == '__main__':
    for p in sys.argv[1:]: scan(p)

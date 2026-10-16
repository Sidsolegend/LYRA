# LYRA ring v1 gems with the v2 (HBO "Lanterns") crystal surface, fitted to the v1 frame's own slots.
#   python build_gems_v1.py   (after build_ring.py; needs trimesh, manifold3d, shapely, scipy, numpy)
# Reads lyra_logo_frame_hollow.stl (this folder), the v2 gems (migrate/out/hbo_gems.stl) and the v1 designer's
# centre window (Guardians of Oa .3mf, object 6). Writes into v1/ (git-ignored: the HBO and Guardians models
# are personal-use only):
#   v1/1_ring/4_gem_*_PRINT.stl, 5_centre_window_PRINT.stl   (flat underside on the bed, crystals up)
#   v1/view/gems_assembled.stl                                (in place on the ring, for the assembled view)
# Each bar / crescent gem = its frame slot (0.1 mm clearance all round) filled from the slot floor, with the
# top surface taken from the matching v2 gem (stretched to the slot) and standing 0.1 mm proud of the face.
import os, re, zipfile, numpy as np, trimesh, manifold3d as mf
from shapely.geometry import Polygon
from scipy import ndimage
HERE = os.path.dirname(os.path.abspath(__file__))
V2 = os.path.join(HERE, 'migrate', 'out', 'hbo_gems.stl')
SRC = os.path.expanduser("~/Desktop/Guardians_Of_Oa's_Green_Lantern_Ring_-_MakerWorld_Upload.3mf")
OUT_P = os.path.join(HERE, 'v1', '1_ring'); OUT_V = os.path.join(HERE, 'v1', 'view')
CLR, PROUD, MIN_T, SLOT_D, RES = 0.10, 0.10, 0.5, 1.0, 0.05   # SLOT_D = build_ring.py GEM_D
MAG_D, MAG_T, SKIN_T = 3.0, 1.0, 0.6                          # 3 x 1 mm magnet in the frame skin hole (SKIN_T thick)
ENG = 'manifold'

frame = trimesh.load(os.path.join(HERE, 'lyra_logo_frame_hollow.stl'))
FACE = frame.bounds[0, 2]; FLOOR = FACE + SLOT_D               # face is -z (ring band coords)
sec = frame.section(plane_origin=[0, 0, FACE + 0.4], plane_normal=[0, 0, 1])
loops = sorted([Polygon(e[:, :2]).buffer(0) for e in sec.discrete], key=lambda p: -p.area)
slots = loops[1:]                                              # [0] = outer outline
def kind(p):
    c = p.centroid
    if p.contains(Polygon([(0, 0), (0.01, 0), (0, 0.01)])): return 'window'
    if abs(c.y) > 8: return 'bar_top' if c.y > 0 else 'bar_bottom'
    return 'crescent_right' if c.x > 0 else 'crescent_left'
slots = {kind(p): p for p in slots}
print('frame slots:', {k: [round(v, 1) for v in p.bounds] for k, p in slots.items()})

# --- v2 crystal height map (top surface seen from above, face +z)
g2 = trimesh.load(V2); b2 = g2.bounds
xs = np.arange(b2[0, 0], b2[1, 0], RES * 1.6); ys = np.arange(b2[0, 1], b2[1, 1], RES * 1.6)
X, Y = np.meshgrid(xs, ys); O = np.c_[X.ravel(), Y.ravel(), np.full(X.size, b2[1, 2] + 5)]
loc, ir, _ = g2.ray.intersects_location(O, np.tile([0, 0, -1.0], (len(O), 1)), multiple_hits=False)
H = np.full(X.size, np.nan); H[ir] = loc[:, 2]; H = H.reshape(X.shape)
lab, n = ndimage.label(~np.isnan(H))
comps = {}
for i in range(1, n + 1):
    m = lab == i
    if m.sum() < 200: continue
    cx, cy = X[m].mean(), Y[m].mean()
    if np.hypot(cx, cy) < 3: continue                         # lens / ring around it: not used
    if abs(cy) > 6: k = 'bar_top' if cy > 0 else 'bar_bottom'
    elif abs(cx) > 6: k = 'crescent_right' if cx > 0 else 'crescent_left'
    else: continue
    if k not in comps or m.sum() > comps[k].sum(): comps[k] = m
print('v2 gems found:', sorted(comps))

def heightfield(xg, yg, Z, zb):
    """watertight solid: top surface Z[j,i] over the grid, flat bottom at zb"""
    ny, nx = Z.shape; idx = lambda i, j, t: t * nx * ny + j * nx + i
    Xg, Yg = np.meshgrid(xg, yg)
    V = np.vstack([np.c_[Xg.ravel(), Yg.ravel(), Z.ravel()], np.c_[Xg.ravel(), Yg.ravel(), np.full(Z.size, zb)]])
    F = []
    for j in range(ny - 1):
        for i in range(nx - 1):
            a, b, c, d = idx(i, j, 0), idx(i + 1, j, 0), idx(i + 1, j + 1, 0), idx(i, j + 1, 0)
            F += [[a, c, b], [a, d, c]]                       # top faces -z (outward = toward the face)
            a, b, c, d = idx(i, j, 1), idx(i + 1, j, 1), idx(i + 1, j + 1, 1), idx(i, j + 1, 1)
            F += [[a, b, c], [a, c, d]]
    for i in range(nx - 1):
        for j, s in ((0, 1), (ny - 1, -1)):
            a, b, c, d = idx(i, j, 0), idx(i + 1, j, 0), idx(i + 1, j, 1), idx(i, j, 1)
            F += [[a, b, c], [a, c, d]] if s > 0 else [[a, c, b], [a, d, c]]
    for j in range(ny - 1):
        for i, s in ((0, 1), (nx - 1, -1)):
            a, b, c, d = idx(i, j, 0), idx(i, j + 1, 0), idx(i, j + 1, 1), idx(i, j, 1)
            F += [[a, c, b], [a, d, c]] if s > 0 else [[a, b, c], [a, c, d]]
    m = trimesh.Trimesh(V, np.array(F), process=True)
    if m.volume < 0: m.invert()
    return m

def prism(poly, z0, z1):
    ring = np.array(poly.exterior.coords)[:-1]
    if not poly.exterior.is_ccw: ring = ring[::-1]
    p = mf.Manifold.extrude(mf.CrossSection([ring]), z1 - z0).translate([0, 0, z0]).to_mesh()
    return trimesh.Trimesh(p.vert_properties[:, :3], p.tri_verts)

gems = {}
for k in ('bar_top', 'bar_bottom', 'crescent_left', 'crescent_right'):
    slot = slots[k].buffer(-CLR, join_style=2)
    m2 = comps[k]; h = np.where(m2, H, np.nan)
    _, (ji, ii) = ndimage.distance_transform_edt(np.isnan(h), return_indices=True)
    h = h[ji, ii]                                             # fill outside the v2 gem with nearest crystal
    jj, iii = np.where(m2); X0, X1, Y0, Y1 = xs[iii.min()], xs[iii.max()], ys[jj.min()], ys[jj.max()]
    rel = np.clip(h - np.nanmax(H[m2]), -0.9, 0)               # crystal relief below its highest point
    x0, y0, x1, y1 = slot.bounds
    xg = np.arange(x0 - 0.1, x1 + 0.1 + RES, RES); yg = np.arange(y0 - 0.1, y1 + 0.1 + RES, RES)
    Xg, Yg = np.meshgrid(xg, yg)
    u = np.clip((Xg - x0) / (x1 - x0), 0, 1); v = np.clip((Yg - y0) / (y1 - y0), 0, 1)
    ci = np.clip(np.searchsorted(xs, X0 + u * (X1 - X0)), 0, len(xs) - 1)
    cj = np.clip(np.searchsorted(ys, Y0 + v * (Y1 - Y0)), 0, len(ys) - 1)
    o = np.maximum(SLOT_D + PROUD + rel[cj, ci], MIN_T)          # thickness outward from the slot floor
    hf = heightfield(xg, yg, FLOOR - o, FLOOR)
    gems[k] = trimesh.boolean.intersection([hf, prism(slot, FLOOR - 4, FLOOR)], engine=ENG)
# magnet: sits in the round hole through the frame skin and sticks MAG_T - SKIN_T out of it -> pocket under the gem
sk = frame.section(plane_origin=[0, 0, FLOOR + SKIN_T / 2], plane_normal=[0, 0, 1])
hole = [Polygon(e[:, :2]) for e in sk.discrete if 2.5 < np.ptp(e[:, 0]) < 4.0]
if hole:
    hc = hole[0].centroid; depth = MAG_T - SKIN_T + 0.15
    pk = trimesh.creation.cylinder(radius=MAG_D / 2 + 0.15, height=depth + 0.2, sections=64)
    pk.apply_translation([hc.x, hc.y, FLOOR - depth / 2 + 0.1])
    key = 'bar_top' if hc.y > 0 else 'bar_bottom'
    gems[key] = trimesh.boolean.difference([gems[key], pk], engine=ENG)
    print('magnet pocket under %s at (%.2f, %.2f): %.1f dia x %.2f deep' % (key, hc.x, hc.y, MAG_D + 0.3, depth))

# --- centre window: the v1 designer's own (taller circles), flipped onto the ring and narrowed like the frame
def load3mf(n):
    s = zipfile.ZipFile(SRC).read(f'3D/Objects/object_{n}.model').decode()
    v = np.array(re.findall(r'<vertex x="([-\d.e]+)" y="([-\d.e]+)" z="([-\d.e]+)"', s), float)
    t = np.array(re.findall(r'<triangle v1="(\d+)" v2="(\d+)" v3="(\d+)"', s), int)
    return trimesh.Trimesh(v, t, process=True)
FRAME_SX = 13.2 / 14.07                                       # = build_ring.py FRAME_SX
win = load3mf(6); T = np.eye(4); T[0, 0] = -1; T[2, 2] = -1; win.apply_transform(T)
win.apply_scale([FRAME_SX, 1, SLOT_D / win.extents[2]])          # thinner like the gems (circles kept, flattened)
c = slots['window'].centroid; wb = win.bounds
win.apply_translation([c.x - wb.mean(0)[0], c.y - wb.mean(0)[1], FLOOR - wb[1, 2]])
gems['centre_window'] = win

ok = True
for k, g in gems.items():
    hit = trimesh.boolean.intersection([g, frame], engine=ENG)
    v = hit.volume if len(hit.faces) else 0.0
    t = g.extents[2]
    print('%-15s %s mm  watertight %s  vs frame %.3f mm3  proud of face %.2f mm' %
          (k, np.round(g.extents, 2), g.is_watertight, v, FACE - g.bounds[0, 2]))
    ok &= g.is_watertight and v < 0.05
os.makedirs(OUT_P, exist_ok=True); os.makedirs(OUT_V, exist_ok=True)
FLIP = trimesh.transformations.rotation_matrix(np.pi, [1, 0, 0])
names = {'bar_top': '4a_gem_bar_magnet_end', 'bar_bottom': '4b_gem_bar', 'crescent_left': '4c_gem_crescent_left',
         'crescent_right': '4d_gem_crescent_right', 'centre_window': '5_centre_window'}
for k, g in gems.items():
    p = g.copy(); p.apply_transform(FLIP); cc = p.bounds.mean(0); p.apply_translation([-cc[0], -cc[1], -p.bounds[0, 2]])
    p.export(os.path.join(OUT_P, names[k] + '_PRINT.stl'))
trimesh.util.concatenate(list(gems.values())).export(os.path.join(OUT_V, 'gems_assembled.stl'))
print('RESULT:', 'PASS' if ok else 'FAIL')

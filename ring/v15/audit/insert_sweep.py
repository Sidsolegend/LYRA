"""Insertion sweep for the v1.5 build (README steps 8 and 9), written for this audit.

Every part moves straight down (-z) into its final pose. A straight-down move sweeps, for each (x, y), the column from
the part's lowest point there up to the sky. So the swept volume of a part is the union of vertical prisms over its
footprint, from its bottom up. Where that intersects the printed band, the part hits the band on the way down. Depth
reported = how far the part still has to travel after first contact (top of the intersection minus the part bottom).

Run nominal and with FDM shrink (pockets / holes print ~0.15 mm small): footprints grown 0.15 mm laterally, rods
+0.075 mm in radius. manifold3d only (low memory).
    python insert_sweep.py          (from ring/v15)
"""
import json, os, sys, numpy as np, trimesh, manifold3d as mf
from shapely.geometry import Polygon, Point, box as sbox
from shapely.ops import unary_union
from shapely.geometry.polygon import orient
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
O = os.path.join(HERE, 'out', 'A'); I = json.load(open(os.path.join(O, 'board.json')))
PB, PT = I['pcb_bot'], I['pcb_bot'] + I['pcb_t']; BCX, BCZ = I['bc']; RB = I['rb']
PADS = json.load(open(os.path.join(HERE, 'kicad', 'pads.json')))
SKY = 40.0
HAND = ('U5', 'D2', 'C30', 'C31'); HAND_LIFT, FILLET_H = 0.15, 0.5
JOINT_H, JOINT_R = 0.8, 0.6; ROD_R, RING_R, RING_H = 1.0, 1.35, 0.3
KAPTON, BAT, BAT_GAP = 0.06, (12.0, 10.0, 3.0), 0.1
WIRE_R = 0.3

def tm2mf(m):
    m = m.copy(); m.merge_vertices()
    return mf.Manifold(mf.Mesh(vert_properties=np.asarray(m.vertices, np.float32), tri_verts=np.asarray(m.faces, np.uint32)))
def load(n): return tm2mf(trimesh.load(os.path.join(O, n + '.stl'), force='mesh', process=True))
def column(poly, z0, grow=0.0):
    p = poly.buffer(grow, join_style=2) if grow else poly
    polys = list(p.geoms) if hasattr(p, 'geoms') else [p]
    out = mf.Manifold()
    for q in polys:
        q = orient(q, 1.0)                                   # CCW outer / CW holes, or manifold extrudes nothing
        cs = mf.CrossSection([list(q.exterior.coords)[:-1]] + [list(r.coords)[:-1] for r in q.interiors])
        out = out + mf.Manifold.extrude(cs, SKY - z0).translate([0, 0, z0])
    return out

band = load('band'); lid = load('motor_lid'); plate = load('face_plate'); diff = load('diffuser')
print('band status', band.status(), 'vol %.1f' % band.volume())

# ---------------------------------------------------------------- the build: parts with footprint + bottom z
def pc(ref, n='1'):
    p = next(q for q in PADS if q['ref'] == ref and q['pad'] == n); return (p['x0'] + p['x1']) / 2, (p['y0'] + p['y1']) / 2
parts = []                                               # (group, name, footprint polygon, bottom z)
parts.append(('board', 'PCB + top parts (whole outline)', Polygon(I['board']), PB))
sc = trimesh.load(os.path.join(HERE, 'kicad', 'board.glb'))
for name in sc.graph.nodes_geometry:                    # same transform as check_board_3d.py
    T, g = sc.graph[name]; m = sc.geometry[g].copy(); m.apply_transform(T)
    if m.area <= 0 or m.extents.max() * 1000 > 15: continue
    v = m.vertices; X, Z, Y = v[:, 0] * 1000 - 100, PB + v[:, 1] * 1000, 100 - v[:, 2] * 1000
    if Z.min() < PB - 0.06:                              # bottom-side body (hand soldered: sits HAND_LIFT lower)
        parts.append(('board', 'bottom part ' + name.split('/')[-1][:30], sbox(X.min(), Y.min(), X.max(), Y.max()), Z.min() - HAND_LIFT))
for p in PADS:
    if p['ref'] in HAND: parts.append(('board', 'fillet %s.%s' % (p['ref'], p['pad']), sbox(p['x0'], p['y0'], p['x1'], p['y1']), PB - FILLET_H))
for k, r in (('B+', 'TP_BP'), ('B-', 'TP_BN'), ('M+', 'TP_MP'), ('M-', 'TP_MN')):
    parts.append(('board', 'wire joint ' + k, Point(*pc(r)).buffer(JOINT_R, 32), PB - JOINT_H))
rods = [pc('TP_CHGP'), pc('TP_CHGN')]
for (x, y), nm in zip(rods, ('+', '-')):
    zb = BCZ + np.sqrt(RB ** 2 - (x - BCX) ** 2)        # rod end filed flush with the finger hole
    parts.append(('rods', 'rod %s (%.2f mm long)' % (nm, PB - zb), Point(x, y).buffer(ROD_R, 48), zb))
    parts.append(('rods', 'rod %s solder ring' % nm, Point(x, y).buffer(RING_R, 48), PB - RING_H))
bx0, bx1 = BCX - BAT[0] / 2, BCX + BAT[0] / 2
bz1 = PB - BAT_GAP; bz0 = bz1 - BAT[2]
parts.append(('battery', 'cell 12x10x3 folded under the board', sbox(bx0, -BAT[1] / 2, bx1, BAT[1] / 2), bz0))
m = I['motor']
parts.append(('motor', 'motor 4.5x4.5x11.6 hanging on its leads', sbox(m[0], m[2], m[1], m[3]), m[4]))
# leads: the 0.6 mm wires as ROUTED by fit_routes.py (A* through the free space at the seated pose), cut into
# 0.5 mm pieces; each piece sweeps from its own lowest point.
from shapely.geometry import LineString
W = np.load(os.path.join(HERE, 'audit', 'wire_paths.npz'))
for k in W.files:
    pm = W[k]; grp = 'battery' if k.startswith('battery') else 'motor'
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pm, axis=0), axis=1))]
    for s0 in np.arange(0, d[-1], 0.5):
        sel = pm[(d >= s0) & (d <= s0 + 0.6)]
        if len(sel) < 2: continue
        parts.append((grp, 'lead %s piece @%.1f mm' % (k.split('_', 1)[1], s0), LineString(sel[:, :2]).buffer(WIRE_R, 16), sel[:, 2].min() - WIRE_R))
def sweep(obstacle, oname, grow, rodgrow, only=None):
    hits = []
    for grp, nm, fp, zb in parts:
        if only and grp not in only: continue
        g = rodgrow if nm.startswith('rod ') and 'ring' not in nm else grow
        c = column(fp, zb, g)
        if c.volume() < 0.5 * fp.area * (SKY - zb): print('  (skip degenerate footprint: %s, area %.4f)' % (nm, fp.area)); continue
        x = c ^ obstacle
        v = x.volume()
        if v > 1e-4:
            b = x.bounding_box()                              # (xmin, ymin, zmin, xmax, ymax, zmax)
            hits.append((b[5] - zb, nm, v, b))
    hits.sort(key=lambda h: -h[0])
    return hits

for label, grow, rodgrow in (('NOMINAL', 0.0, 0.0), ('FDM -0.15 (pockets print small)', 0.15, 0.075)):
    print('\n===== STEP 8: board assembly lowered straight down into the band [%s]' % label)
    hits = sweep(band, 'band', grow, rodgrow)
    if not hits: print('  PASS: nothing hits the band on the way down')
    for d, nm, v, b in hits:
        print('  HIT  %-42s first contact %.2f mm before seated, overlap %.4f mm3 at x %.2f..%.2f y %.2f..%.2f z %.2f..%.2f'
              % (nm, d, v, b[0], b[3], b[1], b[4], b[2], b[5]))
print('\n===== STEP 9: motor lid down onto the seated assembly (nominal)')
seated = mf.Manifold()
for grp, nm, fp, zb in parts:
    if grp in ('board',): continue
    zt = PB if grp != 'board' else PT
    seated = seated + mf.Manifold.extrude(mf.CrossSection([list(orient(fp if not hasattr(fp, 'geoms') else max(fp.geoms, key=lambda q: q.area), 1.0).exterior.coords)[:-1]]), max(zt - zb, 0.01)).translate([0, 0, zb])
lid_bb = lid.bounding_box(); print('  lid bbox z %.2f..%.2f' % (lid_bb[2], lid_bb[5]))
lv = (lid ^ seated).volume(); lb = (lid ^ band).volume()
print('  lid vs seated motor / leads / cell: overlap %.4f mm3 %s' % (lv, 'PASS' if lv < 1e-4 else 'FAIL'))
print('  lid vs band (glue faces touch by design): overlap %.4f mm3 %s' % (lb, 'PASS' if lb < 1e-3 else 'FAIL'))
# lid swept down from above: column of its footprint vs everything already there (band + seated parts + board)
lid_mesh = trimesh.load(os.path.join(O, 'motor_lid.stl'), force='mesh'); lfp = unary_union([Polygon(t) for t in lid_mesh.vertices[lid_mesh.faces][:, :, :2] if Polygon(t).area > 1e-9])
print('  (lid footprint %.2f mm2)' % lfp.area)

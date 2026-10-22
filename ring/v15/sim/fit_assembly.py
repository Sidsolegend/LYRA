# LYRA ring v1.5 - full assembly fit: the real board (KiCad 3D export) in the printed ring WITH the build details
# the plain fit check leaves out:
#   - hand-soldered bottom parts sitting higher than their 3D models, plus solder fillets on their pads
#   - solder joints on the wire pads, solder rings where the brass rods meet the charge pads, Kapton under the cell
#   - battery and motor leads as 30 AWG tubes, ROUTED by a 3D path search through the free space that is left
#     (band, cell, motor, parts, joints and the other wires all block), with the tightest bend reported
#   - clearance margins (not just collisions), and what a 3D printer's undersized pockets (~0.15 mm) would do
#   python3 sim/fit_assembly.py [kicad/board.glb]   (needs kicad/pads.json from sim/dump_pads.py; run_all.sh makes both)
import os, sys, json, heapq, numpy as np, trimesh
from scipy import ndimage
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
O = os.path.join(HERE, 'out', 'A'); I = json.load(open(os.path.join(O, 'board.json')))
PB = I['pcb_bot']; BCX = I['bc'][0]
PADS = json.load(open(os.path.join(HERE, 'kicad', 'pads.json')))
GLB = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, 'kicad', 'board.glb')

A = dict(
    HAND=('U5', 'D2', 'C30', 'C31'), HAND_LIFT=0.15,   # hand-soldered parts sit ~0.1-0.2 mm proud of the pads
    FILLET_H=0.5,                                      # solder fillet height up a part's end terminal
    WIRE_OD=0.6,                                       # 30 AWG silicone wire (0.25 mm copper, ~0.6 mm over the jacket)
    JOINT_H=0.8, JOINT_R=0.6,                          # flat wire joint on a bare pad: stripped copper lying on the pad + fillet (keep under 0.8 mm)
    ROD_RING=(1.35, 0.3),                              # solder ring round a soldered 2 mm rod: outer radius, height
    KAPTON=0.06,                                       # tape over the programming pads (between board and cell) and on the motor's top
    BAT=(12.0, 10.0, 3.0), BAT_GAP=0.1,                # cell (x across the finger, y along it, z) and its gap to the board
    BAT_LEADS_Y=(-1.0, 1.0),                           # where the two leads leave the protection-board end (x = -6), ring y
    MOTOR_LEADS_DX=(-0.6, 0.6),                        # motor leads leave the centre of its +y end face, +-0.6 mm apart
    BEND_MIN=1.2,                                      # silicone wire: bend radius >= ~2 x OD
    FDM=0.15,                                          # FDM pockets / holes print about this much small
)
WR = A['WIRE_OD'] / 2
OUT = []
def report(level, block, msg): OUT.append(level); print('  %-4s %-24s %s' % (level, block, msg))

# ------------------------------------------------------------------ geometry
def load(n):
    m = trimesh.load(os.path.join(O, n + '.stl'), force='mesh', process=True); m.merge_vertices()
    for o, nn in (((0, 0, PB - 3.5), (0, 0, 1)), ((0, 0, PB + 4.0), (0, 0, -1)),
                  ((-12.5, 0, 0), (1, 0, 0)), ((12.5, 0, 0), (-1, 0, 0)), ((0, -11, 0), (0, 1, 0)), ((0, 11, 0), (0, -1, 0))):
        m = m.slice_plane(o, nn, cap=True)
    return m
solids = {n: load(n) for n in ('band', 'motor_lid', 'face_plate', 'diffuser')}
m = I['motor']; MOT = (m[0], m[1], m[2], m[3], m[4], m[5] + A['KAPTON'])     # motor + its Kapton layer
bx0, bx1 = BCX - A['BAT'][0] / 2, BCX + A['BAT'][0] / 2; by0, by1 = -A['BAT'][1] / 2, A['BAT'][1] / 2
bz1 = PB - A['BAT_GAP']; bz0 = bz1 - A['BAT'][2]
BAT = (bx0, bx1, by0, by1, bz0, bz1)
def box_dist(P, b):
    """signed distance to an axis box (negative inside)"""
    lo, hi = np.array(b[0::2]), np.array(b[1::2]); c = (lo + hi) / 2; h = (hi - lo) / 2
    q = np.abs(P - c) - h
    return np.linalg.norm(np.maximum(q, 0), axis=1) + np.minimum(q.max(1), 0)

# board parts from the GLB (same transform as check_board_3d.py)
sc = trimesh.load(GLB); pts = []
for name in sc.graph.nodes_geometry:
    T, g = sc.graph[name]; mm = sc.geometry[g].copy(); mm.apply_transform(T)
    if mm.area <= 0 or mm.extents.max() * 1000 > 15: continue
    p, _ = trimesh.sample.sample_surface(mm, max(16, int(mm.area * 1e6 * 12)), seed=3)
    pts.append(np.c_[p[:, 0] * 1000 - 100, 100 - p[:, 2] * 1000, PB + p[:, 1] * 1000])
P = np.vstack(pts)
bottom = P[:, 2] < PB - 0.06                                   # part bodies under the board (bare-pad copper stays put)
P[bottom, 2] -= A['HAND_LIFT']
top_pts, bot_pts = P[P[:, 2] > PB + 0.5], P[bottom]
# solder fillets on the hand parts' pads, joints on the wire pads, rod solder rings
def pad(ref, n='1'): return next(p for p in PADS if p['ref'] == ref and p['pad'] == n)
def pc(p): return ((p['x0'] + p['x1']) / 2, (p['y0'] + p['y1']) / 2)
rng = np.random.default_rng(4)
def fill_box(x0, x1, y0, y1, z0, z1, n): return np.c_[rng.uniform(x0, x1, n), rng.uniform(y0, y1, n), rng.uniform(z0, z1, n)]
def fill_cyl(x, y, r, z0, z1, n, r_in=0.0):
    a = rng.uniform(0, 2 * np.pi, n); rr = np.sqrt(rng.uniform(r_in ** 2, r ** 2, n))
    return np.c_[x + rr * np.cos(a), y + rr * np.sin(a), rng.uniform(z0, z1, n)]
fillets = np.vstack([fill_box(p['x0'], p['x1'], p['y0'], p['y1'], PB - A['FILLET_H'], PB, 300) for p in PADS if p['ref'] in A['HAND']])
WIRE_PADS = {'B+': 'TP_BP', 'B-': 'TP_BN', 'M+': 'TP_MP', 'M-': 'TP_MN'}
joints = {k: pc(pad(r)) for k, r in WIRE_PADS.items()}
joint_pts = np.vstack([fill_cyl(x, y, A['JOINT_R'], PB - A['JOINT_H'], PB, 600) for x, y in joints.values()])
rods = [pc(pad('TP_CHGP')), pc(pad('TP_CHGN'))]
ring_pts = np.vstack([fill_cyl(x, y, A['ROD_RING'][0], PB - A['ROD_RING'][1], PB, 600, 1.0) for x, y in rods])

# ------------------------------------------------------------------ 1. clearances
def clearance(Q, name):
    """smallest gap from points Q to the printed parts / cell / motor (negative = collision)"""
    worst, who = 1e9, ''
    for k, s in solids.items():
        if not len(s.faces): continue
        d = np.concatenate([trimesh.proximity.signed_distance(s, Q[i:i + 4000]) for i in range(0, len(Q), 4000)])
        g = -d.max()
        if g < worst: worst, who = g, k
    for k, b in (('cell', BAT), ('motor', MOT)):
        g = box_dist(Q, b).min()
        if g < worst: worst, who = g, k
    return worst, who
print('LYRA ring v1.5 full assembly fit (solder, wires, tape, tolerances)')
groups = [('top parts (JLC)', top_pts[top_pts[:, 2] > PB + 1.2]), ('bottom parts (+%.2f lift)' % A['HAND_LIFT'], bot_pts), ('bottom solder fillets', fillets),
          ('wire-pad joints', joint_pts), ('rod solder rings', ring_pts)]
margins = {}
for name, Q in groups:
    g, who = clearance(Q, name); margins[name] = g
    lvl = 'FAIL' if g < 0 else ('WARN' if g < A['FDM'] else 'PASS')
    report(lvl, name, '%s %.2f mm from the %s%s' % ('COLLIDES' if g < 0 else 'closest gap', abs(g) if g < 0 else g, who,
           '  (a printed pocket ~%.2f mm small would touch)' % A['FDM'] if 0 <= g < A['FDM'] else ''))
kap = A['BAT_GAP'] - A['KAPTON']
report('PASS' if kap > 0 else 'FAIL', 'Kapton under the cell', '%.2f mm tape in the %.2f mm board-to-cell gap leaves %.2f mm' % (A['KAPTON'], A['BAT_GAP'], kap))
# pocket margins for the big parts (nominal gaps the printer has to hold)
for name, b in (('cell pocket', BAT), ('motor pocket', MOT)):
    s = solids['band']; c = np.array([(b[0] + b[1]) / 2, (b[2] + b[3]) / 2, (b[4] + b[5]) / 2])
    Q = fill_box(*b, 6000); Q = Q[np.abs(box_dist(Q, b)) < 0.05] if False else Q
    surf = []
    for ax in range(3):
        for side in (0, 1):
            if ax == 2 and side == 0: continue                  # the face it rests on (pocket floor) touches by design
            q = fill_box(b[0], b[1], b[2], b[3], b[4] + 0.25, b[5], 1500); q[:, ax] = b[2 * ax + side]; surf.append(q)   # sides above the curved floor it rests on
    S = np.vstack(surf); d = np.concatenate([trimesh.proximity.signed_distance(s, S[i:i + 4000]) for i in range(0, len(S), 4000)])
    g = -d.max(); margins[name] = g
    report('FAIL' if g < 0 else ('WARN' if g < A['FDM'] else 'PASS'), name, 'closest gap to the band %.2f mm%s' % (g,
           '  (a printed pocket ~%.2f mm small would pinch: sand or test-fit)' % A['FDM'] if 0 <= g < A['FDM'] else ''))

# ------------------------------------------------------------------ 2. wire routing (3D path search)
H = 0.1
def route_grid(x0, x1, y0, y1, z0):
    xs = np.arange(x0, x1, H); ys = np.arange(y0, y1, H); zs = np.arange(z0, PB - 0.05, H)
    G = np.stack(np.meshgrid(xs, ys, zs, indexing='ij'), -1).reshape(-1, 3)
    occ = solids['band'].contains(G) | (box_dist(G, BAT) < 0) | (box_dist(G, MOT) < 0)
    occ = occ.reshape(len(xs), len(ys), len(zs))
    def mark(Q):
        i = np.round((Q[:, 0] - xs[0]) / H).astype(int); j = np.round((Q[:, 1] - ys[0]) / H).astype(int); k = np.round((Q[:, 2] - zs[0]) / H).astype(int)
        ok = (i >= 0) & (i < len(xs)) & (j >= 0) & (j < len(ys)) & (k >= 0) & (k < len(zs)); occ[i[ok], j[ok], k[ok]] = True
    for Q in (bot_pts, fillets, ring_pts): mark(Q)
    return xs, ys, zs, occ, mark
def astar(free, start, goal_mask):
    nb = [(a, b, c) for a in (-1, 0, 1) for b in (-1, 0, 1) for c in (-1, 0, 1) if (a, b, c) != (0, 0, 0)]
    gi = np.argwhere(goal_mask); gc = gi.mean(0)
    h = lambda n: np.linalg.norm(np.array(n) - gc) * 0.9
    dist = {start: 0.0}; prev = {}; pq = [(h(start), start)]
    while pq:
        f, n = heapq.heappop(pq)
        if goal_mask[n]:
            path = [n]
            while path[-1] in prev: path.append(prev[path[-1]])
            return path[::-1], dist[n]
        for d in nb:
            q = (n[0] + d[0], n[1] + d[1], n[2] + d[2])
            if not (0 <= q[0] < free.shape[0] and 0 <= q[1] < free.shape[1] and 0 <= q[2] < free.shape[2]) or not free[q]: continue
            nd = dist[n] + np.sqrt(d[0] ** 2 + d[1] ** 2 + d[2] ** 2)
            if nd < dist.get(q, 1e18): dist[q] = nd; prev[q] = n; heapq.heappush(pq, (nd + h(q), q))
    return None, None
def bend_radius(path_mm):
    """tightest bend of the routed wire once it relaxes (path smoothed over ~1 mm)"""
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path_mm, axis=0), axis=1))]
    if d[-1] < 1.5: return np.inf
    s = np.arange(0, d[-1], 0.2); Pp = np.c_[[np.interp(s, d, path_mm[:, k]) for k in range(3)]].T
    k = 5; Ps = np.array([Pp[max(0, i - k):i + k + 1].mean(0) for i in range(len(Pp))])
    rmin = np.inf
    for i in range(3, len(Ps) - 3):
        a, b, c = Ps[i - 3], Ps[i], Ps[i + 3]
        ab, bc, ca = np.linalg.norm(b - a), np.linalg.norm(c - b), np.linalg.norm(a - c)
        area = np.linalg.norm(np.cross(b - a, c - a)) / 2
        if area > 1e-6: rmin = min(rmin, ab * bc * ca / (4 * area))
    return rmin
ball = ndimage.generate_binary_structure(3, 1); ball = ndimage.iterate_structure(ball, int(np.ceil(WR / H)))
def route(label, wires, region):
    """wires: [(name, exit point, outward direction, pad key)]; routes them one after the other"""
    xs, ys, zs, occ, mark = route_grid(*region)
    ok_all = True
    for name, ex, dirv, key in wires:
        free = ~ndimage.binary_dilation(occ, ball)
        jx, jy = joints[key]
        X, Y, Z = np.meshgrid(xs, ys, zs, indexing='ij')
        goal = ((X - jx) ** 2 + (Y - jy) ** 2 <= A['JOINT_R'] ** 2) & (Z >= PB - A['JOINT_H'])
        free |= goal
        st = np.array(ex) + np.array(dirv) * (WR + 0.2)        # just clear of the face (grid rounding)
        sidx = tuple(np.round((st - [xs[0], ys[0], zs[0]]) / H).astype(int))
        inside = all(0 <= sidx[i] < occ.shape[i] for i in range(3))
        if not inside or not free[sidx]:
            report('FAIL', label + ' ' + name, 'no room for the lead to leave the %s at (%.1f, %.1f, %.2f)' % ('cell' if label == 'battery' else 'motor', *st))
            ok_all = False; continue
        path, L = astar(free, sidx, goal)
        if path is None:
            report('FAIL', label + ' ' + name, 'no path to its pad (%s) with %.1f mm wire' % (key, A['WIRE_OD'])); ok_all = False; continue
        pm = np.array([[xs[i], ys[j], zs[k]] for i, j, k in path])
        r = bend_radius(pm)
        report('PASS' if r >= A['BEND_MIN'] else 'WARN', label + ' ' + name,
               'routed %.1f mm to %s; tightest bend r %.1f mm%s' % (L * H, key, r, '' if r >= A['BEND_MIN'] else ' (< %.1f: pre-bend it)' % A['BEND_MIN']))
        tube = np.vstack([pm + rng.normal(0, 1, pm.shape) / np.linalg.norm(rng.normal(0, 1, pm.shape), axis=1, keepdims=True) * WR * rng.uniform(0, 1, (len(pm), 1)) for _ in range(6)])
        mark(tube)                                          # later wires go round this one
    return ok_all
cx = (MOT[0] + MOT[1]) / 2; cz = (MOT[4] + MOT[5]) / 2
route('battery', [('lead B+', (bx0, A['BAT_LEADS_Y'][0], (bz0 + bz1) / 2), (-1, 0, 0), 'B+'),
                  ('lead B-', (bx0, A['BAT_LEADS_Y'][1], (bz0 + bz1) / 2), (-1, 0, 0), 'B-')], (-10.2, -5.4, -3.5, 6.5, PB - 2.6))
route('motor', [('lead 1', (cx + A['MOTOR_LEADS_DX'][0], MOT[3], cz), (0, 1, 0), 'M+'),
                ('lead 2', (cx + A['MOTOR_LEADS_DX'][1], MOT[3], cz), (0, 1, 0), 'M-')], (5.8, 12.2, 4.0, 9.8, MOT[4] - 0.2))

n = {k: OUT.count(k) for k in ('PASS', 'WARN', 'FAIL')}
print('RESULT: %(PASS)d pass, %(WARN)d warn, %(FAIL)d fail' % n)
raise SystemExit(1 if n['FAIL'] else 0)

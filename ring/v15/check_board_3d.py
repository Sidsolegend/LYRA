# v1.5 final 3D fit: the REAL routed board (KiCad GLB export with every part's 3D model) placed in the ring and
# tested point-by-point against the printed parts and the battery block under it.
#   kicad-cli pcb export glb --subst-models -o board.glb kicad/lyra_ring.kicad_pcb
#   python check_board_3d.py board.glb
# Ring coords (build_ring.py): x across the finger, y along it, z up (face up); board coords = ring x / y.
import sys, os, json, numpy as np, trimesh
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'out', 'A'); INFO = json.load(open(os.path.join(OUT, 'board.json')))
PCB_BOT = INFO['pcb_bot']; BCX = INFO['bc'][0]
sc = trimesh.load(sys.argv[1])
def to_ring(p):                               # glTF metres (x, up, y_kicad) -> ring mm; KiCad origin 100,100 = ring 0,0
    X, Zup, Y = p[:, 0] * 1000, p[:, 1] * 1000, p[:, 2] * 1000
    return np.c_[X - 100.0, 100.0 - Y, PCB_BOT + Zup]
def load(n):
    m = trimesh.load(os.path.join(OUT, n + '.stl'), force='mesh', process=True); m.merge_vertices()
    return max(m.split(only_watertight=True), key=lambda q: q.volume) if not m.is_watertight else m
def crop(m, lo, hi):                          # keep only the slab around the board (whole-mesh point tests run out of memory)
    for o, n in ((lo, (0, 0, 1)), (hi, (0, 0, -1)), ((-10.6, 0, 0), (1, 0, 0)), ((10.6, 0, 0), (-1, 0, 0)),
                 ((0, -10.6, 0), (0, 1, 0)), ((0, 10.6, 0), (0, -1, 0))):
        m = m.slice_plane(o, n, cap=True)
    return m
solids = {n: load(n) for n in ('band', 'face_plate', 'diffuser', 'lens')}
bat = trimesh.creation.box(extents=[12.0, 10.0, 3.0])          # 301012 cell (build_ring.py BAT), right under the board
bat.apply_translation([BCX, 0, PCB_BOT - 0.1 - 1.5]); solids['battery'] = bat
pts = []
for name in sc.graph.nodes_geometry:
    T, g = sc.graph[name]
    m = sc.geometry[g].copy(); m.apply_transform(T)
    if m.area <= 0 or m.extents.max() * 1000 > 15: continue   # skip the bare board (checked by build_ring.py), keep parts + copper
    p, _ = trimesh.sample.sample_surface(m, max(8, int(m.area * 1e6 * 1.5)))   # ~1.5 points per mm^2
    pts.append(to_ring(p))
P = np.vstack(pts)
zlo, zhi = P[:, 2].min() - 0.5, P[:, 2].max() + 0.5
solids = {k: crop(v, (0, 0, zlo), (0, 0, zhi)) for k, v in solids.items()}
print('board points %d | extent x %.2f..%.2f  y %.2f..%.2f  z %.2f..%.2f'
      % (len(P), P[:, 0].min(), P[:, 0].max(), P[:, 1].min(), P[:, 1].max(), P[:, 2].min(), P[:, 2].max()))
bx = np.array(INFO['board']); print('board.json outline x %.2f..%.2f  y %.2f..%.2f (the export must line up with it)'
      % (bx[:, 0].min(), bx[:, 0].max(), bx[:, 1].min(), bx[:, 1].max()))
print('tallest top part: %.2f mm above the board | lowest bottom part: %.2f mm below it'
      % (P[:, 2].max() - (PCB_BOT + INFO['pcb_t']), PCB_BOT - P[:, 2].min()))
bad = 0
for k, s in solids.items():
    if len(s.faces) == 0: print(f'  {k:10s}: clear (nowhere near the board)'); continue
    inside = np.concatenate([s.contains(P[i:i + 1500]) for i in range(0, len(P), 1500)])   # batches: whole-set ray tests run out of memory
    if inside.any():
        Q = P[inside]; d = np.abs(np.concatenate([trimesh.proximity.signed_distance(s, Q[i:i + 500]) for i in range(0, len(Q), 500)])); deep = d > 0.05
        n = int(deep.sum()); bad += n
        if n:
            q = P[inside][deep]
            print(f'  {k:10s}: {n} points inside (max {d[deep].max():.2f} mm) around x {q[:,0].min():.1f}..{q[:,0].max():.1f}, '
                  f'y {q[:,1].min():.1f}..{q[:,1].max():.1f}, z {q[:,2].min():.2f}..{q[:,2].max():.2f}')
        else: print(f'  {k:10s}: touches only (<0.05 mm)')
    else: print(f'  {k:10s}: clear')
print('RESULT:', 'PASS - nothing on the real board hits the ring parts' if bad == 0 else f'FAIL - {bad} points collide')

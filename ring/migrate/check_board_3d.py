# Final 3D fit: the REAL routed board (KiCad GLB export with every part's 3D model) placed in the
# ring (band coords) and tested point-by-point against the printed parts.
#   kicad-cli pcb export glb --subst-models -o board.glb kicad/lyra_ring.kicad_pcb
#   python check_board_3d.py board.glb
import sys, os, numpy as np, trimesh
HERE = os.path.dirname(os.path.abspath(__file__))
sc = trimesh.load(sys.argv[1])
PCB_BOT = -14.37                              # board underside in the ring (build_ring.py: pcb_bot)
def to_ring(p):                               # glTF metres (x, up, Y_pcb) -> ring band coords (mm)
    X, Zup, Y = p[:, 0] * 1000, p[:, 1] * 1000, p[:, 2] * 1000
    return np.c_[-(X - 100.0), 100.0 - Y, PCB_BOT - Zup]
def load(n):
    m = trimesh.load(os.path.join(HERE, n), force='mesh', process=True); m.merge_vertices()
    return max(m.split(only_watertight=True), key=lambda q: q.volume) if not m.is_watertight else m
solids = {'frame': load('lyra_logo_frame_hollow.stl'), 'band': load('lyra_band_US10.stl'), 'diffuser': load('lyra_diffuser.stl')}
# battery block (10 x 12 x 3 under the board, build_ring.py)
bat = trimesh.creation.box(extents=[10, 12, 3]); bat.apply_translation([0, 0, PCB_BOT + 1.5])
solids['battery'] = bat
# every component / copper mesh in the export, sampled densely
pts, owner = [], []
for name in sc.graph.nodes_geometry:
    T, g = sc.graph[name]
    m = sc.geometry[g].copy(); m.apply_transform(T)
    if m.area <= 0: continue
    n = max(8, int(m.area * 1e6 * 1.5))        # ~1.5 points per mm^2
    p, _ = trimesh.sample.sample_surface(m, n)
    pts.append(to_ring(p)); owner += [name] * len(p)
P = np.vstack(pts); owner = np.array(owner)
print('board points', len(P), ' height above board (max): %.2f mm' % (PCB_BOT - P[:, 2].min() - 0.8))
bad = 0
for k, s in solids.items():
    inside = s.contains(P)
    # points merely touching a surface are not collisions: require > 0.05 mm penetration
    if inside.any():
        d = np.abs(trimesh.proximity.signed_distance(s, P[inside]))
        deep = d > 0.05
        n = int(deep.sum()); bad += n
        if n:
            q = P[inside][deep]
            print(f'  {k:9s}: {n} points inside (max {d[deep].max():.2f} mm) around x {q[:,0].min():.1f}..{q[:,0].max():.1f}, '
                  f'y {q[:,1].min():.1f}..{q[:,1].max():.1f}, z {q[:,2].min():.2f}..{q[:,2].max():.2f}')
        else: print(f'  {k:9s}: touches only (<0.05 mm)')
    else: print(f'  {k:9s}: clear')
print('RESULT:', 'PASS - nothing on the real board hits the ring parts' if bad == 0 else f'FAIL - {bad} points collide')

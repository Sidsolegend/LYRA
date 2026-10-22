# Assembled lantern dock (look only, NOT for printing): the 60 % lantern parts stacked, the charging centre
# (socket + removable peg) on the body's emblem mount circle, and the ring docked on the peg. Writes
# ../v1/view/lantern_dock_ASSEMBLED.stl (+ _with_ring). RING=v15 uses the v1.5 dock parts in v15/ and the v1.5 ring
# (../v15/out/A), and writes v15/view/ (all git-ignored: derived from the licensed lantern / ring models). Stacking is by the parts' own outlines: the designer's
# file has no assembly, so treat it as a close preview, not an exact fit.
import os, json, numpy as np, trimesh
HERE = os.path.dirname(os.path.abspath(__file__)); RING = os.path.dirname(HERE)
RINGV = os.environ.get('RING', 'v1')
PARTS = HERE if RINGV == 'v1' else os.path.join(HERE, 'v15')
OUT = os.path.join(RING, 'v1', 'view') if RINGV == 'v1' else os.path.join(PARTS, 'view')
L = lambda n: trimesh.load(os.path.join(PARTS, n + '.stl'))
R = trimesh.transformations.rotation_matrix
body = L('lantern_body_hollow_60')
bz0, bz1 = body.bounds[0, 2], body.bounds[1, 2]
base = L('lantern_base_60'); base.apply_translation([0, 0, bz0])                     # widest middle at the body foot
# top cap: sits on the body's top rim (the highest level where the body is still > 40 mm wide), not on its peg
_zr = max(z for z in np.linspace(bz1 - 15, bz1 - 0.2, 80) if np.ptp(body.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1]).bounds[:, 0]) > 40)
top = L('lantern_top_60')
_tz = [z for z in np.linspace(top.bounds[0, 2] + 0.2, top.bounds[1, 2] - 0.2, 80) if np.ptp(top.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1]).bounds[:, 0]) > 40]
top.apply_translation([0, 0, _zr - (min(_tz) if _tz else top.bounds[0, 2])])
hd = L('lantern_handle_60'); hd.apply_transform(R(np.pi / 2, [0, 1, 0]))
hd.apply_transform(R(np.pi / 2, [0, 0, 1]))
if np.ptp(hd.vertices[hd.vertices[:, 2] > hd.bounds[1, 2] - 1, 0]) < np.ptp(hd.vertices[hd.vertices[:, 2] < hd.bounds[0, 2] + 1, 0]):
    hd.apply_transform(R(np.pi, [1, 0, 0]))
hd.apply_translation([-hd.bounds.mean(0)[0], -hd.bounds.mean(0)[1], top.bounds[1, 2] - hd.bounds[0, 2] - 1.0])

# the body's emblem mount: the circle on its +x flat face (found from the mesh: outer r ~18.5, inner r ~12,
# face plane x ~30.9). The rings' hub and the charging socket both centre on it, so the peg comes out of it.
_c = body.triangles_center; _n = body.face_normals
_m = (_c[:, 0] > 27) & (np.abs(_c[:, 1]) < 22) & (_c[:, 2] > -16) & (_c[:, 2] < 24) & (np.abs(_n[:, 0]) < 0.5)
_P2 = np.c_[_c[_m, 1], _c[_m, 2]]
_x = np.linalg.lstsq(np.c_[2 * _P2, np.ones(len(_P2))], (_P2 ** 2).sum(1), rcond=None)[0]
CY, CZc = _x[0], _x[1]; CR = np.sqrt(_x[2] + CY ** 2 + CZc ** 2)
PLANE = body.vertices[(np.abs(body.vertices[:, 1] - CY) < CR) & (np.abs(body.vertices[:, 2] - CZc) < CR), 0].max()

rings = L('lantern_center_rings_60'); rings.apply_transform(R(-np.pi / 2, [1, 0, 0]))   # thin axis vertical
rings.apply_transform(R(np.pi / 2, [0, 0, 1]))                                         # hub side (was -y) -> +x
_v = rings.vertices; _hub = (_v[:, 0] > _v[:, 0].max() - 12) & (np.abs(_v[:, 1] - _v[_v[:, 0] > _v[:, 0].max() - 12, 1].mean()) < 15)
_hy, _hz, _hx = _v[_hub, 1].mean(), _v[_hub, 2].mean(), _v[_hub, 0].min()
rings.apply_translation([PLANE - _hx, CY - _hy, CZc - _hz])
ANCHOR = np.array([PLANE, CY, 0.0])
# the wire hoops must clear the body at this height: grow them about the hub (x/y only) until they do
# (meshes aren't closed volumes: ring surface points are tested against the body outline at each height;
#  the hub itself sits on the mount and is left out)
from shapely.geometry import Polygon as _P, Point as _Pt
from shapely.prepared import prep as _prep
_zs = np.arange(rings.bounds[0, 2] - 1, rings.bounds[1, 2] + 1.5, 0.5)
_out = {}
for _z in _zs:
    _s = body.section(plane_origin=[0, 0, _z], plane_normal=[0, 0, 1])
    _out[round(_z, 1)] = _prep(max([_P(e[:, :2]) for e in _s.discrete], key=lambda q: q.area).buffer(0.5)) if _s else None
def _inside(m):
    p, _ = trimesh.sample.sample_surface(m, 20000, seed=1)
    p = p[~((p[:, 0] > PLANE - 4) & (np.abs(p[:, 1] - CY) < 15))]
    n = 0
    for q in p:
        k = round(_zs[np.argmin(np.abs(_zs - q[2]))], 1)
        if _out.get(k) is not None and _out[k].contains(_Pt(q[0], q[1])): n += 1
    return n
# the designer's hoop is a loose loop (it has to slide over the lantern's wide ends), so its hub stands proud
# of the body: keep the hub on the circle's axis and move it out until the hoop clears the body
ring_scale = 1.0; STANDOFF = 0.0
while STANDOFF < 25 and _inside(rings) > 0:
    rings.apply_translation([0.5, 0, 0]); STANDOFF += 0.5
# dock centre: ring coords (axis y into the lantern, face up = -z) -> lantern: out of the mount along +x
D = np.eye(4); D[:3, :3] = [[0, -1, 0], [-1, 0, 0], [0, 0, -1]]
dock = [L('lantern_center_socket_60'), L('lantern_peg_removable')]
D[:3, 3] = [PLANE + STANDOFF + dock[0].bounds[1, 1], CY, CZc - 0.87]               # socket back (its max y) on the hub's back, on the circle's axis
for m in dock: m.apply_transform(D)
lantern = trimesh.util.concatenate([base, body, top, hd, rings] + dock)
# print file for the enlarged rings (designer's print pose = the raw part; its x and z are horizontal here)
rp = L('lantern_center_rings_60'); rp.apply_scale([ring_scale, 1.0, ring_scale])
rc = rp.bounds.mean(0); rp.apply_translation([-rc[0], -rc[1], -rp.bounds[0, 2]])
rp.export(os.path.join(RING, 'v1', '2_lantern_dock', 'center_rings_PRINT.stl') if RINGV == 'v1' else os.path.join(PARTS, 'lantern_center_rings_60_PRINT.stl'))
disp = L('lantern_display_plug'); disp.apply_transform(D)                           # peg out, emblem plug in
display_lantern = trimesh.util.concatenate([base, body, top, hd, rings, dock[0], disp])
os.makedirs(OUT, exist_ok=True)
lantern.export(os.path.join(OUT, 'lantern_dock_ASSEMBLED.stl'))
display_lantern.export(os.path.join(OUT, 'lantern_dock_ASSEMBLED_display_plug.stl'))
if RINGV == 'v1':
    ringp = [trimesh.load(os.path.join(RING, f)) for f in ('lyra_band_US10.stl', 'lyra_logo_frame_hollow.stl', 'lyra_diffuser.stl')]
    g = os.path.join(OUT, 'gems_assembled.stl')
    if os.path.exists(g): ringp.append(trimesh.load(g))
else:
    # same pose as build_dock.py: face down (180 deg about y), bore on (0, -0.87), centred along y
    V15 = os.path.join(RING, 'v15', 'out', 'A'); BCX, BCZ = json.load(open(os.path.join(V15, 'board.json')))['bc']
    ringp = [trimesh.load(os.path.join(V15, n + '.stl')) for n in ('band', 'face_plate', 'diffuser', 'gems', 'lens', 'motor_lid')]
    for m in ringp: m.apply_transform(R(np.pi, [0, 1, 0])); m.apply_translation([BCX, 0, -0.87 + BCZ])
    _dy = -ringp[0].bounds[:, 1].mean()
    for m in ringp: m.apply_translation([0, _dy, 0])
    trimesh.util.concatenate(ringp).export(os.path.join(OUT, 'ring_v15_ASSEMBLED.stl'))
for m in ringp: m.apply_transform(D)
trimesh.util.concatenate([lantern] + ringp).export(os.path.join(OUT, 'lantern_dock_ASSEMBLED_with_ring.stl'))
e = lantern.extents
print('lantern dock assembled: %.0f x %.0f x %.0f mm' % (e[0], e[1], e[2]))
print('emblem mount circle: centre y %.1f z %.1f, r %.1f, on the face at x %.1f; hub stands %.1f mm off it (rings original size)' % (CY, CZc, CR, PLANE, STANDOFF))
for nm, m in (('peg in', lantern), ('display plug in', display_lantern)):
    print('  %-16s sticks out %.1f mm from the mount' % (nm, m.bounds[1, 0] - PLANE))

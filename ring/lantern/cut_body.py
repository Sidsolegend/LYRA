# Cut the lantern body (v15/lantern_body_hollow_60.stl) into three pieces so each prints in under 2 h on the P1S.
# The pieces line up on thin printed collars inside the bore, 5 mm into each piece (collar A: lower-middle, B: middle-upper).
# Glue each collar into the lower piece first, then the next piece onto it (superglue or PLA glue).
# Run with ring/.venv/bin/python (trimesh, manifold3d, shapely).
import os, sys
import numpy as np, trimesh, manifold3d as mf
from shapely.geometry import Point

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, 'v15', 'lantern_body_hollow_60.stl')
CUTS = (45.0, 87.0)   # three pieces, each under 2 h on the P1S; both cuts go through one plain ring of wall
COLLAR_H, COLLAR_T, COLLAR_FIT, COLLAR_GAP = 10.0, 1.2, 0.2, 8.0

m = trimesh.load(SRC)
m.apply_translation(-m.bounds[0])                     # sit it on z = 0
M = mf.Manifold(mf.Mesh(vert_properties=np.asarray(m.vertices, np.float32), tri_verts=np.asarray(m.faces, np.uint32)))
assert M.status() == mf.Error.NoError, M.status()

# alignment: a thin collar (a C-ring, the gap leaves room for the dock wires) slides into the bore of both halves
# across the cut. It follows the narrowest bore within COLLAR_H/2 of the cut, 0.2 mm loose. The wall itself is
# too thin and too decorative for pins anywhere.
from shapely.geometry import Polygon, box
def bore_at(z):
    s = m.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1]); shp = None
    for loop in s.discrete:
        P = Polygon(loop[:, :2]).buffer(0); shp = P if shp is None else shp.symmetric_difference(P)
    g = max(getattr(shp, 'geoms', [shp]), key=lambda g: g.area)
    assert len(g.interiors) >= 1, 'no bore at z %.1f' % z
    return max((Polygon(i) for i in g.interiors), key=lambda p: p.area)   # the main bore (small pockets in the wall don't count)
def make_collar(cut_z, tag):
    bore = None
    for z in np.linspace(cut_z - COLLAR_H / 2, cut_z + COLLAR_H / 2, 21):
        b0 = bore_at(z); bore = b0 if bore is None else bore.intersection(b0)
    outer = bore.buffer(-COLLAR_FIT)
    c2 = outer.difference(outer.buffer(-COLLAR_T))
    cx, cy = bore.centroid.x, bore.centroid.y
    c2 = c2.difference(box(bore.bounds[0] - 1, cy - COLLAR_GAP / 2, cx, cy + COLLAR_GAP / 2))   # gap toward -x (the emblem side)
    collar = trimesh.creation.extrude_polygon(c2, COLLAR_H)
    print('collar %s at z %.0f: %.1f x %.1f mm' % (tag, cut_z, outer.bounds[2] - outer.bounds[0], outer.bounds[3] - outer.bounds[1]))
    cm = collar.copy(); cm.apply_translation((0, 0, cut_z - COLLAR_H / 2))
    C = mf.Manifold(mf.Mesh(vert_properties=np.asarray(cm.vertices, np.float32), tri_verts=np.asarray(cm.faces, np.uint32)))
    ov = (M ^ C).volume()
    print('  overlap with the body: %.3f mm3' % ov); assert ov < 0.01
    collar.export(os.path.join(HERE, 'v15', 'lantern_body_collar_%s_PRINT.stl' % tag))

for i, z in enumerate(CUTS):
    make_collar(z, 'AB'[i])

def flip(part):                       # upside down: the flat cut face on the bed
    part = part.mirror((0, 0, 1))
    return part.translate((0, 0, -part.bounding_box()[2]))
lower = M.trim_by_plane((0, 0, -1), -CUTS[0])
middle = flip(M.trim_by_plane((0, 0, 1), CUTS[0]).trim_by_plane((0, 0, -1), -CUTS[1]))
upper = flip(M.trim_by_plane((0, 0, 1), CUTS[1]))

for name, part in (('lantern_body_1_lower_PRINT.stl', lower), ('lantern_body_2_middle_PRINT.stl', middle), ('lantern_body_3_upper_PRINT.stl', upper)):
    part = part.simplify(0.01)                         # the source mesh has 1.4 M triangles: too many for the slicer
    assert part.status() == mf.Error.NoError and part.num_vert() > 0
    mesh = part.to_mesh()
    t = trimesh.Trimesh(mesh.vert_properties[:, :3], mesh.tri_verts, process=False)
    print(name, 'volume %.1f cm3' % (t.volume / 1000), 'faces', len(t.faces), 'size', np.round(t.extents, 1).tolist())
    t.export(os.path.join(HERE, 'v15', name))

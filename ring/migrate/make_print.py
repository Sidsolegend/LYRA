# Print-ready copies of the v2 ring parts: rotated to the print orientation and dropped onto the bed
# (z = 0), centred on x/y. Reads out/*.stl from build_ring.py, writes out/*_PRINT.stl.
#   band, size test, liner: finger hole vertical (the ring's y axis -> z); the band then needs tree
#                           supports from the build plate only (cavity / pockets overhang)
#   frame, gems:            as assembled (flat underside on the bed, face up)
import os, numpy as np, trimesh
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'out') + '/'
AXIS_UP = trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0])      # ring y -> z
PARTS = {'ring_size_test_US10': AXIS_UP, 'hbo_band_US10': AXIS_UP, 'hbo_liner': AXIS_UP,
         'hbo_frame': np.eye(4), 'hbo_gems': np.eye(4)}
for name, R in PARTS.items():
    m = trimesh.load(OUT + name + '.stl'); m.apply_transform(R)
    c = m.bounds.mean(0); m.apply_translation([-c[0], -c[1], -m.bounds[0, 2]])
    m.export(OUT + name + '_PRINT.stl')
    print('%-24s %s mm, %d bodies, on bed: %.3f' % (name + '_PRINT', np.round(m.extents, 2), len(m.split(only_watertight=False)), m.bounds[0, 2]))

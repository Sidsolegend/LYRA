# v1.5 test-print kits for both variants: out/A, out/B (from build_ring.py) -> print_A/, print_B/ (git-ignored).
# Every file is oriented for printing and on the bed (z = 0).
import os, json, numpy as np, trimesh
from trimesh.creation import box
HERE = os.path.dirname(os.path.abspath(__file__))
R = trimesh.transformations.rotation_matrix
ENG = 'manifold'
def bed(m):
    m = m.copy(); c = m.bounds.mean(0); m.apply_translation([-c[0], -c[1], -m.bounds[0, 2]]); return m
def bx(x0, x1, y0, y1, z0, z1):
    b = box(extents=[x1 - x0, y1 - y0, z1 - z0]); b.apply_translation([(x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2]); return b
for V in 'AB':
    src = os.path.join(HERE, 'out', V); dst = os.path.join(HERE, 'print_' + V); os.makedirs(dst, exist_ok=True)
    L = lambda n: trimesh.load(os.path.join(src, n + '.stl'))
    band, face, gems, lens, diff = L('band'), L('face_plate'), L('gems'), L('lens'), L('diffuser')
    info = json.load(open(os.path.join(src, 'board.json')))
    out = {}
    b = band.copy(); b.apply_transform(R(np.pi / 2, [1, 0, 0])); out['1_band_PRINT'] = b      # finger hole vertical
    f = face.copy(); f.apply_transform(R(np.pi, [1, 0, 0])); out['2_face_plate_PRINT'] = f     # face down
    d = diff.copy(); d.apply_transform(R(np.pi, [1, 0, 0])); out['3_diffuser_PRINT'] = d
    out['4_gems_PRINT'] = gems.copy()                                                          # flat side down
    out['5_lens_PRINT'] = lens.copy()
    if os.path.exists(os.path.join(src, 'motor_lid.stl')):                                     # top (flat, flush) on the bed
        ml_ = L('motor_lid'); ml_.apply_transform(R(np.pi, [1, 0, 0])); out['6_motor_lid_PRINT'] = ml_
    # test kit
    cut = bx(-20, 20, -2.5, 2.5, -30, 30)
    sl = [trimesh.boolean.intersection([m, cut], engine=ENG) for m in (band, face, gems, lens, diff)]
    sl = trimesh.util.concatenate([m for m in sl if len(m.faces)]); sl.apply_transform(R(np.pi / 2, [1, 0, 0]))
    out['t1_profile_slice_wearable'] = sl
    from shapely.geometry import Polygon, Point
    bp = Polygon(info['board'])
    plate = trimesh.creation.extrude_polygon(bp, info['pcb_t'])
    tz = Polygon(info['touch_zone']) if 'touch_zone' in info else Point(info['bc'][0], 0).buffer(4.3, 64)
    env = bp.buffer(-0.3, join_style=2).difference(tz.buffer(0.5, join_style=2))      # tallest-part envelope (not over the touch pads)
    tops = trimesh.creation.extrude_polygon(env, info['top_h']); tops.apply_translation([0, 0, info['pcb_t']])
    out['t2_board_dummy_tallest_parts'] = trimesh.util.concatenate([plate, tops])
    out['t3_battery_dummy_301012'] = bx(0, 10, 0, 12, 0, 3.0)
    out['t4_motor_dummy_4.5x4.5x11.6'] = bx(0, 4.5, 0, 11.6, 0, 4.5)
    # t5 hole test (v1.5 sizes), left to right: brass rod 2.0 / 2.1 / 2.2 (ring uses 2.1), pogo barrel 1.5 / 1.6 / 1.7
    # (dock uses 1.6), magnet pockets 3.1 / 3.2 / 3.3 x 1.1 deep (face plate uses 3.3). One notch on the rod end.
    from trimesh.creation import cylinder
    plate = bx(0, 46, 0, 10, 0, 4.5); cuts = [bx(-0.1, 1.0, 4.5, 5.5, -0.1, 4.6)]
    for k, (d, depth) in enumerate([(2.0, 5), (2.1, 5), (2.2, 5), (1.5, 5), (1.6, 5), (1.7, 5), (3.1, 1.1), (3.2, 1.1), (3.3, 1.1)]):
        c = cylinder(radius=d / 2, height=depth + 0.2, sections=64); c.apply_translation([3 + k * 5, 5, 4.5 - depth / 2 + 0.1 if depth < 5 else 2.25]); cuts.append(c)
    out['t5_hole_test_v15'] = trimesh.boolean.difference([plate] + cuts, engine=ENG)
    for k, m in out.items():
        m = bed(m); m.export(os.path.join(dst, k + '.stl'))
        print('%s  %-34s %s mm  %.1f g' % (V, k, np.round(m.extents, 1), abs(m.volume) / 1000 * 1.24))
    trimesh.util.concatenate([band, face, gems, lens] + ([L('motor_lid')] if os.path.exists(os.path.join(src, 'motor_lid.stl')) else [])).export(os.path.join(dst, 'view_ASSEMBLED_dont_print.stl'))

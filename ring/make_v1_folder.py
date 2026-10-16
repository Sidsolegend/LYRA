# Fills ring/v1/ (git-ignored) with everything to print for ring v1, after build_ring.py and build_gems_v1.py:
#   0_print_tests/  quick prints that check fits and touch before anything else
#   1_ring/         ring parts (+ gems from build_gems_v1.py), oriented and on the bed
#   view/           the whole ring assembled (look only, don't print)
import os, shutil, numpy as np, trimesh
from trimesh.creation import box, cylinder
HERE = os.path.dirname(os.path.abspath(__file__)); V1 = os.path.join(HERE, 'v1')
T0, R1, VW = (os.path.join(V1, d) for d in ('0_print_tests', '1_ring', 'view'))
for d in (T0, R1, VW): os.makedirs(d, exist_ok=True)
ENG = 'manifold'
def bed(m):
    m = m.copy(); c = m.bounds.mean(0); m.apply_translation([-c[0], -c[1], -m.bounds[0, 2]]); return m
def bx(x0, x1, y0, y1, z0, z1):
    b = box(extents=[x1 - x0, y1 - y0, z1 - z0]); b.apply_translation([(x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2]); return b
def zc(x, y, r, z0, z1):
    c = cylinder(radius=r, height=z1 - z0, sections=64); c.apply_translation([x, y, (z0 + z1) / 2]); return c
def notches(m, n, y):          # n small V-free notches on the -x edge = which coupon this is
    w = m.bounds
    return trimesh.boolean.difference([m] + [bx(w[0, 0] - 1, w[0, 0] + 0.8, y + i * 2.0, y + i * 2.0 + 1.0, -1, 20) for i in range(n)], engine=ENG)

# ---- 1_ring
shutil.copy(os.path.join(HERE, 'ring_size_test_US10.stl'), os.path.join(T0, 'a_ring_size_test_US10.stl'))
shutil.copy(os.path.join(HERE, 'lyra_band_US10_PRINT.stl'), os.path.join(R1, '1_band_US10_PRINT.stl'))
frame = trimesh.load(os.path.join(HERE, 'lyra_logo_frame_hollow.stl'))
bed(frame).export(os.path.join(R1, '2_logo_frame_PRINT.stl'))                 # face (-z) down on the bed
shutil.copy(os.path.join(HERE, 'lyra_diffuser_PRINT.stl'), os.path.join(R1, '3_diffuser_PRINT.stl'))
for old in ('0_ring_size_test_US10.stl',):
    if os.path.exists(os.path.join(R1, old)): os.remove(os.path.join(R1, old))

# ---- 0_print_tests
band = trimesh.load(os.path.join(HERE, 'lyra_band_US10.stl')); diff = trimesh.load(os.path.join(HERE, 'lyra_diffuser.stl'))
# b) touch coupons: same plastic as the ring over the touch pads (diffuser 2.3 + window 1.0 = 3.3 mm), and
#    thinner ones for comparison. Lay one on a TTP223 module's pad, touch the top, watch the module's LED.
stack = (diff.bounds[1, 2] - diff.bounds[0, 2]) + 1.0     # + centre window (build_gems_v1 SLOT_D)
for n, t in ((1, round(stack, 1)), (2, 3.0), (3, 2.0)):
    c = notches(bx(-11, 11, -11, 11, 0, t), n, -9)
    bed(c).export(os.path.join(T0, 'b%d_touch_coupon_%.1fmm.stl' % (n, t)))
# c) hole test (one plate): brass charge pin 1.5/1.6/1.7, dock pogo 1.6, magnet 3.2/3.3 - left to right
hp = bx(0, 34, 0, 9, 0, 5)
cuts = [zc(3 + 4 * i, 4.5, d / 2, -1, 6) for i, d in enumerate((1.5, 1.6, 1.7, 1.6))]
cuts += [zc(21.5, 4.5, 1.6, 4.0 - 1.2, 6), zc(28.5, 4.5, 1.65, 4.0 - 1.2, 6)]      # 3.2 / 3.3 magnet pockets 1.2 deep
bed(trimesh.boolean.difference([hp] + cuts, engine=ENG)).export(os.path.join(T0, 'c_hole_test.stl'))
# d) pocket test: the real battery pocket (11 x 13, 3.9 deep) and coin-motor pocket (6.6 dia, 3.0 deep)
pp = bx(0, 27, 0, 17, 0, 4.6)
pk = [bx(1.5, 12.5, 2, 15, 4.6 - 3.9, 5), zc(20, 8.5, 3.3, 4.6 - 3.0, 5)]
bed(trimesh.boolean.difference([pp] + pk, engine=ENG)).export(os.path.join(T0, 'd_battery_motor_pocket_test.stl'))
# e) wearable 5 mm slice through the middle of the real ring (band + frame + diffuser + window/gems), cut
#    across the finger at the battery/PCB stack: wear it to feel the height above and below the finger
win = os.path.join(VW, 'gems_assembled.stl')
sl = [band, frame, diff] + ([trimesh.load(win)] if os.path.exists(win) else [])
cut = bx(-20, 20, -2.5, 2.5, -30, 20)
sl = [trimesh.boolean.intersection([m, cut], engine=ENG) for m in sl]
sl = trimesh.util.concatenate([m for m in sl if len(m.faces)])
sl.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))   # lies flat
bed(sl).export(os.path.join(T0, 'e_profile_slice_wearable.stl'))
# f) printed copy of the REAL board (KiCad 3D export, every part as a bump) + battery and motor stand-ins:
#    put battery + board + diffuser into the printed band and frame; the frame must close flush
import subprocess, tempfile
glb = os.path.join(tempfile.gettempdir(), 'lyra_board_fit.glb')
subprocess.run(['/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli', 'pcb', 'export', 'glb', '--subst-models',
                '-o', glb, os.path.join(HERE, 'kicad', 'lyra_ring.kicad_pcb')], check=True, capture_output=True)
sc = trimesh.load(glb); ms = []
for nm in sc.graph.nodes_geometry:
    Tm, gname = sc.graph[nm]; m = sc.geometry[gname].copy(); m.apply_transform(Tm)
    if m.area > 0: ms.append(m)
pcb = trimesh.util.concatenate(ms); pcb.apply_scale(1000.0)
pcb.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))   # glTF y-up -> z-up
pl = bx(*np.r_[pcb.bounds[0, :2], pcb.bounds[1, :2]][[0, 2, 1, 3]], pcb.bounds[0, 2], pcb.bounds[0, 2] + 0.8)
bed(trimesh.util.concatenate([pl, pcb])).export(os.path.join(T0, 'f_board_dummy_real_heights.stl'))
bed(bx(0, 10, 0, 12, 0, 3.0)).export(os.path.join(T0, 'g_battery_dummy_301012.stl'))
bed(zc(0, 0, 3.0, 0, 2.7)).export(os.path.join(T0, 'h_motor_dummy_6x2.7.stl'))

# ---- view: assembled ring (band, frame, diffuser, gems)
parts = [band, frame, diff]
g = os.path.join(VW, 'gems_assembled.stl')
if os.path.exists(g): parts.append(trimesh.load(g))
FLIP = trimesh.transformations.rotation_matrix(np.pi, [1, 0, 0])               # face up for viewing
asm = trimesh.util.concatenate(parts); asm.apply_transform(FLIP)
asm.export(os.path.join(VW, 'ring_v1_ASSEMBLED.stl'))
for f in ('ring_v1_ASSEMBLED.3mf',):
    if os.path.exists(os.path.join(VW, f)): os.remove(os.path.join(VW, f))
e = asm.extents
print('assembled v1: %.1f wide x %.1f long x %.1f tall mm' % (e[0], e[1], e[2]))
for d in (T0, R1):
    for f in sorted(os.listdir(d)):
        if f.endswith('.stl'):
            m = trimesh.load(os.path.join(d, f))
            print('%-14s %-40s %s mm  %.1f g  on bed %.2f' % (os.path.basename(d), f, np.round(m.extents, 1), abs(m.volume) / 1000 * 1.24, m.bounds[0, 2]))

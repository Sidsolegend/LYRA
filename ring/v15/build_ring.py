# LYRA ring v1.5 - HBO "Lanterns" face (v2 size) with v1's simple stack: ONE board right under the face,
# battery (301012, wired) under the board, wired 6 mm coin motor in the band, charge rods from the bore.
# JLC assembles the board's TOP; the bottom side holds only 0805 / SOT-23 parts, hand-soldered.
#   python3 build_ring.py   (trimesh, manifold3d, shapely, numpy, rtree). Outputs -> out/ (git-ignored:
#   the HBO model is personal-use only). Writes out/board.json for the KiCad scripts.
#
# Ring coordinates (mm): x across the finger, y along the finger, z up toward the face.
# Stack (z up): finger | skin | battery | board | top parts | face-plate skin | gems (flush with the rims)
import os, re, zipfile, json, sys
import numpy as np, trimesh, shapely.geometry as sg
import manifold3d as mf
VARIANT = os.environ.get('VARIANT', 'A').upper()   # A: battery under the board | B: battery under the palm

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'out') + '/'
SRC = os.path.expanduser('~/Downloads/Green_Latern_Ring_Colored_3mf.3mf')
S = 1.3                     # designer's print scale
BORE_D = 19.8               # US 10
MIN_WALL = 1.0
SKIN = 0.6                  # plastic over the finger, and the face plate under the gems
SEG = 192

BAT = (12.0, 10.0, 3.0)     # 301012 turned 90 deg: 12 across the finger, 10 along it (longer bottom strips); wired
BAT_CLR = 0.2               # pocket clearance round the cell (check with the pocket test print + the real cell)
PCB_T = 1.0                 # 4-layer 1.0 mm (JLC Economic PCBA needs >= 1.0 mm on 4 layers)
BAT_GAP = 0.1               # battery top -> board underside
TOP_H = 1.54                # tallest top part on the real v1 board (KiCad 3D export)
TOP_CLR = 0.17
GEM_T = 1.0                 # gems / lens thickness (flush with the rims, 0.1 proud like v1)
FRAME_WALL = 0.8            # side wall round the board cavity
BOT_H = 1.1 + 0.6           # bottom parts: U5 (SOT-23-5) is 1.64 mm in the 3D check; hand soldering sits higher -> 2.0 mm room
WIRE_POCKET = 1.0           # solder-joint pockets for battery / motor wires under the board
DIVIDER = 0.5               # wall between the cell and the motor: one full nozzle line (0.3 mm doesn't print: sim/thin_walls.py)
MOTOR = (4.5, 11.6, 4.5)    # LCM04084521-B1 (LCSC C2992359): x across, y along the finger, z; wires soldered on
MOTOR_CLR = 0.2
MOTOR_DROP = 0.8            # motor sits this much lower: the M+ pad (and its wire joint) is over the motor's top
MOTOR_LEAD = 1.2            # pocket runs on past the motor's +y end: room for its leads to leave and bend up to M+/M- (sim/fit_assembly.py)
ROD_RELIEF = (1.6, 1.0)     # counterbore round each charge rod under the board (radius, depth): room for the rod-to-pad solder ring
MAG = (3.0, 1.0)            # 3 x 1 mm magnet for the lantern's hall sensor, in the face plate under the +y gem
MAG_XY = (0.0, 8.1)         # board top under it: parts <= 0.8 mm tall, so the magnet can hang 0.4 mm into the cavity
CHARGE_D = 2.1              # brass rods (2.0 mm) bore -> bottom pads (2.0 mm pads; 2 mm rod lets the dock tolerate +-5.8 deg twist)
MOTOR_Y = 1.1               # motor pocket centre along the finger (A): keeps the antenna corner (-y, +x) metal-free

# ================================================================== helpers
def load_obj(n):
    s = zipfile.ZipFile(SRC).read(f'3D/Objects/object_{n}.model').decode()
    v = np.array(re.findall(r'<vertex x="([-\d.e]+)" y="([-\d.e]+)" z="([-\d.e]+)"', s), float)
    t = np.array(re.findall(r'<triangle v1="(\d+)" v2="(\d+)" v3="(\d+)"', s), int)
    m = trimesh.Trimesh(v, t, process=True)
    m = trimesh.util.concatenate([p for p in m.split(only_watertight=False) if len(p.faces) > 50])
    m.apply_scale(S); return m
def to_mf(m): return mf.Manifold(mf.Mesh(vert_properties=np.asarray(m.vertices, np.float32), tri_verts=np.asarray(m.faces, np.uint32)))
def to_tm(M):
    g = M.to_mesh(); return trimesh.Trimesh(np.asarray(g.vert_properties)[:, :3], np.asarray(g.tri_verts), process=True)
def axis_xf(M): return M.rotate([90, 0, 0]).translate([BC_X, 0, BC_Z])
def tube(r1, r2, y0, y1):
    return axis_xf(mf.Manifold.revolve(mf.CrossSection([[(r1, -y1), (r2, -y1), (r2, -y0), (r1, -y0)]]), SEG))
def cyl_y(r, y0, y1): return axis_xf(mf.Manifold.cylinder(y1 - y0, r, r, SEG).translate([0, 0, -y1]))
def prism(poly, z0, z1):
    poly = sg.polygon.orient(sg.Polygon(poly.exterior), 1.0)
    return mf.CrossSection([np.asarray(poly.exterior.coords)[:-1]]).extrude(z1 - z0).translate([0, 0, z0])
def box(x0, x1, y0, y1, z0, z1): return mf.Manifold.cube([x1 - x0, y1 - y0, z1 - z0]).translate([x0, y0, z0])
def zcyl(x, y, r, z0, z1): return mf.Manifold.cylinder(z1 - z0, r, r, 64).translate([x, y, z0])
def section_poly(m, z):
    s = m.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1]); mat = sg.Polygon()
    for e in s.discrete:
        if len(e) > 3: mat = mat.symmetric_difference(sg.Polygon(e[:, :2]).buffer(0))
    return mat
def largest(g): return max(g.geoms, key=lambda p: p.area) if hasattr(g, 'geoms') else g
def fit_bore(m):
    v = m.vertices; sl = v[np.abs(v[:, 1]) < 1.0]; x, z = sl[:, 0], sl[:, 2]; c = np.array([0.0, 0.0])
    for _ in range(30):
        r = np.hypot(x - c[0], z - c[1]); ang = np.degrees(np.arctan2(z - c[1], x - c[0])); P = []
        for a0 in range(-170, -10, 5):
            sel = (ang >= a0) & (ang < a0 + 5)
            if sel.any(): i = np.argmin(np.where(sel, r, 1e9)); P.append((x[i], z[i]))
        P = np.array(P); A = np.c_[2 * P[:, 0], 2 * P[:, 1], np.ones(len(P))]
        c = np.linalg.lstsq(A, (P ** 2).sum(1), rcond=None)[0][:2]
    return c
def skin_z(x):
    x = abs(x - BC_X); return BC_Z + np.sqrt(max(RB ** 2 - x ** 2, 0)) + SKIN if x < RB else -1e9

# ================================================================== load
os.makedirs(OUT, exist_ok=True)
band0, frame0, gems0 = load_obj(2), load_obj(3), load_obj(1)
BC_X, BC_Z = fit_bore(band0); RB = BORE_D / 2
zs = np.arange(band0.bounds[1, 2] - 1.5, band0.bounds[1, 2], 0.02)
areas = np.array([section_poly(band0, z).area for z in zs])
SEAT0 = zs[np.argmax(np.diff(areas) < -100)] + 0.01
frame_poly = sg.Polygon(largest(section_poly(frame0, frame0.bounds[0, 2] + 1.5)).exterior)   # HBO face outline
frame_poly = sg.Polygon(frame_poly.exterior.coords).buffer(0)

# ================================================================== stack
FINGER_TOP = BC_Z + RB
if VARIANT == 'A':                          # battery under the board, bottom parts in the strips round it
    BAT_BOT = FINGER_TOP + SKIN; BAT_TOP = BAT_BOT + BAT[2]
    PCB_BOT = BAT_TOP + BAT_GAP
else:                                       # B: under the board only bottom parts (0805 on the centre line)
    PCB_BOT = FINGER_TOP + SKIN + 0.9       # 0805 0.6 mm + 0.3 margin on the centre line; SOT-23 where the finger drops away
PCB_TOP = PCB_BOT + PCB_T
CEIL = PCB_TOP + TOP_H + TOP_CLR             # face-plate underside
PLATE_TOP = CEIL + SKIN                     # gem slot floor
FACE = PLATE_TOP + GEM_T - 0.1              # rim top (gems stand 0.1 proud)
print('variant %s: finger top %.2f | board %.2f..%.2f | ceiling %.2f | face %.2f -> %.2f mm above the finger'
      % (VARIANT, FINGER_TOP, PCB_BOT, PCB_TOP, CEIL, FACE, FACE - FINGER_TOP))
cav_poly = frame_poly.buffer(-FRAME_WALL, join_style=2)
board_poly = cav_poly.buffer(-0.15, join_style=2)
ledge_poly = board_poly.buffer(-0.6, join_style=2)                   # board rests on a 0.6 mm ledge
Y0, Y1 = band0.bounds[0, 1] - 1, band0.bounds[1, 1] + 1
skin_cyl = cyl_y(RB + SKIN, Y0, Y1)

# ================================================================== band (HBO band, thickened bore, shoulder up to the face plate)
B0 = to_mf(band0)
env = mf.Manifold()
for f in (1.08, 1.0, 0.94, 0.88, 0.82):
    ev = band0.vertices.copy(); ev[:, 0] = BC_X + f * (ev[:, 0] - BC_X); ev[:, 2] = BC_Z + f * (ev[:, 2] - BC_Z)
    env = env + to_mf(trimesh.Trimesh(ev, band0.faces, process=False))
env = env + (prism(sg.Point(BC_X, 0).buffer(6.0, 64), BC_Z, SEAT0) ^ to_mf(trimesh.convex.convex_hull(band0)))
B1 = B0 + (tube(RB, RB + MIN_WALL + 0.05, Y0, Y1) ^ env)
B1 = B1 - box(-30, 30, -30, 30, SEAT0, SEAT0 + 6)                     # alignment ridges off
fp = frame_poly.buffer(-0.05, join_style=2)
top_z = max(CEIL, SEAT0)
shoulder = prism(fp, SEAT0 - 3.0, top_z)
for k in range(1, 13):
    d = 0.15 * k; shoulder = shoulder + prism(fp.buffer(-d, join_style=2), SEAT0 - 3.0 - d, SEAT0 - 3.0)
B1 = B1 + (shoulder - cyl_y(RB, Y0, Y1))
B1 = B1 - box(-30, 30, -30, 30, CEIL, CEIL + 10)                      # band ends at the face plate

# palm parts (pockets slide in from the +y end of the band, then glued shut); flat faces tangent to the skin
def radial_box(theta, w_t, w_y, t, y0, y1):
    """box whose inner face touches the skin cylinder at angle theta (deg, -90 = palm), w_t wide along the
    tangent, t thick radially, y0..y1 along the finger"""
    M = box(-w_t / 2, w_t / 2, y0, y1, 0, t).translate([0, 0, RB + SKIN])     # built at angle +90 (up)
    return M.rotate([0, theta - 90, 0]).translate([BC_X, 0, BC_Z]) if False else \
           M.rotate([0, -(theta - 90), 0]).translate([BC_X, 0, BC_Z])
parts = []
if VARIANT == 'B':
    parts.append(('battery 301012', -90.0, BAT[1] + 2 * BAT_CLR, BAT[0] + 2 * BAT_CLR, BAT[2] + BAT_CLR))
houses, pockets = mf.Manifold(), mf.Manifold()
def sector(r0, r1, y0, y1, a0, a1):
    cs = mf.CrossSection([[(r0, -y1), (r1, -y1), (r1, -y0), (r0, -y0)]])
    return axis_xf(mf.Manifold.revolve(cs, SEG, a1 - a0).rotate([0, 0, a0]))
for name, th, wt, wy, t in parts:
    pockets = pockets + radial_box(th, wt, wy, t, -wy / 2, wy / 2 + 30)            # open to the +y end
    hb = radial_box(th, wt + 1.2, wy + 1.2, t + SKIN, -wy / 2 - 0.6, wy / 2 + 0.6)
    half = np.degrees(np.arctan((wt / 2 + 0.6) / (RB + SKIN))) + 2
    # hull with the band surface under it: the flat housing meets the round band with no gap
    houses = houses + (hb + sector(RB, RB + 0.3, -wy / 2 - 0.6, wy / 2 + 0.6, th - half, th + half)).hull()
# motor (brick, along y) under the board's edge: A beside the battery (+x), B at -x where the finger drops away
mw, ml, mh = MOTOR[0] + 2 * MOTOR_CLR, MOTOR[1] + 2 * MOTOR_CLR, MOTOR[2] + MOTOR_CLR + MOTOR_DROP
mfloor = PCB_BOT - mh
if VARIANT == 'A':
    mx0 = BC_X + BAT[0] / 2 + BAT_CLR + DIVIDER; mx1 = mx0 + mw
else:
    xs_ = np.linspace(0, 14, 1401); mx1 = -float(xs_[np.argmax([skin_z(BC_X - x) <= mfloor for x in xs_])]) + BC_X; mx0 = mx1 - mw
    mx0, mx1 = min(mx0, mx1), max(mx0, mx1)
my0 = MOTOR_Y if VARIANT == 'A' else 0.0
motor_pk = box(mx0, mx1, my0 - ml / 2, my0 + ml / 2 + MOTOR_LEAD, mfloor, PCB_BOT + 0.01)
# housing up to the face plate (CEIL): the motor is wider than the face outline on its side, so a housing that
# stopped at the board left an open slot down onto the motor. Mirrored as solid plastic on the other side so the
# ring's shoulders are symmetric (the cavity, voids and pockets are cut out of both afterwards).
HOUSE = (mx0 - 0.6, mx1 + 0.6, my0 - ml / 2 - 0.6, my0 + ml / 2 + MOTOR_LEAD + 0.6, mfloor - 0.6, CEIL)
motor_house = box(*HOUSE) + box(2 * BC_X - HOUSE[1], 2 * BC_X - HOUSE[0], *HOUSE[2:])
print('motor pocket x %.2f..%.2f, floor %.2f (skin there %.2f)' % (mx0, mx1, mfloor, max(skin_z(mx0), skin_z(mx1))))
assert mfloor >= max(skin_z(mx0), skin_z(mx1)) - 1e-6, 'motor pocket cuts into the skin over the finger'
houses = houses + motor_house
if VARIANT == 'B':
    # wire channel: palm battery -> up inside the +x side wall -> riser into the space under the board
    CH_R0, CH_R1, CH_Y = RB + 0.4, RB + 1.2, (2.6, 4.0)
    A_TOP = 48.0; th0 = -95.0
    channel = sector(CH_R0, CH_R1, CH_Y[0], CH_Y[1], th0, A_TOP)
    ch_house = sector(RB, CH_R1 + 0.7, CH_Y[0] - 0.7, CH_Y[1] + 0.7, th0, A_TOP)
    rx = BC_X + (CH_R0 + CH_R1) / 2 * np.cos(np.radians(A_TOP)); rz = BC_Z + (CH_R0 + CH_R1) / 2 * np.sin(np.radians(A_TOP))
    riser = box(rx - 0.7, rx + 0.7, CH_Y[0], CH_Y[1], rz - 0.5, PCB_BOT + 0.01)
else:
    channel = ch_house = riser = mf.Manifold(); rx, CH_Y = 0.0, (0.0, 0.0)

# under the board: cavity for the board + top parts, void for bottom parts (+ battery in A), ledge round it
cavity = prism(cav_poly, PCB_BOT, CEIL + 0.01)
void = prism(ledge_poly, PCB_BOT - (BOT_H + 0.3), PCB_BOT + 0.01) - skin_cyl
if VARIANT == 'A':
    bat_poly = sg.box(BC_X - BAT[0] / 2 - BAT_CLR, -BAT[1] / 2 - BAT_CLR, BC_X + BAT[0] / 2 + BAT_CLR, BAT[1] / 2 + BAT_CLR)
    void = void + (prism(bat_poly, BAT_BOT, PCB_BOT + 0.01) - skin_cyl)
    # solder-joint pockets under the wire pads (board coords = ring coords): B+, B-, M+, M-
    for jx, jy in ((-7.45, -1.3), (-7.45, 4.4), (8.0, 6.6), (8.0, 8.2)):
        void = void + (prism(sg.Point(jx, jy).buffer(0.9, 32), PCB_BOT - (WIRE_POCKET + 0.3), PCB_BOT + 0.01) - skin_cyl)
# charge rods: 1.5 mm brass, from the bore to two bare pads under the board (outside the battery)
CHARGE = [(BC_X - 3.4, 7.7), (BC_X + 3.4, 7.7)]
rods = mf.Manifold()
for x, y in CHARGE: rods = rods + zcyl(x, y, CHARGE_D / 2, BC_Z, PCB_BOT + 0.01) + zcyl(x, y, ROD_RELIEF[0], PCB_BOT - ROD_RELIEF[1], PCB_BOT + 0.01)

B2 = (B1 + houses + ch_house) - cyl_y(RB, Y0, Y1) - cavity - void - pockets - channel - riser - rods - motor_pk
# motor lid: the motor is wider than the face outline on its side, so it drops in through its own footprint and the
# part of that opening outside the board cavity is closed by a separate glue-in lid (6_motor_lid). The lid hangs on a
# is a cap: its 1.0 mm thick top covers the housing's 0.6 mm outer and end walls completely (it IS the housing's top
# there, flush on the outside), and a plug under it drops into the slot to locate it. No thin rims: a lip let into
# those walls left 0.2-0.3 mm of wall, which a 0.4 mm nozzle can't print.
LID_CLR, LID_T, HW = 0.1, 1.0, 0.6            # plug clearance, cap thickness, housing wall the cap sits on
ly0, ly1 = my0 - ml / 2, my0 + ml / 2 + MOTOR_LEAD
lid_hole = box(mx0, mx1, ly0, ly1, PCB_BOT - 0.01, CEIL + 1) + box(mx0, mx1 + HW + 0.01, ly0 - HW - 0.01, ly1 + HW + 0.01, CEIL - LID_T, CEIL + 1)
B2 = B2 - lid_hole
lid = (box(mx0, mx1 - LID_CLR, ly0 + LID_CLR, ly1 - LID_CLR, PCB_BOT, CEIL)
       + box(mx0, mx1 + HW, ly0 - HW, ly1 + HW, CEIL - LID_T + LID_CLR, CEIL)) - prism(cav_poly, PCB_BOT - 1, CEIL + 1)
band = to_tm(B2); _pcs = sorted(band.split(only_watertight=False), key=lambda p: -abs(p.volume))
band = _pcs[0]
assert len(_pcs) < 2 or abs(_pcs[1].volume) < 1.0, 'band split into pieces: %s' % [round(abs(p.volume), 1) for p in _pcs[:3]]
print('band: watertight %s, %.2f cm3 (HBO original %.2f)' % (band.is_watertight, band.volume / 1000, band0.volume / 1000))

# ================================================================== face plate, gems, lens, diffuser
dF = FACE - frame0.bounds[1, 2]
fr = frame0.copy(); fr.apply_translation([0, 0, dF])
SLOT_FLOOR = FACE - (GEM_T - 0.1)
gp = sorted(gems0.split(only_watertight=False), key=lambda p: np.hypot(*p.centroid[:2]))
lens0 = gp[0].copy(); lens0.apply_translation([0, 0, dF])
lens_poly = largest(section_poly(lens0, lens0.bounds.mean(0)[2]))
window = lens_poly.buffer(-0.6, join_style=2)                         # through the plate, under the lens
FP = to_mf(fr) ^ box(-40, 40, -40, 40, CEIL, FACE + 1)
FP = FP + prism(fp, CEIL, SLOT_FLOOR)                                 # solid plate under the slots
FP = FP - prism(window, CEIL - 0.1, SLOT_FLOOR + 0.01)
MAG_Z = (SLOT_FLOOR - MAG[1], SLOT_FLOOR)                             # magnet top against the gem's underside
mag_poly = sg.Point(BC_X + MAG_XY[0], MAG_XY[1]).buffer(MAG[0] / 2 + 0.15, 64)
FP = FP - prism(mag_poly, CEIL - 0.1, SLOT_FLOOR + 0.01)
face = to_tm(FP); face = max(face.split(only_watertight=False), key=lambda p: abs(p.volume))
gem_list = []
for g in [lens0] + [q.copy() for q in gp[1:]]:
    if g is not lens0: g.apply_translation([0, 0, dF])
    g.apply_translation([0, 0, (FACE + 0.1) - g.bounds[1, 2]])
    G = to_mf(g) ^ box(-40, 40, -40, 40, SLOT_FLOOR, FACE + 2)
    gem_list.append(to_tm(G))
lens, gems = gem_list[0], trimesh.util.concatenate(gem_list[1:])
# diffuser: fills board top -> lens underside through the window; pocketed over the parts round the touch pads
DIFF_R, POCKET = 6.5, TOP_H + 0.1
# touch pads: two side-by-side pads in the upper half of the lens window (the ESP32 sits under the lower half)
TOUCH_ZONE = window.buffer(-0.35, join_style=2).intersection(sg.box(-20, 0.7, 20, 20))
LED_XY = (BC_X, -1.0)
base_poly = window.buffer(0.6, join_style=2).intersection(cav_poly)             # diffuser base just wider than the window
D = (prism(base_poly, PCB_TOP + 0.02, CEIL) + prism(window.buffer(-0.15, join_style=2), CEIL - 0.01, SLOT_FLOOR - 0.03))
flat = TOUCH_ZONE.buffer(0.3, join_style=2)                                      # solid over the pads
# pocket right up to the window slab: stopping at the tallest part left a 0.07 mm skin, too thin to print
D = D - (prism(base_poly.buffer(1.0), PCB_TOP, CEIL + 0.001) - prism(flat, PCB_TOP - 1, CEIL + 1) - prism(window.buffer(-0.15, join_style=2), CEIL - 0.01, CEIL + 1))
D = D - box(LED_XY[0] - 1.25, LED_XY[0] + 1.25, LED_XY[1] - 0.85, LED_XY[1] + 0.85, PCB_TOP, PCB_TOP + 1.3)   # 0805 LED (along x)
diffuser = to_tm(D)

# ================================================================== checks
ok = True
def check(c, m):
    global ok
    print(('  PASS ' if c else '  FAIL ') + m); ok &= bool(c)
print('checks:')
v = band.vertices; r = np.hypot(v[:, 0] - BC_X, v[:, 2] - BC_Z)
check(r.min() > RB - 0.02, 'nothing inside the US 10 bore (min r %.3f)' % r.min())
solid = to_mf(band) + to_mf(face)
bpl = prism(board_poly, PCB_BOT, PCB_TOP)
check((solid ^ bpl).volume() < 0.05, 'board %.1f x %.1f fits its cavity (overlap %.3f mm3)' % (
      board_poly.bounds[2] - board_poly.bounds[0], board_poly.bounds[3] - board_poly.bounds[1], (solid ^ bpl).volume()))
topz = prism(board_poly.buffer(-0.3, join_style=2).difference(flat.buffer(0.2)), PCB_TOP, PCB_TOP + TOP_H)
check((solid ^ topz).volume() < 0.05, 'top parts up to %.2f mm clear the face plate' % TOP_H)
check(((to_mf(diffuser)) ^ solid).volume() < 0.05, 'diffuser clears band and face plate')
check(diffuser.extents[2] > SLOT_FLOOR - PCB_TOP - 0.2, 'diffuser fills board top -> lens (%.2f mm tall, plastic over the touch pads %.2f mm incl. the lens)' % (diffuser.extents[2], diffuser.extents[2] + GEM_T))
print('  info: touch zone (both pads) %.1f mm2, LED at (%.2f, %.2f)' % (TOUCH_ZONE.area, *LED_XY))
for name, th, wt, wy, t in parts:
    blk = radial_box(th, wt - 0.05, wy - 0.05, t - 0.05, -wy / 2 + 0.03, wy / 2 - 0.03)
    check((blk ^ to_mf(band)).volume() < 0.05, '%s fits its palm pocket' % name)
blk = box(mx0 + 0.21, mx1 - 0.21, my0 - MOTOR[1] / 2, my0 + MOTOR[1] / 2, mfloor + 0.01, mfloor + MOTOR[2])
check((blk ^ to_mf(band)).volume() < 0.05, 'motor %.1f x %.1f x %.1f fits under the board edge' % MOTOR)
check(PCB_BOT - (mfloor + MOTOR[2]) >= 0.9, 'motor top %.2f mm under the board (room for the M+ wire joint)' % (PCB_BOT - (mfloor + MOTOR[2])))
mag = prism(sg.Point(BC_X + MAG_XY[0], MAG_XY[1]).buffer(MAG[0] / 2, 64), MAG_Z[0] + 0.01, MAG_Z[1] - 0.01)
check((mag ^ solid).volume() < 0.05 and (mag ^ to_mf(gems)).volume() < 0.05,
      'magnet %.0f x %.0f mm fits under the +y gem (hangs %.2f mm into the cavity)' % (MAG[0], MAG[1], CEIL - MAG_Z[0]))
# assembly: every part goes straight down into the band (board out, lid off), in this order
_bm = to_mf(band); TOPZ = FACE + 5
if VARIANT == 'A':
    check((box(BC_X - BAT[0] / 2, BC_X + BAT[0] / 2, -BAT[1] / 2, BAT[1] / 2, BAT_BOT + 0.01, TOPZ) ^ _bm).volume() < 0.05,
          'assembly: battery drops straight into its pocket')
check((box(mx0 + MOTOR_CLR + 0.01, mx1 - MOTOR_CLR - 0.01, my0 - MOTOR[1] / 2, my0 + MOTOR[1] / 2, mfloor + 0.01, TOPZ) ^ _bm).volume() < 0.05,
      'assembly: motor drops straight into its pocket (lid off)')
check((prism(board_poly, PCB_BOT + 0.01, TOPZ) ^ _bm).volume() < 0.05, 'assembly: board drops straight onto its ledge')
check((lid ^ _bm).volume() < 0.05 and (lid ^ to_mf(face)).volume() < 0.05 and
      (lid ^ prism(board_poly, PCB_BOT - 2, PCB_TOP + TOP_H)).volume() < 0.05, 'assembly: lid clears band, face plate and board')
# motor pocket sealed once the lid is in: above the board's underside, everything over the motor the board doesn't cover
# (lid shape without its 0.1 mm glue gap: the gap itself is designed, ~2.8 mm3, and filled with glue)
lid_full = (box(mx0, mx1, ly0, ly1, PCB_BOT, CEIL) + box(mx0, mx1 + HW, ly0 - HW, ly1 + HW, CEIL - LID_T, CEIL)) - prism(cav_poly, PCB_BOT - 1, CEIL + 1)
_open = (box(mx0, mx1, ly0, ly1, PCB_BOT + 0.05, CEIL - 0.05) - prism(cav_poly, PCB_BOT, CEIL + 1)) - _bm - lid_full
check(_open.volume() < 0.05, 'motor pocket closed by the lid (open volume %.3f mm3, lid %.0f mm3)' % (_open.volume(), lid.volume()))
_bb = band.bounds
check(abs((_bb[1, 0] - BC_X) - (BC_X - _bb[0, 0])) < 0.3, 'band symmetric across the finger (x %.2f..%.2f about %.2f)' % (_bb[0, 0], _bb[1, 0], BC_X))
if VARIANT == 'A':
    blk = box(BC_X - BAT[0] / 2, BC_X + BAT[0] / 2, -BAT[1] / 2, BAT[1] / 2, BAT_BOT + 0.01, BAT_TOP)
    check((blk ^ to_mf(band)).volume() < 0.05, 'battery 301012 fits under the board')
# under-board room for bottom parts
def room(x): return PCB_BOT - skin_z(x)
print('  info: height under the board for bottom parts: ' + ', '.join('x=%+.0f: %.2f' % (x, room(BC_X + x)) for x in (0, 2, 3, 4, 5, 6, 8)))
if VARIANT == 'A': print('  info: bottom parts go in the strips round the battery (%.0f mm2)' % ledge_poly.difference(bat_poly.buffer(0.3)).area)
else: print('  info: bottom side usable %.0f mm2 (SOT-23 1.1 mm parts only where room >= %.1f)' % (ledge_poly.area, BOT_H))
pts, _ = trimesh.sample.sample_surface(band, 3000, seed=2)
grow = -trimesh.proximity.signed_distance(band0, pts)
print('  info: band grows outward by up to %.2f mm (palm housings / wire channel)' % grow.max())
e = trimesh.util.concatenate([band, face, gems, lens]).extents
print('RING %s: %.1f wide x %.1f long x %.1f tall, face %.2f mm above the finger, palm %.2f mm under it'
      % (VARIANT, e[0], e[1], e[2], FACE - FINGER_TOP, (BC_Z - RB) - band.bounds[0, 2]))

# ================================================================== export
O = OUT + VARIANT + '/'; os.makedirs(O, exist_ok=True)
import io
def clean(m):
    # merge near-degenerate triangles (they collapse when saved as float32 STL), drop tiny slivers
    g = mf.Manifold(mf.Mesh(vert_properties=np.asarray(m.vertices, np.float32), tri_verts=np.asarray(m.faces, np.uint32))).simplify(0.002).to_mesh()
    m = trimesh.Trimesh(g.vert_properties[:, :3], g.tri_verts, process=True)
    ps = [p for p in m.split(only_watertight=False) if p.is_watertight and abs(p.volume) > 0.2]
    return trimesh.util.concatenate(ps) if len(ps) > 1 else ps[0]
for n, m in (('band', band), ('face_plate', face), ('gems', gems), ('lens', lens), ('diffuser', diffuser), ('motor_lid', to_tm(lid))):
    m = clean(m); m.export(O + n + '.stl')
    r = trimesh.load(io.BytesIO(m.export(file_type='stl')), file_type='stl'); r.merge_vertices()
    check(r.is_watertight, '%s STL is a clean solid (%d bodies)' % (n, len(r.split(only_watertight=False))))
json.dump({'variant': VARIANT, 'board': list(board_poly.exterior.coords), 'ledge': list(ledge_poly.exterior.coords),
           'pcb_bot': PCB_BOT, 'pcb_t': PCB_T, 'top_h': TOP_H, 'bc': [BC_X, BC_Z], 'rb': RB, 'skin': SKIN,
           'battery_under_board': VARIANT == 'A', 'battery': [BAT[0] + 2 * BAT_CLR, BAT[1] + 2 * BAT_CLR], 'motor_pocket': [mx0, mx1, my0 - ml / 2, my0 + ml / 2 + MOTOR_LEAD], 'motor': [mx0 + MOTOR_CLR, mx1 - MOTOR_CLR, my0 - MOTOR[1] / 2, my0 + MOTOR[1] / 2, mfloor, mfloor + MOTOR[2]],
           'magnet': [BC_X + MAG_XY[0], MAG_XY[1], MAG[0], MAG_Z[0], MAG_Z[1]], 'motor_house': [list(HOUSE), [2 * BC_X - HOUSE[1], 2 * BC_X - HOUSE[0], *HOUSE[2:]]], 'charge': CHARGE, 'riser': [rx, float(np.mean(CH_Y))],
           'touch_zone': list(TOUCH_ZONE.exterior.coords), 'led': list(LED_XY), 'lens_window': list(window.exterior.coords)}, open(O + 'board.json', 'w'), indent=1)
sys.exit(0 if ok else 1)

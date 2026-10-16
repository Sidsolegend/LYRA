# LYRA ring v2 (HBO "Lanterns" ring) - builds the modified ring parts and runs the fit checks.
# Reads the designer's .3mf directly (Yosh Studios, Standard Digital File License: personal use only,
# modified files may not be shared -> every output goes to migrate/out/, which is git-ignored).
#   python3 build_ring.py           (needs: pip install trimesh manifold3d shapely matplotlib numpy rtree)
#
# Rules this script keeps (checked at the end; exit code 1 if one fails):
#   - frame and gems keep the designer's print size (x1.3) exactly; only the BAND may grow
#   - straight US 10 bore (19.8 mm), nothing inside it; band wall >= MIN_WALL
#
# Ring coordinates (mm): x across the finger, y along the finger, z up toward the face.
# Bore axis is parallel to y through (BC_X, BC_Z) (fitted from the mesh).
#
# Electronics (rigid island + flex, joined by an FPC connector - no soldering by hand):
#   - ISLAND: 0.6 mm 4-layer rigid board, parts on both sides, in a cavity carved into the band's
#     solid shoulder. It rests on a ledge; bottom parts hang toward the skin over the finger.
#   - TONGUE (flex): rises from the island into the frame's centre window and is glued under the lens
#     gem: two touch pads + the LED sit right under the lens (the lens gem gets an LED pocket).
#   - TAIL (flex): from the island into the motor pocket beside it (the motor's spring contacts press
#     on two tail pads), then down a groove in the bore (under a printed liner) to the curved cell at
#     the palm, whose tabs press on the tail's last two pads.
#   - Charging: two brass rods through the skin from the bore to pads under the island.
import os, re, zipfile, json, sys
import numpy as np, trimesh, shapely.geometry as sg
import manifold3d as mf

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'out') + '/'
SRC = os.path.expanduser('~/Downloads/Green_Latern_Ring_Colored_3mf.3mf')
S = 1.3                     # designer's print scale (build transform in the .3mf)
BORE_D = 19.8               # US 10
MIN_WALL = 1.0              # minimum band wall after the bore cut
SKIN = 0.6                  # plastic between the finger and anything inside the band
SEG = 192                   # circle segments

# --- island stack (z, from the seat down) ----------------------------------------------------------
TOP_PART_H = 1.45           # tallest top part (SOT-23-6 TTP223; FPC connector must be <= this)
TOP_CLR = 0.10              # top parts -> frame underside
ISLAND_T = 0.6              # rigid board thickness
BOT_PART_H = 0.50           # tallest bottom part (0402 / small ICs only)
LEDGE = 0.8                 # island rests on this ledge round the cavity (no bottom parts in it)
CAV_WALL = 1.0              # side wall round the cavity
SHOULDER_DROP = 3.0         # widened shoulder: straight this far below the seat, then a 45 deg blend

# --- motor: LCM04084521-B1 (LCSC C2992359), 4.5 x 4.5 x 11.6 mm bracket, spring contacts down -------
MOTOR = (4.5, 11.6, 4.5)    # x (across), y (along finger), z (height)
MOTOR_CLR = 0.2
MOTOR_X0 = 6.1              # inner edge of the motor pocket (x); pocket floor must stay >= skin
MOTOR_WALL = 0.9            # band wall outside the motor (band grows here if needed)

# --- curved smart-ring cell (Grepow-style ~15 mAh; set to the cell you actually buy) ----------------
CELL_T, CELL_W, CELL_L = 1.7, 6.5, 22.0        # thickness (radial), width (along finger), arc length
CELL_CLR = 0.15
LINER = 0.5                                    # printed cover strip on the finger side of the pocket
CELL_OUT_SKIN = 0.6                            # plastic outside the cell (palm surface)
CELL_SIDE = 0.8                                # saddle side walls (along y)
TAIL_W, TAIL_DEPTH = 4.0, 0.35                 # tail groove in the bore (under the liner)
TAIL_Y = 2.8                                   # tail centre line (y): under the motor's contact end (+y),
                                               # and inside the cell's width at the palm
MOTOR_CONTACT_Y = (3.3, 4.8)                   # spring-contact zone under the motor (y), from the drawing

# --- charging + lens -----------------------------------------------------------------------------
CHARGE = [(-1.6, -6.4), (1.6, -6.4)]             # brass rods (x, y), 1.5 mm, bore -> island bottom pads
CHARGE_D = 1.6
LENS_LED_POCKET = (1.0, 2.6, 0.9)              # LED pocket under the lens disc: x, y, depth
TONGUE_R = 4.2                                 # lens disc PCB radius (touch pads + LED, under the lens gem)
DISC_T = 0.6                                   # lens disc PCB thickness (same panel as the island)
DISC_RECESS = 0.4                              # disc sits this deep in a recess under the lens gem
POGO_FREE, POGO_MIN = 3.0, 2.0                 # BWCD-L3W2.0H1.0 (C2988082): free length, fully compressed


# ================================================================== helpers
def load_obj(n):
    s = zipfile.ZipFile(SRC).read(f'3D/Objects/object_{n}.model').decode()
    v = np.array(re.findall(r'<vertex x="([-\d.e]+)" y="([-\d.e]+)" z="([-\d.e]+)"', s), float)
    t = np.array(re.findall(r'<triangle v1="(\d+)" v2="(\d+)" v3="(\d+)"', s), int)
    m = trimesh.Trimesh(v, t, process=True)
    m = trimesh.util.concatenate([p for p in m.split(only_watertight=False) if len(p.faces) > 50])  # drop stray triangles
    m.apply_scale(S)
    return m

def to_mf(m):
    return mf.Manifold(mf.Mesh(vert_properties=np.asarray(m.vertices, np.float32),
                               tri_verts=np.asarray(m.faces, np.uint32)))

def to_tm(M):
    g = M.to_mesh()
    return trimesh.Trimesh(np.asarray(g.vert_properties)[:, :3], np.asarray(g.tri_verts), process=True)

def axis_xf(M):
    """built around +Z (angle 0 = +X, CCW toward +Y) -> around the bore axis (angle 0 = +x, CCW toward +z)"""
    return M.rotate([90, 0, 0]).translate([BC_X, 0, BC_Z])

def tube(r1, r2, y0, y1, a0=0.0, a1=360.0):
    """annular sector round the bore axis: radius r1..r2, y0..y1, angle a0..a1 (deg, 0 = +x, 90 = +z)"""
    cs = mf.CrossSection([[(r1, -y1), (r2, -y1), (r2, -y0), (r1, -y0)]])
    span = a1 - a0
    M = mf.Manifold.revolve(cs, SEG, span) if span < 360 else mf.Manifold.revolve(cs, SEG)
    return axis_xf(M.rotate([0, 0, a0]))

def cyl_y(r, y0, y1):
    return axis_xf(mf.Manifold.cylinder(y1 - y0, r, r, SEG).translate([0, 0, -y1]))

def prism(poly, z0, z1):
    poly = sg.polygon.orient(sg.Polygon(poly.exterior), 1.0)      # manifold wants CCW outlines
    return mf.CrossSection([np.asarray(poly.exterior.coords)[:-1]]).extrude(z1 - z0).translate([0, 0, z0])

def box(x0, x1, y0, y1, z0, z1):
    return mf.Manifold.cube([x1 - x0, y1 - y0, z1 - z0]).translate([x0, y0, z0])

def section_poly(m, z):
    s = m.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])
    mat = sg.Polygon()
    for e in s.discrete:
        if len(e) > 3: mat = mat.symmetric_difference(sg.Polygon(e[:, :2]).buffer(0))
    return mat

def largest(g):
    return max(g.geoms, key=lambda p: p.area) if hasattr(g, 'geoms') else g

def fit_bore(m):
    v = m.vertices; sl = v[np.abs(v[:, 1]) < 1.0]; x, z = sl[:, 0], sl[:, 2]
    c = np.array([0.0, 0.0])
    for _ in range(30):
        r = np.hypot(x - c[0], z - c[1]); ang = np.degrees(np.arctan2(z - c[1], x - c[0])); P = []
        for a0 in range(-170, -10, 5):                 # lower arc only (top has the light hole)
            sel = (ang >= a0) & (ang < a0 + 5)
            if sel.any(): i = np.argmin(np.where(sel, r, 1e9)); P.append((x[i], z[i]))
        P = np.array(P); A = np.c_[2 * P[:, 0], 2 * P[:, 1], np.ones(len(P))]
        s = np.linalg.lstsq(A, (P ** 2).sum(1), rcond=None)[0]; c = s[:2]
    return c

def skin_z(x):
    """lowest z allowed above the finger at x (skin over the bore)"""
    x = abs(x - BC_X)
    return BC_Z + np.sqrt(max(RB ** 2 - x ** 2, 0)) + SKIN if x < RB else -1e9


# ================================================================== load + place
os.makedirs(OUT, exist_ok=True)
band0, frame0, gems0 = load_obj(2), load_obj(3), load_obj(1)
FRAME_SIZE, GEMS_SIZE = frame0.extents.copy(), gems0.extents.copy()
BC_X, BC_Z = fit_bore(band0)
RB = BORE_D / 2
zs = np.arange(band0.bounds[1, 2] - 1.5, band0.bounds[1, 2], 0.02)
areas = np.array([section_poly(band0, z).area for z in zs])
SEAT = zs[np.argmax(np.diff(areas) < -100)] + 0.01            # flat top; two alignment ridges stand above it
frame = frame0.copy(); frame.apply_translation([0, 0, SEAT - frame0.bounds[0, 2]])
gems = gems0.copy(); gems.apply_translation([0, 0, SEAT - frame0.bounds[0, 2]])      # same origin as the frame
print('bore axis x=%.2f z=%.2f; seat z %.2f; face top %.2f mm above the finger' % (BC_X, BC_Z, SEAT, frame.bounds[1, 2] - (BC_Z + RB)))

# island stack
ISL_TOP = SEAT - TOP_CLR - TOP_PART_H
ISL_BOT = ISL_TOP - ISLAND_T
FLOOR = ISL_BOT - BOT_PART_H - 0.05
print('island top %.2f bottom %.2f; floor %.2f vs skin at centre %.2f' % (ISL_TOP, ISL_BOT, FLOOR, skin_z(BC_X)))

# ================================================================== band
B0 = to_mf(band0)
Y0, Y1 = band0.bounds[0, 1] - 1, band0.bounds[1, 1] + 1
# 1) thicken only where the straight bore would leave < MIN_WALL: tube RB..RB+MIN_WALL clipped to the
#    band pushed radially outward (so the extra wall follows the band's own edge profile)
#    and pulled radially inward (so every point that has band material further out at the same angle and
#    y gets filled: no recess left in the bore where the original bore was wider)
env = mf.Manifold()
for f in (1.08, 1.0, 0.94, 0.88, 0.82):
    env_v = band0.vertices.copy(); env_v[:, 0] = BC_X + f * (env_v[:, 0] - BC_X); env_v[:, 2] = BC_Z + f * (env_v[:, 2] - BC_Z)
    env = env + to_mf(trimesh.Trimesh(env_v, band0.faces, process=False))
env = env + (prism(sg.Point(BC_X, 0).buffer(6.0, 64), BC_Z, SEAT) ^ to_mf(trimesh.convex.convex_hull(band0)))  # fill light hole
B1 = B0 + (tube(RB, RB + MIN_WALL + 0.05, Y0, Y1) ^ env)
# the two alignment ridges on the seat would sit over the cavity as thin shells: remove them (they are
# hidden in the frame's grooves; the frame is located by gluing on the flat seat instead)
B1 = B1 - box(-30, 30, -30, 30, SEAT, SEAT + 5)
# 1b) shoulder: widen the band's top to the frame's footprint (frame unchanged; band flush with it),
#     straight down SHOULDER_DROP below the seat, then a 45 deg blend into the original band sides
frame_poly = sg.Polygon(largest(section_poly(frame, SEAT + 1.5)).exterior).buffer(-0.05, join_style=2)
shoulder = prism(frame_poly, SEAT - SHOULDER_DROP, SEAT)
for k in range(1, 13):
    d = 0.15 * k
    shoulder = shoulder + prism(frame_poly.buffer(-d, join_style=2), SEAT - SHOULDER_DROP - d, SEAT - SHOULDER_DROP)
B1 = B1 + (shoulder - cyl_y(RB, Y0, Y1))
band1 = to_tm(B1)                                  # outlines below come from the widened band

# 2) cavity: band outline at the seat inset by CAV_WALL, from the island bottom to the seat, plus the
#    floor zone under the island (inset by LEDGE: the island's edge rests on the ledge)
seat_poly = largest(section_poly(band1, SEAT - 0.05))
def inset_at(z):                                   # band outline at height z, inset by the cavity wall
    return sg.Polygon(largest(section_poly(band1, z)).exterior).buffer(-CAV_WALL, join_style=2)
cav_poly = inset_at(SEAT - 0.05)
for z in np.arange(ISL_BOT - BOT_PART_H - 0.1, SEAT, 0.25):     # the band narrows just below the seat
    cav_poly = cav_poly.intersection(inset_at(z))
cav_poly = largest(cav_poly)
mx0, mx1 = MOTOR_X0, MOTOR_X0 + MOTOR[0] + 2 * MOTOR_CLR
my = MOTOR[1] / 2 + MOTOR_CLR
mfloor = max(skin_z(mx0), skin_z(mx1))
mtop = mfloor + MOTOR[2] + MOTOR_CLR
assert mtop <= SEAT, 'motor pocket taller than the shoulder (%.2f > %.2f)' % (mtop, SEAT)
isl_poly = cav_poly.difference(sg.box(mx0 - 0.8, -99, 99, 99)).buffer(-0.2, join_style=2)   # island outline (0.2 clearance)
floor_poly = isl_poly.buffer(-LEDGE + 0.2, join_style=2)
# wider ledge (from x = 3.8) where the flex tail's end is clamped between it and the island's tail pads
floor_poly = largest(floor_poly.difference(sg.box(3.8, TAIL_Y - TAIL_W / 2 - 0.3, 99, TAIL_Y + TAIL_W / 2 + 0.3)))
# floor follows the skin over the finger (curved): bottom parts may be taller away from the centre line
cavity = (prism(cav_poly.difference(sg.box(mx0 - 0.8, -99, 99, 99)), ISL_BOT, SEAT + 0.01)
          + prism(floor_poly, BC_Z, ISL_BOT + 0.01)) - cyl_y(RB + SKIN, Y0, Y1)
def bottom_h(x):                                   # tallest bottom part allowed at x (0.05 margin)
    return ISL_BOT - skin_z(x) - 0.05
# motor pocket beside the island + band growth outside it (only if the band is thinner there)
motor_pk = box(mx0, mx1, -my, my, mfloor, SEAT + 0.01)
motor_house = box(mx0 - 0.5, mx1 + MOTOR_WALL, -my - MOTOR_WALL, my + MOTOR_WALL, mfloor - 0.8, SEAT)
# flex passage island -> motor pocket (tail goes over the pocket's inner wall)
passage = box(mx0 - 1.0, mx0 + 0.5, TAIL_Y - TAIL_W / 2 - 0.3, TAIL_Y + TAIL_W / 2 + 0.3, ISL_BOT, SEAT + 0.01)
# tail path: island ledge -> down the pocket's inner wall -> across the pocket floor under the motor's
# contacts -> down a closed channel inside the band's side wall -> groove in the bore (open to the finger,
# under the liner) -> cell tabs. All folds run along y, so the flex is a straight strip. Assembly: thread
# it from the bore side up the channel into the pocket.
CH_X0 = RB + 0.35
channel = box(CH_X0, CH_X0 + 0.5, TAIL_Y - TAIL_W / 2 - 0.2, TAIL_Y + TAIL_W / 2 + 0.2, BC_Z - 0.6, mfloor + 0.01)
# band grows a little outside the channel where its side curves in (>= 0.7 mm of wall outside the channel)
ch_house = box(CH_X0 - 0.3, CH_X0 + 0.5 + 0.7, TAIL_Y - TAIL_W / 2 - 0.8, TAIL_Y + TAIL_W / 2 + 0.8, BC_Z - 1.2, mfloor)

# 3) charge rods: holes from the bore up through the skin to pads under the island
rods = mf.Manifold()
for x, y in CHARGE:
    rods = rods + mf.Manifold.cylinder(6.0, CHARGE_D / 2, CHARGE_D / 2, 48).translate([x, y, BC_Z + RB - 2.0])

# 4) palm cell: saddle (band grows here) + pocket opened toward the finger, closed by the liner
a_cell = np.degrees((CELL_L + 2 * CELL_CLR) / (RB + LINER + CELL_T / 2))
a_sad = a_cell + np.degrees(2 * 2.0 / (RB + 2))
r_pk1 = RB + LINER; r_pk2 = r_pk1 + CELL_T + 2 * CELL_CLR; r_sad = r_pk2 + CELL_OUT_SKIN
wy_pk = CELL_W / 2 + CELL_CLR; wy_sad = wy_pk + CELL_SIDE
saddle = tube(RB, r_sad, -wy_sad, wy_sad, -90 - a_sad / 2, -90 + a_sad / 2)
pocket = tube(RB - 0.5, r_pk2, -wy_pk, wy_pk, -90 - a_cell / 2, -90 + a_cell / 2)
a_end = -90 + a_cell / 2
a_mot = 6.0                                                                  # groove top: meets the side-wall channel
liner_seat = (tube(RB - 0.5, RB + LINER, -wy_pk - 0.4, wy_pk + 0.4, -90 - a_cell / 2 - 1.5, a_end + 1.5)
              + tube(RB - 0.5, RB + TAIL_DEPTH + 0.15, TAIL_Y - TAIL_W / 2 - 0.2, TAIL_Y + TAIL_W / 2 + 0.2, a_end, a_mot)
              + tube(RB - 0.5, CH_X0 + 0.5, TAIL_Y - TAIL_W / 2 - 0.2, TAIL_Y + TAIL_W / 2 + 0.2, -4, a_mot))   # bend into the channel

B2 = ((B1 + saddle + motor_house + ch_house) - cyl_y(RB, Y0, Y1) - cavity - motor_pk - passage - rods - pocket
      - liner_seat - channel)
band = largest_tm = to_tm(B2)
band = max(band.split(only_watertight=False), key=lambda p: abs(p.volume))
print('band: watertight %s, volume %.2f cm3 (original %.2f)' % (band.is_watertight, band.volume / 1000, band0.volume / 1000))

liner = to_tm(tube(RB, RB + LINER - 0.1, -wy_pk - 0.3, wy_pk + 0.3, -90 - a_cell / 2 - 1.4, a_end + 1.4)
              + tube(RB, RB + TAIL_DEPTH + 0.05, TAIL_Y - TAIL_W / 2 - 0.1, TAIL_Y + TAIL_W / 2 + 0.1, a_end, a_mot - 2))

# lens gem: LED pocket on its underside (outside unchanged)
gp = sorted(gems.split(only_watertight=False), key=lambda p: np.hypot(*p.centroid[:2]))
lens = gp[0]
lx, ly, ld = LENS_LED_POCKET
lb = lens.bounds[0, 2]
lens_new = to_tm(to_mf(lens)
                 - mf.Manifold.cylinder(DISC_RECESS + 1, TONGUE_R + 0.15, TONGUE_R + 0.15, 96).translate([BC_X, 0, lb - 1])
                 - box(-lx / 2 - 0.15, lx / 2 + 0.15, -ly / 2 - 0.15, ly / 2 + 0.15, lb - 1, lb + DISC_RECESS + ld))
DISC_TOP = lb + DISC_RECESS; DISC_BOT = DISC_TOP - DISC_T
pogo_h = DISC_BOT - ISL_TOP
lens_left = (lens.bounds[1, 2] - DISC_TOP)
gems_new = trimesh.util.concatenate([lens_new] + gp[1:])

# ================================================================== checks
ok = True
def check(cond, msg):
    global ok
    print(('  PASS ' if cond else '  FAIL ') + msg); ok &= bool(cond)

print('checks:')
check(np.allclose(frame.extents, FRAME_SIZE, atol=1e-3), 'frame size unchanged %s' % np.round(frame.extents, 2))
check(np.allclose(gems_new.extents, GEMS_SIZE, atol=1e-3), 'gems size unchanged %s' % np.round(gems_new.extents, 2))
v = band.vertices; r = np.hypot(v[:, 0] - BC_X, v[:, 2] - BC_Z)
check(r.min() > RB - 0.02, 'nothing inside the 19.8 mm bore (min radius %.3f)' % r.min())
check(POGO_MIN + 0.3 <= pogo_h <= POGO_FREE - 0.3, 'pogo pins work at %.2f mm (free %.1f, solid %.1f)' % (pogo_h, POGO_FREE, POGO_MIN))
print('  info: plastic over the touch pads = lens gem %.2f mm max (ridged top)' % lens_left)
check(bottom_h(BC_X) >= BOT_PART_H, 'island stack fits: bottom parts on the centre line <= %.2f mm' % bottom_h(BC_X))
print('  info: bottom part height allowed: ' + ', '.join('x=%+.0f: %.2f' % (x, bottom_h(x)) for x in (-8, -6, -4, -3, -2, 0, 2, 3, 4, 5)))
# band growth (small sample: signed distance is memory hungry)
pts, _ = trimesh.sample.sample_surface(band, 2500, seed=2)
grow = -trimesh.proximity.signed_distance(band0, pts)
for name, sel in [('palm saddle', pts[:, 2] < BC_Z - 6), ('motor side', (pts[:, 0] > 8) & (pts[:, 2] > BC_Z)),
                  ('elsewhere', ~((pts[:, 2] < BC_Z - 6) | ((pts[:, 0] > 8) & (pts[:, 2] > BC_Z))))]:
    g = grow[sel]; print('  band grows outward by up to %.2f mm (%s)' % (g.max() if len(g) else 0, name))
# wall thickness from the OUTER surface inward (edges of internal cuts would give false readings)
pts, fi = trimesh.sample.sample_surface(band, 5000, seed=3)
nrm = band.face_normals[fi]
outer = (np.hypot(pts[:, 0] - BC_X, pts[:, 2] - BC_Z) > RB + 0.3) & (np.einsum('ij,ij->i', nrm, pts - [BC_X, 0, BC_Z]) > 0)
ang = np.degrees(np.arctan2(pts[:, 2] - BC_Z, pts[:, 0] - BC_X))   # rim zone: within 1.5 mm of the band's edge (along y)
va = np.degrees(np.arctan2(band.vertices[:, 2] - BC_Z, band.vertices[:, 0] - BC_X))
edge = np.array([np.abs(band.vertices[np.abs(va - a) < 3, 1]).max() for a in ang])
rim = (np.abs(nrm[:, 1]) > 0.5) | (np.abs(pts[:, 1]) > edge - 1.5)
def thick(sel):
    loc, ri, _ = band.ray.intersects_location(pts[sel] - nrm[sel] * 1e-3, -nrm[sel], multiple_hits=False)
    return np.linalg.norm(loc - pts[sel][ri], axis=1), pts[sel][ri]
th, at = thick(outer & ~rim)
k = np.argsort(th)[:3]
check(np.percentile(th, 1) >= SKIN - 0.05, 'band wall (rims excluded; skin over finger / tail groove = %.1f by design): 1st percentile %.2f mm, thinnest %s' % (SKIN, 
    np.percentile(th, 1), [tuple(np.round(at[i], 1)) for i in k]))
thr, atr = thick(outer & rim)
print('  info: rim edges taper to %.2f mm at the thinnest (straight bore meets the rounded rim; chamfer when printing if sharp)' % np.percentile(thr, 1))

# ================================================================== PCB outlines for the KiCad side
tongue_rise = pogo_h
# unfolded tail (s along the strip, from the island end): ledge, drop, floor, channel, groove, cell tabs
TAIL_SEG = {'ledge': (mx0 - 0.2) - 3.9, 'drop': ISL_BOT - mfloor, 'floor': CH_X0 + 0.15 - mx0,
            'channel': mfloor - BC_Z, 'groove': float(np.radians(a_mot - a_end) * (RB + 0.15)), 'cell': 3.0}
tail_len = sum(TAIL_SEG.values())
json.dump({'island': [list(map(float, p)) for p in np.asarray(isl_poly.exterior.coords)],
           'island_bottom_usable': [list(map(float, p)) for p in np.asarray(floor_poly.exterior.coords)],
           'island_top_z': float(ISL_TOP), 'island_t': ISLAND_T, 'top_part_h': TOP_PART_H, 'bot_part_h': BOT_PART_H,
           'bottom_h_by_x': [[float(x), float(bottom_h(x))] for x in np.arange(-9, 6.01, 0.5)],
           'charge': CHARGE, 'motor_pocket': [mx0, mx1, -my, my], 'disc_r': TONGUE_R, 'disc_t': DISC_T, 'pogo_h': float(pogo_h),
           'tail_w': TAIL_W, 'tail_len': float(tail_len), 'cell': [CELL_T, CELL_W, CELL_L],
           'tail_y': TAIL_Y, 'tail_seg': {k: float(v) for k, v in TAIL_SEG.items()}, 'motor_x': [mx0 + MOTOR_CLR, mx0 + MOTOR_CLR + MOTOR[0]],
           'motor_contact_y': MOTOR_CONTACT_Y},
          open(OUT + 'island.json', 'w'), indent=1)
print('island %.0f mm2 (%.1f x %.1f), bottom usable %.0f mm2; pogo height %.2f mm; tail ~%.0f mm' % (
    isl_poly.area, isl_poly.bounds[2] - isl_poly.bounds[0], isl_poly.bounds[3] - isl_poly.bounds[1],
    floor_poly.area, tongue_rise, tail_len))

# ================================================================== fit-check picture
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Polygon as MPoly
fig, ax = plt.subplots(1, 3, figsize=(17, 6.5))
def draw(axx, m, o, n, a, b, col, lw=0.9):
    s = m.section(plane_origin=o, plane_normal=n)
    if s is not None:
        for e in s.discrete: axx.plot(e[:, a], e[:, b], color=col, lw=lw)
for axx, y, title in [(ax[0], 0.0, 'cut across the finger at y=0'), (ax[1], -2.0, 'cut at y=-2 (motor pocket at right)')]:
    draw(axx, band, [0, y, 0], [0, 1, 0], 0, 2, 'g'); draw(axx, frame, [0, y, 0], [0, 1, 0], 0, 2, 'b'); draw(axx, gems_new, [0, y, 0], [0, 1, 0], 0, 2, 'r')
    draw(axx, liner, [0, y, 0], [0, 1, 0], 0, 2, 'm')
    x0, x1 = isl_poly.bounds[0], isl_poly.bounds[2]
    axx.add_patch(Rectangle((x0, ISL_BOT), x1 - x0, ISLAND_T, color='k', alpha=.6, label='rigid island 0.6'))
    axx.add_patch(Rectangle((x0 + 0.5, ISL_TOP), x1 - x0 - 1, TOP_PART_H, color='orange', alpha=.3, label='top parts <=1.45'))
    fx0, fx1 = floor_poly.bounds[0], floor_poly.bounds[2]
    axx.add_patch(Rectangle((fx0, ISL_BOT - BOT_PART_H), fx1 - fx0, BOT_PART_H, color='orange', alpha=.2, label='bottom parts <=0.5'))
    axx.add_patch(Rectangle((-TONGUE_R, DISC_BOT), 2 * TONGUE_R, DISC_T, color='c', label='lens disc PCB'))
    for px in (-2.2, 2.2): axx.add_patch(Rectangle((px - 0.75, ISL_TOP), 1.5, pogo_h, color='gold', alpha=.8))
    if abs(y) < my: axx.add_patch(Rectangle((mx0 + MOTOR_CLR, mfloor), MOTOR[0], MOTOR[2], color='purple', alpha=.4, label='motor 4.5x4.5'))
    th_ = np.radians(np.linspace(-90 - a_cell / 2, -90 + a_cell / 2, 40))
    rr = [r_pk1 + CELL_CLR, r_pk1 + CELL_CLR + CELL_T]
    ring = np.r_[np.c_[BC_X + rr[0] * np.cos(th_), BC_Z + rr[0] * np.sin(th_)], np.c_[BC_X + rr[1] * np.cos(th_[::-1]), BC_Z + rr[1] * np.sin(th_[::-1])]]
    axx.add_patch(MPoly(ring, color='gold', alpha=.7, label='curved cell')) if abs(y) < CELL_W / 2 else None
    axx.add_patch(plt.Circle((BC_X, BC_Z), RB, fill=False, ls='--', color='gray'))
    axx.set_title(title); axx.set_aspect('equal'); axx.grid(alpha=.3)
ax[0].legend(loc='lower left', fontsize=7)
ax[2].plot(*seat_poly.exterior.xy, 'g', label='band seat outline'); ax[2].plot(*isl_poly.exterior.xy, 'k', label='island (top side)')
ax[2].plot(*floor_poly.exterior.xy, 'k--', label='island bottom usable')
ax[2].add_patch(Rectangle((mx0, -my), mx1 - mx0, 2 * my, color='purple', alpha=.3, label='motor pocket'))
for x, y in CHARGE: ax[2].add_patch(plt.Circle((x, y), CHARGE_D / 2, color='brown'))
ax[2].add_patch(plt.Circle((0, 0), TONGUE_R, fill=False, color='c', label='lens disc (above, 4 pogo pins)'))
ax[2].set_title('top view (z up): island %.0f + %.0f mm2' % (isl_poly.area, floor_poly.area)); ax[2].set_aspect('equal'); ax[2].grid(alpha=.3); ax[2].legend(fontsize=7)
plt.tight_layout(); plt.savefig(OUT + 'fit_check.png', dpi=80)

# ================================================================== export
band.export(OUT + 'hbo_band_US10.stl'); frame.export(OUT + 'hbo_frame.stl'); gems_new.export(OUT + 'hbo_gems.stl')
liner.export(OUT + 'hbo_liner.stl')
to_tm(tube(RB, RB + 1.6, -2.0, 2.0)).export(OUT + 'ring_size_test_US10.stl')
print('wrote', sorted(f for f in os.listdir(OUT) if f.endswith('.stl')))
sys.exit(0 if ok else 1)

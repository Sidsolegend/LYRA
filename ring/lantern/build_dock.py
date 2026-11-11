# LYRA lantern charging dock: PropCulture3D "John Stewart Power Battery" at 60 %, with the
# centre emblem turned into a charging peg the ring slides onto.
#   python build_dock.py      (needs trimesh + manifold3d + numpy; reads the lantern .3mf and
#                              the ring STLs from ../, writes STLs + dock_fit.png next to this file)
#
# Coordinates for the dock = the ring's band coordinates (ring/build_ring.py): ring axis = Y,
# ring face toward -Z, bore centre at (x=0, z=-0.87). Docked pose: ring face UP, magnet end (+Y)
# against the lantern. The peg axis is the ring axis; the lantern stop face is at Y = Y_STOP.
#
# Charging contacts: the ring's charge holes (band x = 5.0 / 8.2, y = 9.0, 1.5 mm) are filled
# with brass pins (1.5 mm rod) that touch the PCB pads and end flush with the bore; two short
# pogo pins in the peg press on them. Pogo holes below are vertical (parallel to the ring holes).
import os, sys, re, zipfile, json
import numpy as np, trimesh
from trimesh.creation import box, cylinder
HERE = os.path.dirname(os.path.abspath(__file__))
RING = os.path.join(HERE, '..')
SRC = os.path.join(RING, 'Lanterns_Johns_Power_Battery_2026_H2.3mf')
ENG = 'manifold'
SCALE = 0.60

RINGV = os.environ.get('RING', 'v1')      # RING=v15 builds the dock for the v1.5 (HBO-size) ring into lantern/v15/
OUT = HERE if RINGV == 'v1' else os.path.join(HERE, 'v15'); os.makedirs(OUT, exist_ok=True)
CZ = -0.87                 # bore centre z (ring)
BORE_R = 19.8 / 2          # US 10
PEG_R = BORE_R - 0.25      # 0.25 mm radial slide clearance
RING_HALF = 14.83          # ring half-length along Y (band bounds)
if RINGV == 'v15':
    # v1.5 ring (v15/build_ring.py, layout A) is built face UP with the bore at (bc x, bc z): turn it face down
    # (180 deg about Y), put the bore on (0, CZ) and centre it along Y, the charge end (+Y) toward the lantern
    V15 = os.path.join(RING, 'v15', 'out', 'A'); INFO = json.load(open(os.path.join(V15, 'board.json')))
    BCX, BCZ = INFO['bc']
    def v15_mesh(n):
        m = trimesh.load(os.path.join(V15, n + '.stl'), force='mesh', process=True); m.merge_vertices()
        m.apply_transform(trimesh.transformations.rotation_matrix(np.pi, [0, 1, 0])); m.apply_translation([BCX, 0, CZ + BCZ]); return m
    _b = v15_mesh('band'); V15_DY = -_b.bounds[:, 1].mean(); RING_HALF = (_b.bounds[1][1] - _b.bounds[0][1]) / 2
    _pv = _b.vertices[(_b.vertices[:, 2] > CZ + 0.5 * BORE_R) & (np.abs(_b.vertices[:, 0]) < 7.5)]
    V15_PALM = _pv[:, 1].max() + V15_DY       # palm side of the band ends here: the key fin starts just past it
Y_STOP = RING_HALF + 0.2   # where the ring's +Y end stops (front of the flat emblem)
Y_DISC = Y_STOP + 2.4      # centre-disc front face; the flat display emblem fills the gap
PEG_LEN = 21.0 if RINGV == 'v1' else 2 * RING_HALF - 0.4   # peg length from the stop (was ~31: the whole ring). Shorter = easier print; the
                           # charge contacts (y 9) and key fin (y 6.3+) are near the stop, the ring front overhangs
Y_TIP = Y_STOP - PEG_LEN   # peg tip
CHARGE = [(5.0, 9.0, '+'), (8.2, 9.0, '-')]   # band coords of the ring's charge holes (+ / -)
if RINGV == 'v15':                           # board pads: TP_CHGP (+) at board x = bc + 3.4, TP_CHGN (-) at bc - 3.4; face down flips x
    (gx, gy), (px, py) = INFO['charge']
    CHARGE = [(-(px - BCX), py + V15_DY, '+'), (-(gx - BCX), gy + V15_DY, '-')]
POGO_D, POGO_DEPTH = 1.6, 9.0                 # barrel bore (FDM holes print ~0.1-0.2 small, so 1.6 -> snug on the 1.5 barrel)
# v1.5 pogo pin (AliExpress cltgxdd size table): barrel 1.5, H 8.0 tip -> collar bottom, collar 2.0 x ~0.5, tail 2.0.
# The 2.0 collar can't pass the 1.6 bore, so each pin drops in tip-first from the peg's back through an ACCESS
# hole and sits on a step; fill the hole with epoxy after soldering (it also backs the pin up against the ring).
PIN_H, PIN_D, PIN_STICK, ACCESS_D = 8.0, 0.5, 0.8, 2.4   # stick = tip above the peg surface (0.57-1.07 needed)
WIRE_R = 1.9                                  # wire channels: 3 x 24 AWG (the magnetic connector's leads) bundle ~3.4 mm
FIN = (-7.2, 7.2, 6.3) if RINGV == 'v1' else (-7.2, 7.2, 8.2)     # key fin (v15: start set from the band below): x0, x1, start Y (runs to the stop) - passes through the open
                           # palm side of the band (8 mm long there), so the ring can only sit face-up; 6.3 = 0 collision, stops twist at +-4 deg

def load(n):
    z = zipfile.ZipFile(SRC)
    s = z.read(f'3D/Objects/object_{n}.model').decode()
    v = np.array(re.findall(r'<vertex x="([-\d.e]+)" y="([-\d.e]+)" z="([-\d.e]+)"', s), float)
    t = np.array(re.findall(r'<triangle v1="(\d+)" v2="(\d+)" v3="(\d+)"', s), int)
    return trimesh.Trimesh(v, t, process=True)

def bx(x0, x1, y0, y1, z0, z1):
    b = box(extents=[abs(x1 - x0), abs(y1 - y0), abs(z1 - z0)])
    b.apply_translation([(x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2]); return b

def ycyl(r, y0, y1, x=0.0, z=CZ, sections=128):
    c = cylinder(radius=r, height=abs(y1 - y0), sections=sections)
    c.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
    c.apply_translation([x, (y0 + y1) / 2, z]); return c

def zcyl(x, y, r, z0, z1, sections=48):
    c = cylinder(radius=r, height=abs(z1 - z0), sections=sections)
    c.apply_translation([x, y, (z0 + z1) / 2]); return c

# ---------------------------------------------------------------- lantern centre at 60 %
center = load(55)          # 40 x 40 x 19.7, axis = its Z, front (emblem recess) at +Z
center.apply_scale(SCALE)
# rotate so its axis runs along -Y (front face toward the ring), centre axis on the bore axis
center.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
cb = center.bounds
center.apply_translation([-cb.mean(0)[0], Y_DISC - cb[0][1], CZ - cb.mean(0)[2]])

# ---------------------------------------------------------------- peg + fin + emblem tip
peg = ycyl(PEG_R, Y_TIP, Y_DISC + 1.0)
def v15_lugs(y0, y1, grow=0.0):
    # v1.5 key: the band's edge slants from 22 deg below horizontal (y 6) to 43.5 deg ABOVE it (y >= 8.2, face
    # side): two lugs from -42.6 to -15 deg (palm +) past y 8.2 sit ~1 deg (0.15 mm) off that edge and stop the ring twisting
    from shapely.geometry import Polygon
    lugs = []
    for sgn in (1, -1):
        a0, a1, r0, r1 = np.radians(-42.6) - grow / 9.9, np.radians(-15.0) + grow / 9.9, PEG_R - 0.3, BORE_R + 1.8 + grow   # band edge sits at -43.5 deg past y 8
        arc = [(sgn * r * np.cos(a), r * np.sin(a)) for r, aa in ((r1, np.linspace(a0, a1, 12)), (r0, np.linspace(a1, a0, 12))) for a in aa]
        m = trimesh.creation.extrude_polygon(Polygon(arc), y1 - y0)              # polygon in (x, z-CZ), extruded along +z
        m.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))    # polygon (x, v) -> (x, z = v), extrusion -> -y
        m.apply_translation([0, y1, CZ]); lugs.append(m)
    return trimesh.boolean.union(lugs, engine=ENG)
if RINGV == 'v1':
    fin = bx(FIN[0], FIN[1], FIN[2], Y_DISC + 1.0, CZ, CZ + PEG_R + 4.5)     # down through the palm opening
else:
    fin = v15_lugs(FIN[2], Y_DISC + 1.0)
    # notch the lugs round the ring's motor housings (+0.15 mm): the housings run to y ~8.9 (lead room past the
    # motor), the lugs keep gripping the band edge from y 8.2 everywhere else
    _notch = []
    for hx0, hx1, hy0, hy1, hz0, hz1 in INFO.get('motor_house', []):
        g = 0.15
        _notch.append(bx(BCX - hx1 - g, BCX - hx0 + g, hy0 + V15_DY - g, hy1 + V15_DY + g, CZ + BCZ - hz1 - g, CZ + BCZ - hz0 + g))
    if _notch: fin = trimesh.boolean.difference([fin] + _notch, engine=ENG)
emblem = load(53); iris = load(54)
for m in (emblem, iris):
    m.apply_scale(2 * (PEG_R - 0.3) / 33.5)                               # emblem ring fits the peg end
    m.apply_transform(trimesh.transformations.rotation_matrix(-np.pi / 2, [1, 0, 0]))
eb = emblem.bounds
off = np.array([-eb.mean(0)[0], Y_TIP - eb[1][1] + 0.6, CZ - eb.mean(0)[2]])
emblem.apply_translation(off); iris.apply_translation(off)
dock = trimesh.boolean.union([center, peg, fin, emblem, iris], engine=ENG)

# pogo bores (vertical, under each ring hole) + wire channel back through the centre
cuts = []
pins = []
for x, y, pol in CHARGE:
    z_bore = CZ - np.sqrt(BORE_R ** 2 - x ** 2)          # where the ring's hole meets the bore
    z_peg = CZ - np.sqrt(PEG_R ** 2 - x ** 2)            # peg surface under it
    if RINGV == 'v1':
        cuts.append(zcyl(x, y, POGO_D / 2, z_peg - 0.5, z_peg + POGO_DEPTH))
    else:
        seat = z_peg - PIN_STICK + (PIN_H - PIN_D)          # collar's tip-side face rests here
        cuts.append(zcyl(x, y, POGO_D / 2, z_peg - 0.5, seat))
        cuts.append(zcyl(x, y, ACCESS_D / 2, seat, CZ + PEG_R + 1.0))   # collar seat + insertion hole out the peg's back
    pins.append((x, y, pol, round(z_peg - z_bore, 2)))
_xs = [c[0] for c in CHARGE]; _y = CHARGE[0][1]
cuts.append(bx(min(_xs) - 1.0, max(_xs) + 1.3, _y - 1.0, _y + 1.0, CZ - 2.0, CZ + 5.5))   # pocket joining the pogo tails
cuts.append(ycyl(1.6 if RINGV == 'v1' else WIRE_R, _y, Y_DISC + 13.0, x=(6.0 if RINGV == 'v1' else max(_xs)), z=CZ + 3.0, sections=32))  # wire channel into the lantern
# hall-sensor pocket right behind the emblem (feels the ring's gem-04 magnet when you press the
# worn ring to the emblem -> lantern plays the "charge" show) + its wire channel back along the peg
HALL = (5.0, 4.5, 3.5)     # pocket x, y, z (fits an A3144-style TO-92 or a tiny SMD hall board)
# front wall of the pocket: v1 1.2 mm. v1.5 0.5 mm: the emblem rim stands 1.8 mm proud of this centre face, so the
# ring's magnet (1 mm under its gem) is already ~3.3 mm from the sensor with a 0.5 mm wall; every 0.5 mm matters
HALL_WALL = 1.2 if RINGV == 'v1' else 0.5
cuts.append(bx(-HALL[0] / 2, HALL[0] / 2, Y_TIP + HALL_WALL, Y_TIP + HALL_WALL + HALL[1], CZ - HALL[2] / 2, CZ + HALL[2] / 2))
cuts.append(ycyl(1.2, Y_TIP + HALL_WALL, _y, x=0.0, z=CZ + 1.0, sections=24))
dock = trimesh.boolean.difference([dock] + cuts, engine=ENG)

# ---------------------------------------------------------------- fit check against the real ring
def load_stl(p):
    m = trimesh.load(p, force='mesh', process=True); m.merge_vertices(); return m
if RINGV == 'v1':
    band = max(load_stl(os.path.join(RING, 'lyra_band_US10.stl')).split(only_watertight=True), key=lambda m: m.volume)   # main body (texture shells are outside)
    frame = load_stl(os.path.join(RING, 'lyra_logo_frame_hollow.stl'))
else:
    band = v15_mesh('band'); band.apply_translation([0, V15_DY, 0])
    frame = v15_mesh('face_plate'); frame.apply_translation([0, V15_DY, 0])
    _lid = v15_mesh('motor_lid'); _lid.apply_translation([0, V15_DY, 0]); frame = trimesh.boolean.union([frame, _lid], engine=ENG)
ring = trimesh.boolean.union([band, frame], engine=ENG)
hit = trimesh.boolean.intersection([dock, ring], engine=ENG)
hit_v = hit.volume if len(hit.faces) else 0.0
# would the ring rotate? first angle at which the band hits the key fin. The pogo pin must stay on
# the brass pin end (r = bore 9.9 mm): allowed twist = asin(rod radius / 9.9) = 4.3 deg (1.5 mm) / 5.8 deg (2.0 mm)
lock_deg = None
for deg in (1, 2, 3, 4, 5, 6):
    hits = []
    for s in (1, -1):
        r2 = ring.copy(); r2.apply_transform(trimesh.transformations.rotation_matrix(np.radians(s * deg), [0, 1, 0], [0, 0, CZ]))
        h = trimesh.boolean.intersection([dock, r2], engine=ENG); hits.append(len(h.faces) and h.volume > 0.005)
    if all(hits): lock_deg = deg; break
ROD_R = 0.75 if RINGV == 'v1' else 1.0          # brass charge rod radius in the ring (v1 1.5 mm, v1.5 2.0 mm)
tol_deg = np.degrees(np.arcsin(ROD_R / BORE_R))
# slide-on path: the band must pass over everything at y < FIN start (fin only where the band never goes)
print('dock watertight', dock.is_watertight, 'bounds', dock.bounds.round(1).tolist())
print('docked ring vs dock collision volume: %.3f mm3' % hit_v)
print('key fin stops ring twist at +-%s deg (contacts stay on the brass pins up to +-%.1f deg): %s'
      % (lock_deg, tol_deg, 'OK' if lock_deg and lock_deg < tol_deg else 'TOO LOOSE'))
for x, y, pol, gap in pins:
    print(f'pogo {pol}: band x {x}, y {y}: peg surface is {gap} mm below the ring bore -> brass pin ends flush with the bore,'
          f' pogo plunger must stick out {gap + 0.3:.2f}-{gap + 0.8:.2f} mm'
          + (f' (v1.5 pin seated: {PIN_STICK:.2f} mm, compressed {PIN_STICK - gap:.2f} mm of its 2.0 stroke when docked)' if RINGV != 'v1' else ''))
PAD_Z = -14.37 if RINGV == 'v1' else CZ + BCZ - INFO['pcb_bot']
print('brass pin lengths (bore -> PCB pad at z %.2f): ' % PAD_Z + ', '.join(
    f'{pol} {abs((CZ - np.sqrt(BORE_R ** 2 - x ** 2)) - PAD_Z):.2f} mm' for x, y, pol in CHARGE))

dock.export(os.path.join(OUT, 'lantern_dock_center_60.stl'))   # one-piece version (kept)

# ---------------------------------------------------------------- removable-peg version
# Socket in the centre disc + plug on the peg, joined by a pre-wired 3-pin MAGNETIC pogo
# connector (5 V / GND / hall OUT): its magnets hold the peg, its pins carry the charge and
# the hall signal. A flat on the plug keys it so the fin always points down.
MAG = (10.6, 5.2, 4.6)        # connector half pocket x, z, depth - adjust to the one you buy
PLUG_R, PLUG_LEN, FLAT = 6.0, 6.0, 4.6      # plug radius / length; flat cut at z = CZ + FLAT
SOCK_CLR = 0.25                             # plug-in-socket slide clearance (0.15 binds on FDM PLA)
# split plane = the centre-disc face (Y_DISC): everything in front is the peg part
peg_part = trimesh.boolean.intersection([dock, bx(-30, 30, Y_TIP - 5, Y_DISC, -30, 30)], engine=ENG)
plug = trimesh.boolean.difference([ycyl(PLUG_R, Y_DISC, Y_DISC + PLUG_LEN), bx(-10, 10, Y_DISC - 1, Y_DISC + PLUG_LEN + 1, CZ + FLAT, CZ + 10)], engine=ENG)
peg_part = trimesh.boolean.union([peg_part, plug], engine=ENG)
peg_cuts = [bx(-MAG[0] / 2, MAG[0] / 2, Y_DISC + PLUG_LEN - MAG[2], Y_DISC + PLUG_LEN + 1, CZ - MAG[1] / 2, CZ + MAG[1] / 2),
            ycyl(1.4 if RINGV == 'v1' else WIRE_R, 9.0, Y_DISC + PLUG_LEN - MAG[2] + 0.5, x=0.0, z=CZ, sections=24)]   # wires: pogo/hall pocket -> connector
peg_part = trimesh.boolean.difference([peg_part] + peg_cuts, engine=ENG)
center_part = trimesh.boolean.intersection([dock, bx(-30, 30, Y_DISC, Y_DISC + 40, -30, 30)], engine=ENG)
# DISPLAY PLUG: the flat lantern emblem (original emblem ring at 60 %) on a keyed plug. It goes in
# the socket whenever the charging peg is out, so the lantern shows its emblem instead of a hole.
# (It can't be part of the centre: it would sit exactly where the plugged-in peg goes.)
flat = load(53); flat.apply_scale(SCALE)
flat.apply_transform(trimesh.transformations.rotation_matrix(-np.pi / 2, [1, 0, 0]))
fb = flat.bounds
flat.apply_scale([1, (Y_DISC - (Y_STOP + 0.1)) / (fb[1][1] - fb[0][1]), 1]); fb = flat.bounds   # fill stop -> disc
flat.apply_translation([-fb.mean(0)[0], Y_STOP + 0.1 - fb[0][1], CZ - fb.mean(0)[2]])
DISP_CLR = 0.12                             # snug push fit (no magnet on this one): plug is 0.13 fatter than the peg's
disp_plug = trimesh.boolean.difference([ycyl(PLUG_R + SOCK_CLR - DISP_CLR, Y_DISC - 0.5, Y_DISC + PLUG_LEN - 0.5),
                                        bx(-10, 10, Y_DISC - 1, Y_DISC + PLUG_LEN + 1, CZ + FLAT + SOCK_CLR - DISP_CLR, CZ + 10)], engine=ENG)
display = trimesh.boolean.union([flat, disp_plug], engine=ENG)
sock_cuts = [trimesh.boolean.difference([ycyl(PLUG_R + SOCK_CLR, Y_STOP - 3, Y_DISC + PLUG_LEN + 0.3),
                                         bx(-10, 10, Y_STOP - 4, Y_DISC + PLUG_LEN + 1, CZ + FLAT + SOCK_CLR, CZ + 10)], engine=ENG),
             bx(-MAG[0] / 2, MAG[0] / 2, Y_DISC + PLUG_LEN, Y_DISC + PLUG_LEN + MAG[2], CZ - MAG[1] / 2, CZ + MAG[1] / 2),
             ycyl(1.6 if RINGV == 'v1' else WIRE_R, Y_DISC + PLUG_LEN + MAG[2] - 0.5, Y_DISC + 14.0, x=0.0, z=CZ, sections=24),
             ycyl(PEG_R + 0.2, Y_STOP - 1, Y_DISC, sections=128),                       # room for the peg
             (bx(FIN[0] - 0.2, FIN[1] + 0.2, Y_STOP - 1, Y_DISC, CZ, CZ + PEG_R + 4.7) if RINGV == 'v1'
              else v15_lugs(Y_STOP - 1, Y_DISC, grow=0.2))]     # and its fin / lugs
center_part = trimesh.boolean.difference([center_part] + sock_cuts, engine=ENG)
if RINGV == 'v15':
    # v1.5 joint: POGO CONTACTS + QUARTER-TURN BAYONET (the magnetic connector bought for it is ~20 mm long and
    # can't fit the 24 mm centre disc). Plug end: three 2.0 mm brass rods, flush, at radius 0 (GND), 2.6 (5 V) and
    # 5.0 (hall OUT). Socket floor: three pogo pins (same as the ring's) at the same spots, pushed in tip-first from
    # the back so their collars seat on the back face. Each pogo only sweeps its own radius while the peg turns, so
    # it never touches another rod; GND (centre) makes first. Push in with the nubs at +-90 deg, turn 90 deg to lock.
    from shapely.geometry import Polygon
    def sector(r0, r1, a0, a1, y0, y1, n=24):
        aa = np.linspace(a0, a1, n)
        poly = [(r1 * np.cos(t), r1 * np.sin(t)) for t in aa] + [(r0 * np.cos(t), r0 * np.sin(t)) for t in aa[::-1]]
        m = trimesh.creation.extrude_polygon(Polygon(poly), y1 - y0)
        m.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0])); m.apply_translation([0, y1, CZ]); return m
    PLUG_R = 7.0
    Y_BACK = center.bounds[1, 1]                                  # socket part's back face
    SEAT = PIN_H - PIN_D - PIN_STICK                              # floor -> back face, so the pin collar seats on the back
    Y_FLOOR = Y_BACK - SEAT; PLUG_LEN = Y_FLOOR - 0.3 - Y_DISC
    CONTACTS = [(0.0, 0.0, 'GND'), (2.6, 0.0, '5V'), (5.0, np.pi, 'HALL')]   # radius, angle (locked), signal
    NUB_A = (0.0, np.pi); NUB_W, NUB_H = np.radians(18), 1.0               # nubs: 18 deg wide, 1.0 mm proud
    NY0, NY1 = Y_DISC + PLUG_LEN - 2.2, Y_DISC + PLUG_LEN - 0.7           # nub span along the axis
    TURN = np.pi / 2                                                       # enter at -90 deg, turn +90 deg to lock
    def plug_body(r, y0, y1):
        m = trimesh.boolean.union([ycyl(r, y0, y1)] + [sector(r - 0.5, PLUG_R + NUB_H, a - NUB_W / 2, a + NUB_W / 2, NY0, NY1) for a in NUB_A], engine=ENG)
        return m
    peg_part = trimesh.boolean.intersection([dock, bx(-30, 30, Y_TIP - 5, Y_DISC, -30, 30)], engine=ENG)
    peg_part = trimesh.boolean.union([peg_part, plug_body(PLUG_R, Y_DISC, Y_DISC + PLUG_LEN)], engine=ENG)
    ROD_L = 3.0
    peg_cuts = [ycyl(WIRE_R, _y, Y_DISC, x=0.0, z=CZ, sections=24),                  # wires: pogo/hall pocket -> plug
                ycyl(5.6, Y_DISC - 3.0, Y_DISC + PLUG_LEN - ROD_L, sections=64)]     # wire cavity behind the rods
    for r, a, _ in CONTACTS:
        peg_cuts.append(ycyl(1.05, Y_DISC + PLUG_LEN - ROD_L - 0.5, Y_DISC + PLUG_LEN + 1, x=r * np.cos(a), z=CZ + r * np.sin(a), sections=32))
    peg_part = trimesh.boolean.difference([peg_part] + peg_cuts, engine=ENG)
    G = 0.3                                                                  # nub / slot clearance
    sock_cuts = [ycyl(PLUG_R + SOCK_CLR, Y_STOP - 3, Y_FLOOR)]
    for a in NUB_A:
        ae = a - TURN
        sock_cuts.append(sector(PLUG_R - 0.5, PLUG_R + NUB_H + G, ae - NUB_W / 2 - G / PLUG_R, ae + NUB_W / 2 + G / PLUG_R, Y_STOP - 3, NY1 + G))   # entry slot
        sock_cuts.append(sector(PLUG_R - 0.5, PLUG_R + NUB_H + G, ae - NUB_W / 2 - G / PLUG_R, a + NUB_W / 2 + G / PLUG_R, NY0 - 0.1, NY1 + G))      # turn groove, ends at the lock stop
    for r, a, _ in CONTACTS:                                                  # pogo bores, through to the back face
        sock_cuts.append(ycyl(POGO_D / 2, Y_FLOOR - 0.5, Y_BACK + 1, x=r * np.cos(a), z=CZ + r * np.sin(a), sections=32))
    center_part = trimesh.boolean.intersection([dock, bx(-30, 30, Y_DISC, Y_DISC + 40, -30, 30)], engine=ENG)
    center_part = trimesh.boolean.difference([center_part] + sock_cuts, engine=ENG)
    disp_plug = plug_body(PLUG_R - DISP_CLR + SOCK_CLR - 0.25, Y_DISC - 0.5, Y_DISC + PLUG_LEN - 1.0)   # stops short of the pogo tips
    display = trimesh.boolean.union([flat, disp_plug], engine=ENG)
    # assembly path: peg turned back 90 deg slides in, then turns to the lock; display plug the same
    # (a rotation of t about +y moves a point at angle a in the (x, z) plane to a - t: entry = rotate by +TURN)
    def path_hits(part):
        worst = 0.0
        for dy in np.arange(-PLUG_LEN - 1.0, 0.01, 0.5):
            m = part.copy(); m.apply_transform(trimesh.transformations.rotation_matrix(TURN, [0, 1, 0], [0, 0, CZ])); m.apply_translation([0, dy, 0])
            h = trimesh.boolean.intersection([m, center_part], engine=ENG); worst = max(worst, h.volume if len(h.faces) else 0)
        for t in np.linspace(TURN, 0, 10):
            m = part.copy(); m.apply_transform(trimesh.transformations.rotation_matrix(t, [0, 1, 0], [0, 0, CZ]))
            h = trimesh.boolean.intersection([m, center_part], engine=ENG); worst = max(worst, h.volume if len(h.faces) else 0)
        return worst
    _plug_only = lambda m: trimesh.boolean.intersection([m, bx(-30, 30, Y_DISC - 0.01, Y_DISC + 40, -30, 30)], engine=ENG)
    print('v1.5 joint: plug r %.1f x %.2f long, socket floor -> back %.2f mm (pin collar seats on the back face), pogo tips %.2f proud, '
          'compressed %.2f when locked' % (PLUG_R, PLUG_LEN, SEAT, PIN_STICK, PIN_STICK - 0.3))
    BAYONET = (path_hits(_plug_only(peg_part)), path_hits(_plug_only(display)))
    print('  bayonet path (slide in at -90 deg, turn to lock): peg plug worst overlap %.3f mm3, display plug %.3f mm3' % BAYONET)
    _bp = [(r * np.cos(a), r * np.sin(a)) for r, a, _ in CONTACTS]
    print('  contacts (locked): ' + ', '.join('%s r %.1f' % (n, r) for r, a, n in CONTACTS) +
          ' | pogo sweep never crosses another rod: %s' % all(abs(r1 - r2) > 1.0 + 0.45 for i, (r1, _, _) in enumerate(CONTACTS) for (r2, _, _) in CONTACTS[i + 1:]))
def clean(m):                              # drop boolean slivers (< 1 mm3) so each STL is one printable solid
    parts = [b for b in m.split(only_watertight=False) if abs(b.volume) > 1.0]
    return trimesh.util.concatenate(parts) if len(parts) > 1 else parts[0]
peg_part, center_part, display = clean(peg_part), clean(center_part), clean(display)
peg_part.export(os.path.join(OUT, 'lantern_peg_removable.stl'))
center_part.export(os.path.join(OUT, 'lantern_center_socket_60.stl'))
display.export(os.path.join(OUT, 'lantern_display_plug.stl'))
def print_pose(m, ax, ang, name):          # orientations picked with print_check.py (least mid-air area)
    p = m.copy(); p.apply_transform(trimesh.transformations.rotation_matrix(ang, ax)); p.apply_translation(-p.bounds[0] * [0, 0, 1])
    p.export(os.path.join(OUT, name))
print_pose(peg_part, [1, 0, 0], np.pi, 'lantern_peg_removable_PRINT.stl')
print_pose(center_part, [1, 0, 0], -np.pi / 2, 'lantern_center_socket_60_PRINT.stl')
print_pose(display, [1, 0, 0], -np.pi / 2, 'lantern_display_plug_PRINT.stl')   # emblem face on the bed, plug up
hp = trimesh.boolean.intersection([peg_part, ring], engine=ENG); hc = trimesh.boolean.intersection([center_part, ring], engine=ENG)
hpc = trimesh.boolean.intersection([peg_part, center_part], engine=ENG)
hdc = trimesh.boolean.intersection([display, center_part], engine=ENG)
print('removable peg: watertight', peg_part.is_watertight, ' centre socket: watertight', center_part.is_watertight)
print('  ring vs peg %.3f mm3, ring vs centre %.3f mm3, peg vs centre (plugged in) %.3f mm3'
      % (hp.volume if len(hp.faces) else 0, hc.volume if len(hc.faces) else 0, hpc.volume if len(hpc.faces) else 0))
print('  display plug: watertight', display.is_watertight, 'bodies', len(display.split(only_watertight=False)),
      '| vs centre (plugged in) %.3f mm3' % (hdc.volume if len(hdc.faces) else 0))
for nm, m in (('peg', peg_part), ('centre', center_part), ('display', display)):
    bodies = sorted([abs(b.volume) for b in m.split(only_watertight=False)], reverse=True)
    print('  %s bodies (mm3): %s' % (nm, [round(v, 2) for v in bodies[:4]]))
# the rest of the lantern, scaled (printed as the designer intended)
for n, name in ((48, 'body_hollow'), (50, 'top'), (51, 'handle'), (60, 'base'), (64, 'center_rings')):
    m = load(n); m.apply_scale(SCALE); m.export(os.path.join(OUT, f'lantern_{name}_60.stl'))
print('exported lantern parts at 60 %')

import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
fig, ax = plt.subplots(1, 2, figsize=(14, 6))
for a, (n, o, idx, t) in zip(ax, [((1, 0, 0), (0, 0, 0), (1, 2), 'side (x=0): lantern at right, ring face up = -z'),
                                   ((0, 1, 0), (0, CHARGE[0][1], 0), (0, 2), 'across the peg at the charge holes (y=%.1f)' % CHARGE[0][1])]):
    for m, c in ((dock, 'g'), (band, 'k'), (frame, 'b')):
        s = m.section(plane_origin=o, plane_normal=n)
        if s is not None:
            for e in s.discrete: a.plot(e[:, idx[0]], e[:, idx[1]], c + '-', lw=.8)
    a.invert_yaxis(); a.set_aspect('equal'); a.grid(alpha=.3); a.set_title(t)
plt.tight_layout(); plt.savefig(os.path.join(OUT, 'dock_fit.png'), dpi=90)

# slide-on: the ring goes onto the peg from its tip and slides to the stop; nothing may block it on the way
SLIDE = 0.0
if RINGV == 'v15':
    for _dy in np.arange(-(2 * RING_HALF + 2.0), 0.01, 0.5):
        _r = ring.copy(); _r.apply_translation([0, _dy, 0])
        _h = trimesh.boolean.intersection([dock, _r], engine=ENG); SLIDE = max(SLIDE, _h.volume if len(_h.faces) else 0.0)
    print('slide-on (ring from the peg tip to the stop, 0.5 mm steps): worst overlap %.3f mm3' % SLIDE)

# exit status for sim/run_all.sh: any collision, a twist stop that doesn't hold, or a blocked bayonet = failure
_bad = []
if hit_v > 0.01: _bad.append('docked ring hits the dock (%.3f mm3)' % hit_v)
if not (lock_deg and lock_deg < tol_deg): _bad.append('twist stop does not hold the ring on the charge rods')
for _nm, _h in (('ring vs peg', hp), ('ring vs centre', hc), ('peg vs centre', hpc), ('display vs centre', hdc)):
    if len(_h.faces) and _h.volume > 0.01: _bad.append('%s overlap %.3f mm3' % (_nm, _h.volume))
if RINGV == 'v15' and max(BAYONET) > 0.01: _bad.append('bayonet path blocked')
if SLIDE > 0.01: _bad.append('ring blocked while sliding on (%.3f mm3)' % SLIDE)
print('DOCK RESULT:', 'PASS' if not _bad else 'FAIL - ' + '; '.join(_bad))
sys.exit(1 if _bad else 0)

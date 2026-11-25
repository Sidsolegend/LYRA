#!/usr/bin/env python3
# LYRA ring v1.5: independent check of everything that gets printed, in build123d (OpenCascade) - a second CAD kernel
# next to the manifold / trimesh checks that made the parts. Slow (15-30 min): run it in the background; it logs as it goes.
#   ring/.venv/bin/python sim/b3d_check.py [print_bundle_dir] | tee sim/b3d_check.log
# Needs kicad/outline.json (sim/dump_outline.py, run with KiCad's python) and the CANIS print_check.py.
#  1 the print bundle: each STL byte-identical to its source, valid closed solid(s), on the bed, 1:1 (volume + sorted
#    extents = its assembly part), coupons the right thickness, fits an A1 mini bed
#  2 print pose: bed contact + mid-air (unsupported) areas, CANIS print_check.py at a 0.1 mm grid
#  3 bought parts modelled natively (board from KiCad Edge.Cuts, cell, motor, rods, magnet) in the printed ring: how far
#    each can grow before it touches plastic = its real clearance (FDM pockets print ~0.1-0.2 mm small)
#  4 dock: pogo pins, plug rods, hall sensor in the printed peg / socket, same clearance test
# Every boolean is backed by a positive control; an exception is reported as ERROR, never as a pass. Exit 1 on FAIL/ERROR.
import os, sys, json, time, filecmp, importlib.util, tempfile, itertools, gc, warnings
warnings.filterwarnings('ignore')
import numpy as np, trimesh, shapely.geometry as sg
from build123d import Mesher, Face, Wire, Vector, Box, Cylinder, Pos, Rot, Align, extrude

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))        # ring/v15
RING = os.path.dirname(HERE)
BUNDLE = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser('~/Desktop/LYRA_ring_prints')
OUT_A = os.path.join(HERE, 'out', 'A'); I = json.load(open(os.path.join(OUT_A, 'board.json')))
PB = I['pcb_bot']; BCX, BCZ = I['bc']; RB = I['rb']
DOCK = os.path.join(RING, 'lantern', 'v15')
PRINT_CHECK = os.path.expanduser('~/Desktop/CANIS/hardware/cad/print_check.py')
BED = 175.0                                                                 # A1 mini: 180 mm cube, keep a margin
MIN_GAP = 0.10                                                              # clearance under this: a printed pocket may pinch

T0 = time.time(); RES = []
def log(level, block, msg):
    RES.append(level); print('[%5.0fs] %-5s %-30s %s' % (time.time() - T0, level, block, msg), flush=True)
def section(t): print('\n=== %s' % t, flush=True)

def load_b3d(path):
    t = time.time(); shapes = Mesher().read(path)
    return shapes, time.time() - t
def vol(r):
    return float(r.volume) if r is not None else 0.0
def overlap(a, b):
    """overlap volume (mm3) of two build123d shapes; raises on kernel errors (caller reports ERROR)"""
    return vol(a & b)

# ------------------------------------------------------------------ 1. the print bundle
FILES = [  # (path in bundle, source file, assembly part in out/A or None, expected bodies, expected thickness or None)
    ('1_ring_parts/1_band_PRINT.stl',       f'{HERE}/print_A/1_band_PRINT.stl',       'band', 1, None),
    ('1_ring_parts/2_face_plate_PRINT.stl', f'{HERE}/print_A/2_face_plate_PRINT.stl', 'face_plate', 1, None),
    ('1_ring_parts/3_diffuser_PRINT.stl',   f'{HERE}/print_A/3_diffuser_PRINT.stl',   'diffuser', 1, None),
    ('1_ring_parts/4_gems_PRINT.stl',       f'{HERE}/print_A/4_gems_PRINT.stl',       'gems', 4, None),
    ('1_ring_parts/5_lens_PRINT.stl',       f'{HERE}/print_A/5_lens_PRINT.stl',       'lens', 1, None),
    ('1_ring_parts/6_motor_lid_PRINT.stl',  f'{HERE}/print_A/6_motor_lid_PRINT.stl',  'motor_lid', 1, None),
    ('2_test_pieces/b1_touch_coupon_3.3mm.stl', f'{RING}/v1/0_print_tests/b1_touch_coupon_3.3mm.stl', None, 1, 3.3),
    ('2_test_pieces/b2_touch_coupon_3.0mm.stl', f'{RING}/v1/0_print_tests/b2_touch_coupon_3.0mm.stl', None, 1, 3.0),
    ('2_test_pieces/b3_touch_coupon_2.0mm.stl', f'{RING}/v1/0_print_tests/b3_touch_coupon_2.0mm.stl', None, 1, 2.0),
    ('2_test_pieces/t1_profile_slice_wearable.stl', f'{HERE}/print_A/t1_profile_slice_wearable.stl', None, None, None),
    ('2_test_pieces/t2_board_dummy_tallest_parts.stl', f'{HERE}/print_A/t2_board_dummy_tallest_parts.stl', None, None, None),
    ('2_test_pieces/t3_battery_dummy_301012.stl', f'{HERE}/print_A/t3_battery_dummy_301012.stl', None, 1, None),
    ('2_test_pieces/t4_motor_dummy_4.5x4.5x11.6.stl', f'{HERE}/print_A/t4_motor_dummy_4.5x4.5x11.6.stl', None, 1, None),
    ('2_test_pieces/t5_hole_test_v15.stl', f'{HERE}/print_A/t5_hole_test_v15.stl', None, 1, None),
    ('3_dock_later/lantern_peg_removable_PRINT.stl', f'{DOCK}/lantern_peg_removable_PRINT.stl', f'{DOCK}/lantern_peg_removable.stl', 1, None),
    ('3_dock_later/lantern_center_socket_60_PRINT.stl', f'{DOCK}/lantern_center_socket_60_PRINT.stl', f'{DOCK}/lantern_center_socket_60.stl', 1, None),
    ('3_dock_later/lantern_display_plug_PRINT.stl', f'{DOCK}/lantern_display_plug_PRINT.stl', f'{DOCK}/lantern_display_plug.stl', 1, None),
]
print('LYRA ring v1.5 - build123d (OpenCascade) check of everything printed\nbundle: %s' % BUNDLE, flush=True)
section('1. print bundle: files, solids, scale, bed')
ONLY = os.environ.get('B3D_ONLY')                                           # e.g. B3D_ONLY=t2_,peg: check just these files
for rel, src, asm, n_exp, thick in FILES:
    name = rel.split('/')[-1]; p = os.path.join(BUNDLE, rel)
    if ONLY and not any(k in name for k in ONLY.split(',')): continue
    shapes = None; gc.collect()                                             # free the previous part (OpenCascade solids are big)
    if not os.path.exists(p): log('FAIL', name, 'missing from the bundle'); continue
    if not filecmp.cmp(p, src, shallow=False): log('FAIL', name, 'differs from its source %s (re-copy the bundle)' % src)
    try:
        # multi-body files (gems, the wearable slice, the board dummy): OpenCascade reads several shells as ONE invalid
        # solid, so split them first and check each body on its own (plus that they don't overlap)
        bodies = trimesh.load(p, force='mesh').split(only_watertight=False)
        if len(bodies) > 1:
            shapes, dt = [], 0.0
            with tempfile.TemporaryDirectory() as td:
                for k, b in enumerate(bodies):
                    f = os.path.join(td, 'b%d.stl' % k); b.export(f); sh, t = load_b3d(f); shapes += sh; dt += t
            # body-vs-body overlap with manifold: OpenCascade blows up (killed, out of memory) on bodies that share a
            # flat face, like the board dummy's plate and part block
            ov = 0.0
            for a, b in itertools.combinations(bodies, 2):
                h = trimesh.boolean.intersection([a, b], engine='manifold'); ov += abs(h.volume) if len(h.faces) else 0.0
            if ov > 0.001: log('FAIL', name, 'its %d bodies overlap by %.3f mm3' % (len(shapes), ov))
        else:
            shapes, dt = load_b3d(p)
    except Exception as e:
        log('ERROR', name, 'build123d could not import it: %s' % e); continue
    kinds = sorted({type(s).__name__ for s in shapes}); valid = all(s.is_valid for s in shapes)
    v = sum(vol(s) for s in shapes)
    lo = np.min([[s.bounding_box().min.X, s.bounding_box().min.Y, s.bounding_box().min.Z] for s in shapes], 0)
    hi = np.max([[s.bounding_box().max.X, s.bounding_box().max.Y, s.bounding_box().max.Z] for s in shapes], 0)
    ext = hi - lo; probs = []
    if kinds != ['Solid']: probs.append('not all closed solids: %s' % kinds)
    if not valid: probs.append('OpenCascade says invalid')
    if n_exp and len(shapes) != n_exp: probs.append('%d bodies (expected %d)' % (len(shapes), n_exp))
    if abs(lo[2]) > 0.01: probs.append('not on the bed (z min %.3f)' % lo[2])
    if ext.max() > BED: probs.append('too big for an A1 mini bed')
    if thick is not None and abs(ext[2] - thick) > 0.02: probs.append('thickness %.2f, should be %.1f' % (ext[2], thick))
    if asm:
        a = trimesh.load(asm if asm.endswith('.stl') else os.path.join(OUT_A, asm + '.stl'), force='mesh')
        av, ae = abs(a.volume), np.sort(a.extents)
        if abs(v - av) > 0.005 * av: probs.append('volume %.2f vs assembly part %.2f (not 1:1?)' % (v, av))
        if np.abs(np.sort(ext) - ae).max() > 0.05: probs.append('extents %s vs assembly %s' % (np.round(np.sort(ext), 2), np.round(ae, 2)))
    log('FAIL' if probs else 'PASS', name, '; '.join(probs) if probs else
        '%d valid solid%s, %.1f mm3, %s mm, on the bed%s (import %.0f s)' % (len(shapes), '' if len(shapes) == 1 else 's', v,
        np.round(ext, 2), ', 1:1 with its assembly part' if asm else (', %.1f mm thick' % ext[2] if thick else ''), dt))

# ------------------------------------------------------------------ 2. print pose
section('2. print pose (bed contact, mid-air areas; CANIS print_check.py at 0.1 mm)')
try:
    spec = importlib.util.spec_from_file_location('print_check', PRINT_CHECK); pc = importlib.util.module_from_spec(spec); spec.loader.exec_module(pc)
    pc.PITCH, pc.MIN_AREA = 0.1, 1.0
    # printed with supports on purpose: the band (finger hole); the peg lies on its side so its pogo bores stay
    # vertical (their 0.05 mm fit needs round holes), and its round underside needs tree supports from the build plate
    SUPPORTS = {'1_band_PRINT.stl', 'lantern_peg_removable_PRINT.stl'}
    for rel, *_ in FILES:
        name = rel.split('/')[-1]
        if ONLY and not any(k in name for k in ONLY.split(',')): continue
        tris = pc.load_stl(os.path.join(BUNDLE, rel)); s = pc.support_analysis(tris)
        bad = [r for r in s['midair'] if r['cantilever_mm2'] > pc.MIN_AREA and (r['reach_mm'] or 99) > pc.SAFE_DIST]
        longb = [r for r in s['midair'] if r['bridge_mm2'] > pc.MIN_AREA and (r['reach_mm'] or 99) > 15]
        msg = 'bed contact %.1f mm2 of %.1f footprint' % (s['bed_contact_mm2'], s['footprint_mm2'])
        if s['bed_contact_mm2'] < 2.0: log('FAIL', name, msg + ': barely touches the bed')
        elif bad and name in SUPPORTS:
            log('INFO', name, msg + '; %d overhang band(s) up to %.1f mm2: expected, print with supports' % (len(bad), max(r['cantilever_mm2'] for r in bad)))
        elif bad:
            log('FAIL', name, msg + '; unsupported overhang: ' + ', '.join('z %.1f: %.1f mm2 reaching %s mm' % (r['z'], r['cantilever_mm2'], r['reach_mm']) for r in bad[:3]))
        elif longb: log('WARN', name, msg + '; long bridge at z %.1f' % longb[0]['z'])
        else: log('PASS', name, msg + '; nothing hangs in mid-air beyond a short overhang or bridge')
except Exception as e:
    log('ERROR', 'print pose', 'print_check.py failed: %s' % e)

# ------------------------------------------------------------------ helpers for 3 / 4
GROW = [0.0, 0.05, 0.10, 0.15, 0.20, 0.25, 0.30, 0.40, 0.50]
def clearance(name, make, obstacles, design, note=''):
    """make(g) -> part grown by g; find the largest g with no overlap against any obstacle = the real clearance"""
    ok = None
    try:
        for g in GROW:
            part = make(g); hit = sum(overlap(part, o) for o in obstacles)
            if hit > 0.001:
                if ok is None:
                    log('FAIL', name, 'COLLIDES at nominal size (%.3f mm3)%s' % (hit, note)); return
                break
            ok = g
        else:
            log('WARN', name, 'no contact even grown %.2f mm: placement may be wrong (design gap %.2f)' % (GROW[-1], design)); return
        nxt = GROW[GROW.index(ok) + 1]
        # clearance lies between ok and nxt. FAIL: less than designed (something intrudes). WARN: as designed but
        # under MIN_GAP, so printer tolerance decides it (covered by the t5 hole test / test fits). PASS otherwise.
        if nxt < design - 0.001: lvl = 'FAIL'
        elif nxt <= MIN_GAP: lvl = 'WARN'
        else: lvl = 'PASS'
        log(lvl, name, 'clearance %.2f-%.2f mm (design %.2f)%s%s' % (ok, nxt, design, note,
            '  <- tight: printer tolerance decides this one' if lvl == 'WARN' else ''))
    except Exception as e:
        log('ERROR', name, 'boolean failed: %s' % e)
def box(x0, x1, y0, y1, z0, z1):
    b = Pos(x0, y0, z0) * Box(x1 - x0, y1 - y0, z1 - z0, align=(Align.MIN,) * 3); return b
def zcyl(x, y, r, z0, z1): return Pos(x, y, z0) * Cylinder(r, z1 - z0, align=(Align.CENTER, Align.CENTER, Align.MIN))
def ycyl(x, z, r, y0, y1):
    c = Pos(x, y0, z) * Rot(-90, 0, 0) * Cylinder(r, y1 - y0, align=(Align.CENTER, Align.CENTER, Align.MIN))
    bb = c.bounding_box(); assert abs(bb.min.Y - y0) < 1e-6 and abs(bb.max.Y - y1) < 1e-6, 'ycyl orientation'
    return c
def prism(poly, z0, z1):
    pts = [Vector(x, y, z0) for x, y in list(sg.polygon.orient(poly, 1.0).exterior.coords)[:-1]]
    return extrude(Face(Wire.make_polygon(pts, close=True)), amount=z1 - z0)

# ------------------------------------------------------------------ 3. bought parts in the printed ring (ring coords)
section('3. bought parts in the printed ring (clearance before they touch plastic)')
if os.environ.get('B3D_QUICK'): print('    (B3D_QUICK: sections 3-4 skipped)'); RES.append('INFO')
else:
 try:
     S = {}
     for n in ('band', 'motor_lid', 'face_plate', 'diffuser'):
         sh, dt = load_b3d(os.path.join(OUT_A, n + '.stl')); S[n] = sh[0]; print('    loaded %s (%.0f s)' % (n, dt), flush=True)
     # positive control: the lid pushed 0.3 mm down must hit the housing it sits on
     ctrl = overlap(Pos(0, 0, -0.3) * S['motor_lid'], S['band'])
     log('PASS' if ctrl > 0.01 else 'ERROR', 'control: lid 0.3 mm low', 'overlap %.3f mm3 (must be > 0, else the boolean checks are blind)' % ctrl)
     OL = json.load(open(os.path.join(HERE, 'kicad', 'outline.json'))); bpoly = sg.Polygon(OL['outline']).buffer(0)
     clearance('board (KiCad outline) in cavity', lambda g: prism(bpoly.buffer(g, join_style=2), PB + 0.02, PB + OL['thickness']),
               [S['band'], S['motor_lid']], 0.15, '; routed board outlines are typically +-0.1-0.2 mm')
     clearance('cell 12 x 10 (sides)', lambda g: box(BCX - 6 - g, BCX + 6 + g, -5 - g, 5 + g, PB - 0.1 - 3.0 + 0.3, PB - 0.1), [S['band']], 0.20)
     # cell thickness: grown upward it meets the board (0.1 mm gap, 0.06 of it Kapton)
     board = prism(bpoly, PB, PB + OL['thickness'])
     clearance('cell 3.0 mm thick (top)', lambda g: box(BCX - 6, BCX + 6, -5, 5, PB - 0.1 - 3.0 + 0.3, PB - 0.1 + g), [board], 0.10,
               '; Kapton (0.06) uses most of it: a cell over ~3.04 mm lifts the board off its ledge')
     m = I['motor']
     clearance('motor 4.5 x 11.6 (sides)', lambda g: box(m[0] - g, m[1] + g, m[2] - g, m[3] + g, m[4] + 0.05, m[5]), [S['band'], S['motor_lid']], 0.20)
     for (x, y), lab in zip(I['charge'], ('-', '+')):
         zb = BCZ + np.sqrt(RB ** 2 - (x - BCX) ** 2) + 0.05
         clearance('brass rod %s (2.0 in 2.1 hole)' % lab, lambda g, x=x, y=y, zb=zb: zcyl(x, y, 1.0 + g, zb, PB - 1.05), [S['band']], 0.05,
                   '; the t5 hole test tells you if your printer needs 2.2')
     mx, my, md, mz0, mz1 = I['magnet']
     clearance('magnet 3 x 1 in face plate', lambda g: zcyl(mx, my, md / 2 + g, mz0 + 0.02, mz1 - 0.02), [S['face_plate']], 0.15)
 except Exception as e:
     log('ERROR', 'ring parts', 'could not run: %s' % e)

 # ------------------------------------------------------------------ 4. dock parts (dock coords, as build_dock.py makes them)
 section('4. dock: bought parts in the printed peg and socket')
 try:
     CZ = -0.87; PEG_R = 19.8 / 2 - 0.25
     band_tm = trimesh.load(os.path.join(OUT_A, 'band.stl')); RING_HALF = (band_tm.bounds[1, 1] - band_tm.bounds[0, 1]) / 2
     Y_STOP = RING_HALF + 0.2; Y_DISC = Y_STOP + 2.4; Y_TIP = Y_STOP - (2 * RING_HALF - 0.4)
     peg, dt = load_b3d(os.path.join(DOCK, 'lantern_peg_removable.stl')); peg = peg[0]
     sock, dt2 = load_b3d(os.path.join(DOCK, 'lantern_center_socket_60.stl')); sock = sock[0]
     Y_BACK = sock.bounding_box().max.Y; Y_FLOOR = Y_BACK - (8.0 - 0.5 - 0.8); PLUG_LEN = Y_FLOOR - 0.3 - Y_DISC
     ctrl = overlap(box(-1, 1, -1, 1, CZ - 7, CZ - 5), peg)                        # solid peg body there (8 mm3)
     log('PASS' if ctrl > 1.0 else 'ERROR', 'control: probe in peg body', 'overlap %.2f mm3 (must be > 0)' % ctrl)
     for x in (-3.4, 3.4):                                                          # ring charge pogo pins (pointing -z)
         zp = CZ - np.sqrt(PEG_R ** 2 - x ** 2); seat = zp - 0.8 + (8.0 - 0.5)
         clearance('ring pogo barrel x=%+.1f' % x, lambda g, x=x, zp=zp, seat=seat: zcyl(x, 7.7, 0.75 + g, zp + 1.2, seat - 0.05), [peg], 0.05)
         clearance('ring pogo collar x=%+.1f' % x, lambda g, x=x, seat=seat: zcyl(x, 7.7, 1.0 + g, seat + 0.02, seat + 0.5), [peg], 0.20)
     for r, a, lab in ((0.0, 0.0, 'GND'), (2.6, 0.0, '5V'), (5.0, np.pi, 'HALL')):
         x, z = r * np.cos(a), CZ + r * np.sin(a)
         clearance('socket pogo %s' % lab, lambda g, x=x, z=z: ycyl(x, z, 0.75 + g, Y_FLOOR + 1.2, Y_BACK - 0.05), [sock], 0.05)
         clearance('plug rod %s' % lab, lambda g, x=x, z=z: ycyl(x, z, 1.0 + g, Y_DISC + PLUG_LEN - 3.5 + 0.05, Y_DISC + PLUG_LEN), [peg], 0.05)
     y0 = Y_TIP + 0.5 + 0.05                                                        # A3144 (UA, ~4.1 x 1.6 x 3.0) flat on the pocket's front wall
     clearance('hall sensor A3144 in pocket', lambda g: box(-2.05 - g, 2.05 + g, y0, y0 + 1.6, CZ - 1.5 - g, CZ + 1.5 + g), [peg], 0.25)
 except Exception as e:
     log('ERROR', 'dock parts', 'could not run: %s' % e)

n = {k: RES.count(k) for k in ('PASS', 'WARN', 'FAIL', 'ERROR', 'INFO')}
print('\nRESULT: %d pass, %d warn, %d fail, %d error, %d info  (%.0f s)' % (n['PASS'], n['WARN'], n['FAIL'], n['ERROR'], n['INFO'], time.time() - T0), flush=True)
sys.exit(1 if n['FAIL'] or n['ERROR'] else 0)

# Legalise the v1.5 placement (HBO face board, battery under it) (both sides): each part moves the least distance from its PLACE
# spot (gen_pcb.py) to clear every courtyard, the outline, the antenna keep-out and - on the bottom
# side - the height limit over the finger (bottom_h_by_x from ../out/island.json). A part that has no
# legal spot within 6 mm on its side is tried on the other side. Writes place.json (gen_pcb.py reads it)
# and placement.png. Needs shapely + matplotlib (normal Python, not KiCad's).
import ast, json, math, os
import numpy as np
from shapely.geometry import box, Point, Polygon
HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, 'gen_pcb.py')).read()
island = json.load(open(os.path.join(HERE, '..', 'out', 'A', 'board.json')))
BC_X = island['bc'][0]
def const(name):
    for n in ast.parse(src).body:
        if isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '') == name:
            ENV[name] = eval(compile(ast.Expression(n.value), name, 'eval'), ENV); return ENV[name]
    raise KeyError(name)
ENV = {'ISLAND': island, 'BC_X': BC_X}
const('FEED_Y'); const('FEED_XD')
PLACE, PADS, AK, TAIL, PRIORITY, FIXED = const('PLACE'), const('BOTTOM_PADS'), const('ANT_KEEPOUT'), const('TAIL_PAD'), const('PRIORITY'), const('FIXED')
TGAP = const('TOUCH_GAP'); TOUCH_W = float(os.environ.get('TOUCH_W', '7.2'))
TZ = Polygon(island['touch_zone']); FEED_Y, FEED_XD = ENV['FEED_Y'], ENV['FEED_XD']
cy = json.load(open(os.path.join(HERE, 'courtyards.json')))
HAND = next(eval(compile(ast.Expression(n.value), 'HAND', 'eval')) for n in ast.parse(open(os.path.join(HERE, 'gen_sch.py')).read()).body
            if isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '') == 'HAND')   # hand-soldered: either side
EDGE, GAP = 0.25, float(os.environ.get("GAP", "0.05"))   # GAP: courtyard-to-courtyard spacing (routing room)
mp = island['motor_pocket']
bw, bl = island['battery']; bat = box(BC_X - bw / 2, -bl / 2, BC_X + bw / 2, bl / 2)   # battery pocket (301012 + 0.3 clearance)
regions = {'top': Polygon(island['board']).buffer(-EDGE),
           'bottom': Polygon(island['ledge']).difference(bat.buffer(0.05)).difference(box(mp[0] - 0.2, mp[2] - 0.2, mp[1] + 0.2, mp[3] + 0.2)).buffer(-0.05)}
def bottom_h(x): return 3.0                                        # >= 3.1 mm under the board everywhere (A)

ant = box(AK[0], AK[2], AK[1], AK[3])

def shape(ref, x, y, rot):
    x0, y0, x1, y1, h = cy[ref]
    hx, hy = max(abs(x0), abs(x1)), max(abs(y0), abs(y1))      # symmetric box: safe for any flip / rotation
    if rot % 180: hx, hy = hy, hx
    return box(x - hx, y - hy, x + hx, y + hy)

obst = {'top': [], 'bottom': []}
for ref, (x, y, d) in PADS.items():
    obst['bottom'].append((box(x - TAIL[0] / 2, y - TAIL[1] / 2, x + TAIL[0] / 2, y + TAIL[1] / 2) if d is None
                           else Point(x, y).buffer(d / 2, 32)).buffer(0.15))
placed = {}
for ref in FIXED:
    x, y, r, side = PLACE[ref]; placed[ref] = [x, y, r, side]; obst[side].append(shape(ref, x, y, r).buffer(GAP))
for side in ('top', 'bottom'):                                      # keep-out on both sides (no parts but AE1/L3)
    obst[side].append(ant)
# touch pads (upper half of the lens) stay clear; RF feed corridor (pin 1 -> FEED_Y -> FEED_XD -> antenna) clear on top
obst['top'].append(TZ.buffer(0.2))
from shapely.geometry import LineString
u1x, u1y = PLACE['U1'][0], PLACE['U1'][1]
feed = LineString([(u1x + 1.75, u1y + 2.9), (u1x + 1.75, FEED_Y), (FEED_XD, FEED_Y), (FEED_XD, AK[2] + 1.0)]).buffer(0.35, cap_style=2)
obst['top'].append(feed.difference(shape('L3', *PLACE['L3'][:3]).buffer(0.3)))
# ESP32 fan-out ring: keep 1.6 mm outside the left / right / lower pin rows free on both sides for the
# locked stub + via that gen_pcb.py drops per pin (the top row escapes on F.Cu to the crystal / USB)
ux, uy = PLACE['U1'][0], PLACE['U1'][1]; T0, T1 = 2.85, 4.45
# under the ESP32's exposed pad: nothing on the bottom (room for its ground vias to the In1 plane)
obst['bottom'].append(box(ux - 2.0, uy - 2.0, ux + 2.0, uy + 2.0))
# v1.5 (U1 rot 270): fan-out pins face left (9-16), up (4-8) and right (25-27, lower part)
# the left strip stops just below pin 16's via, leaving the bottom-left corner for the VDD_SPI / pin 17 caps
for bx in (box(ux - T1, uy - 2.2, ux - T0, uy + T0), box(ux - T0, uy + T0, ux + T0, uy + T1)):
    for side in ('top', 'bottom'): obst[side].append(bx)

def legal(ref, s, side):
    if not regions[side].contains(s) or any(s.intersects(o) for o in obst[side]): return False
    if side == 'bottom':
        xn = 0.0 if s.bounds[0] <= 0 <= s.bounds[2] else min(abs(s.bounds[0]), abs(s.bounds[2]))
        if cy[ref][4] > bottom_h(xn if s.bounds[0] > 0 else -xn): return False
    return True

moved, flipped, failed = [], [], []
order = [r for r in PLACE if r not in FIXED]
order.sort(key=lambda r: (r in HAND, PRIORITY.index(r) if r in PRIORITY else 99, -(cy[r][2] - cy[r][0]) * (cy[r][3] - cy[r][1])))   # JLC (top-only) parts first, then priority, then big parts
for ref in order:
    x, y, r, side = PLACE[ref]
    best = None
    for sd in ((side, 'bottom' if side == 'top' else 'top') if ref in HAND else ('top',)):   # JLC assembles the top only
        for rad in [i * 0.1 for i in range(0, 201)]:
            n = max(1, int(2 * math.pi * rad / 0.1))
            for rr in (r, (r + 90) % 360):
                for k in range(n):
                    a = 2 * math.pi * k / n
                    px, py = round(x + rad * math.cos(a), 2), round(y + rad * math.sin(a), 2)
                    if legal(ref, shape(ref, px, py, rr), sd):
                        best = [px, py, rr, sd, rad]; break
                if best: break
            if best: break
        if best: break
    if not best: failed.append(ref); continue
    placed[ref] = best[:4]; obst[best[3]].append(shape(ref, *best[:3]).buffer(GAP))
    if best[3] != side: flipped.append(ref)
    elif best[4] > 0.05: moved.append((ref, round(best[4], 1)))
import math as _m
touch = {}
for ref, sd in (('TP_TL', 0),):                 # one touch pad over the whole touch zone (swipe dropped)
    # one pad, 7.2 mm wide in the middle of the touch zone (~25 mm2): the 2 mm strips either side stay free on
    # every layer, so tracks can cross the board past the pad (the full-width pad walled the board in two)
    hr = TZ.intersection(box(BC_X - TOUCH_W / 2, -30, BC_X + TOUCH_W / 2, 30)) if sd == 0 else TZ.intersection(box(-30, -30, BC_X - TGAP / 2, 30) if sd < 0 else box(BC_X + TGAP / 2, -30, 30, 30))
    full = hr.area
    for r2, (x, y, r, sdd) in placed.items():
        if sdd == 'top' and r2 != 'LED1': hr = hr.difference(shape(r2, x, y, r).buffer(0.25))
    hr = max(hr.geoms, key=lambda g: g.area) if hasattr(hr, 'geoms') else hr
    touch[ref] = [list(map(float, c)) for c in hr.simplify(0.02).exterior.coords]
    print('%s touch pad %.1f mm2 (unclipped %.1f)' % (ref, hr.area, full))
placed['_touch'] = touch
# keep-outs follow each pad (+0.35), so the inner layers stay usable between and round the pads
placed['_touch_keep'] = {k: [list(map(float, c)) for c in Polygon(v).buffer(0.35, join_style=2).simplify(0.02).exterior.coords][:-1] for k, v in touch.items()}
json.dump(placed, open(os.path.join(HERE, 'place.json'), 'w'), indent=0)
for side in ('top', 'bottom'):
    used = sum(shape(r, *placed[r][:3]).area for r in placed if not r.startswith('_') and placed[r][3] == side)
    print('%-6s %2d parts, courtyards %.0f mm2 of %.0f mm2 (%.0f%%)' % (side, sum(1 for r in placed if not r.startswith('_') and placed[r][3] == side),
          used, regions[side].area, 100 * used / regions[side].area))
print('moved:', moved); print('flipped side:', flipped); print('NO ROOM:', failed)

import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
fig, ax = plt.subplots(1, 2, figsize=(13, 8))
for a, side in zip(ax, ('top', 'bottom')):
    a.plot(*Polygon(island['board']).exterior.xy, 'k')
    for g in (regions[side].geoms if hasattr(regions[side], 'geoms') else [regions[side]]): a.plot(*g.exterior.xy, 'k:', lw=0.6)
    a.add_patch(plt.Rectangle((AK[0], AK[2]), AK[1] - AK[0], AK[3] - AK[2], color='r', alpha=.1))
    for ref, v in placed.items():
        if ref.startswith('_'): continue
        x, y, r, sd = v
        if sd != side: continue
        s = shape(ref, x, y, r); a.fill(*s.exterior.xy, alpha=.35); a.text(x, y, ref, ha='center', va='center', fontsize=6)
    if side == 'bottom':
        for ref, (x, y, d) in PADS.items():
            a.add_patch(plt.Circle((x, y), (d or 0.8) / 2, color='brown', alpha=.6)); a.text(x, y, ref[3:], fontsize=5, ha='center')
    a.plot(*TZ.exterior.xy, 'c--')
    if side == 'bottom': a.fill(*bat.exterior.xy, color='orange', alpha=.25)
    a.set_title(side + (' (seen from the top, through the board)' if side == 'bottom' else '')); a.set_aspect('equal'); a.grid(alpha=.3)
plt.tight_layout(); plt.savefig(os.path.join(HERE, 'placement.png'), dpi=75)

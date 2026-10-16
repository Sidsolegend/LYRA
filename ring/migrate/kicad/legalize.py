# Legalise the v2 island placement (both sides): each part moves the least distance from its PLACE
# spot (gen_pcb.py) to clear every courtyard, the outline, the antenna keep-out and - on the bottom
# side - the height limit over the finger (bottom_h_by_x from ../out/island.json). A part that has no
# legal spot within 6 mm on its side is tried on the other side. Writes place.json (gen_pcb.py reads it)
# and placement.png. Needs shapely + matplotlib (normal Python, not KiCad's).
import ast, json, math, os
import numpy as np
from shapely.geometry import box, Point, Polygon
HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, 'gen_pcb.py')).read()
island = json.load(open(os.path.join(HERE, '..', 'out', 'island.json')))
def const(name):
    for n in ast.parse(src).body:
        if isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '') == name:
            return eval(compile(ast.Expression(n.value), name, 'eval'), {'ISLAND': island})
    raise KeyError(name)
PLACE, PADS, AK, TAIL, PRIORITY = const('PLACE'), const('BOTTOM_PADS'), const('ANT_KEEPOUT'), const('TAIL_PAD'), const('PRIORITY')
cy = json.load(open(os.path.join(HERE, 'courtyards.json')))
EDGE, GAP = 0.25, 0.05
regions = {'top': Polygon(island['island']).buffer(-EDGE), 'bottom': Polygon(island['island_bottom_usable']).buffer(-0.05)}
hx_tab = np.array(island['bottom_h_by_x'])
def bottom_h(x): return float(np.interp(x, hx_tab[:, 0], hx_tab[:, 1]))
FIXED = {'AE1', 'L3', 'U1', 'Y1', 'P1', 'P2', 'P3', 'P4'}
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
# ESP32 fan-out ring: keep 1.6 mm outside the left / right / lower pin rows free on both sides for the
# locked stub + via that gen_pcb.py drops per pin (the top row escapes on F.Cu to the crystal / USB)
ux, uy = PLACE['U1'][0], PLACE['U1'][1]; T0, T1 = 2.85, 4.45
for bx in (box(ux - T1, uy - T0, ux - T0, uy + T0), box(ux + T0, uy - T0, ux + T1, uy + T0), box(ux - T0, uy - T1, ux + T0, uy - T0)):
    for side in ('top', 'bottom'): obst[side].append(bx)

def legal(ref, s, side):
    if not regions[side].contains(s) or any(s.intersects(o) for o in obst[side]): return False
    if side == 'bottom':
        xn = 0.0 if s.bounds[0] <= 0 <= s.bounds[2] else min(abs(s.bounds[0]), abs(s.bounds[2]))
        if cy[ref][4] > bottom_h(xn if s.bounds[0] > 0 else -xn): return False
    return True

moved, flipped, failed = [], [], []
order = [r for r in PLACE if r not in FIXED]
order.sort(key=lambda r: (PRIORITY.index(r) if r in PRIORITY else 99, -(cy[r][2] - cy[r][0]) * (cy[r][3] - cy[r][1])))   # priority, then big parts
for ref in order:
    x, y, r, side = PLACE[ref]
    best = None
    for sd in (side, 'bottom' if side == 'top' else 'top'):
        for rad in [i * 0.1 for i in range(0, 61 if sd == side else 121)]:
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
json.dump(placed, open(os.path.join(HERE, 'place.json'), 'w'), indent=0)
for side in ('top', 'bottom'):
    used = sum(shape(r, *placed[r][:3]).area for r in placed if placed[r][3] == side)
    print('%-6s %2d parts, courtyards %.0f mm2 of %.0f mm2 (%.0f%%)' % (side, sum(1 for r in placed if placed[r][3] == side),
          used, regions[side].area, 100 * used / regions[side].area))
print('moved:', moved); print('flipped side:', flipped); print('NO ROOM:', failed)

import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
fig, ax = plt.subplots(1, 2, figsize=(13, 8))
for a, side in zip(ax, ('top', 'bottom')):
    a.plot(*Polygon(island['island']).exterior.xy, 'k'); a.plot(*regions[side].exterior.xy, 'k:', lw=0.6)
    a.add_patch(plt.Rectangle((AK[0], AK[2]), AK[1] - AK[0], AK[3] - AK[2], color='r', alpha=.1))
    for ref, (x, y, r, sd) in placed.items():
        if sd != side: continue
        s = shape(ref, x, y, r); a.fill(*s.exterior.xy, alpha=.35); a.text(x, y, ref, ha='center', va='center', fontsize=6)
    if side == 'bottom':
        for ref, (x, y, d) in PADS.items():
            a.add_patch(plt.Circle((x, y), (d or 0.8) / 2, color='brown', alpha=.6)); a.text(x, y, ref[3:], fontsize=5, ha='center')
    a.add_patch(plt.Circle((0, 0), island['disc_r'], fill=False, ls='--', color='c'))
    a.set_title(side + (' (seen from the top, through the board)' if side == 'bottom' else '')); a.set_aspect('equal'); a.grid(alpha=.3)
plt.tight_layout(); plt.savefig(os.path.join(HERE, 'placement.png'), dpi=75)

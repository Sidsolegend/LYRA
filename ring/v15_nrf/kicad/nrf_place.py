"""Place the nRF section (normal Python + shapely): U1 and the RF chain at hand-picked spots, every other new part on
the nearest legal spot to the pin(s) it serves (courtyards inside the outline, no overlap with what stays).
   python3 nrf_place.py obst.json place.json"""
import json, sys, math, itertools
from shapely.geometry import box, Polygon, Point
d = json.load(open(sys.argv[1]))
outline = Polygon(d['outline']).buffer(-0.05)
ANT = box(105.55, 105.4, 109.9, 109.7)
fixed = [box(*f[1:]) for f in d['fixed']]
UX, UY = 97.4, 105.8
place = {'U1': (UX, UY, 0),
         # RF chain on the ANT pin's line (y = UY - 0.2): 1.0 pF shunt at the pin, 4.7 nH, 1.2 pF shunt, 9.1 nH down to the antenna
         'Y1': (103.3, 102.7, 0), 'C19': (102.0, 104.55, 0), 'C12': (104.15, 104.56, 0), 'C13': (105.4, 102.4, 90),
         'C22': (UX + 4.2, UY + 0.28, 270), 'L4': (UX + 5.7, UY - 0.2, 0), 'C23': (UX + 7.2, UY + 0.28, 270), 'L3': (UX + 8.25, UY + 0.1, 270)}
def rot(x, y, r):
    a = math.radians(r); c, s = round(math.cos(a)), round(math.sin(a))
    return x * c + y * s, -x * s + y * c          # KiCad: +r is CCW on screen (y down)
def geom(ref, x, y, r):
    x0, y0, x1, y1 = d['new'][ref]['crt']
    cs = [rot(px, py, r) for px, py in ((x0, y0), (x1, y1))]
    xs, ys = sorted([cs[0][0], cs[1][0]]), sorted([cs[0][1], cs[1][1]])
    return box(x + xs[0], y + ys[0], x + xs[1], y + ys[1])
def pads(ref, x, y, r):
    return {p[0]: (x + rot(p[1], p[2], r)[0], y + rot(p[1], p[2], r)[1], p[3]) for p in d['new'][ref]['pads']}
placed = {k: geom(k, *v) for k, v in place.items()}
for k, v in place.items():
    for o in fixed:
        if placed[k].intersection(o).area > 1e-6: print('WARN hand spot overlaps a kept part:', k)
for a, b in itertools.combinations(placed, 2):
    if placed[a].intersection(placed[b]).area > 1e-6: print('WARN overlap', a, b)
def padpos(ref, num):
    x, y, r = place[ref]; return pads(ref, x, y, r)[num][:2]
# (ref, [(my pad, (target ref, target pad)) ...]) in placement order
ORDER = [
    ('L1', [('1', ('U1', '47'))]),
    ('L2', [('2', ('U1', '46')), ('1', ('L1', '2'))]),
    ('C20', [('1', ('U1', '46'))]),
    ('C21', [('1', ('U1', '46'))]),
    ('C18', [('1', ('U1', '1'))]),
    ('C5', [('1', ('U1', '48'))]),
    ('C4', [('1', ('U1', '37'))]),
    ('C2', [('1', ('U1', '12'))]),
    ('C3', [('1', ('U1', '25'))]),
]
for ref, links in ORDER:
    tx = [padpos(t[0], t[1]) for _, t in links]
    cx = sum(p[0] for p in tx) / len(tx); cy = sum(p[1] for p in tx) / len(tx)
    best = None
    for r in (0, 90, 180, 270):
        for i in range(-120, 121):
            for j in range(-120, 121):
                x, y = cx + i * 0.05, cy + j * 0.05
                g = geom(ref, x, y, r)
                if not outline.contains(g) or g.intersects(ANT): continue
                if any(g.intersection(o).area > 1e-6 for o in fixed) or any(g.intersection(o).area > 1e-6 for o in placed.values()): continue
                pp = pads(ref, x, y, r)
                cost = sum(math.dist(pp[m][:2], padpos(*t)) for m, t in links)
                if best is None or cost < best[0]: best = (cost, x, y, r)
    if not best: print('NO SPOT for', ref); continue
    place[ref] = (round(best[1], 3), round(best[2], 3), best[3]); placed[ref] = geom(ref, *place[ref])
    print(f'{ref}: {place[ref]}  link length {best[0]:.2f} mm')
json.dump(place, open(sys.argv[2], 'w'), indent=1)

# Legalise placement: keep each part as close as possible to its intended spot (PLACE in
# gen_pcb.py) while staying inside the allowed top-side area and clear of every other
# courtyard. Writes place.json, which gen_pcb.py uses when present.
# Needs shapely (normal Python, not KiCad's).
import ast, json, math, os
from shapely.geometry import box, Point, Polygon
from shapely.affinity import rotate, translate
from shapely.ops import unary_union
HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, 'gen_pcb.py')).read()
def const(name):
    for n in ast.parse(src).body:
        if not isinstance(n, ast.Assign): continue
        t = n.targets[0]
        if getattr(t, 'id', '') == name: return ast.literal_eval(n.value)
        if isinstance(t, ast.Tuple):
            names = [e.id for e in t.elts]
            if name in names: return ast.literal_eval(n.value)[names.index(name)]
    raise KeyError(name)
PLACE = const('PLACE'); W, H = const('W'), const('H'); NOTCHES = const('NOTCHES'); NR = const('NOTCH_R')
DIFF = const('DIFFUSER_R'); AK = const('ANT_KEEPOUT'); TALL = const('TALL_R'); WING = const('WING')
cy = json.load(open(os.path.join(HERE, 'courtyards.json')))
EDGE, GAP = 0.3, 0.10          # 0.15 mm between courtyards = routing channels
board = box(-W / 2 + EDGE, -H / 2 + EDGE, W / 2 - EDGE, H / 2 - EDGE).union(box(-WING[0] + EDGE, WING[1] + EDGE, WING[0] - EDGE, H / 2 - EDGE))
for x, y in NOTCHES: board = board.difference(Point(x, y).buffer(NR + EDGE, 64))
blocked = [Point(0, 0).buffer(DIFF, 64), box(AK[0], AK[2], AK[1], AK[3])]
# escape channels: keep parts away from the ESP32's signal sides so the router can fan out
U1X, U1Y = PLACE['U1'][0], PLACE['U1'][1]
blocked.append(box(U1X - 2.85 - 1.8, U1Y - 3.4, U1X - 2.85, U1Y + 3.0))   # left side: 8 GPIOs
blocked.append(box(U1X - 3.0, U1Y - 2.85 - 1.0, U1X + 3.0, U1Y - 2.85))   # bottom side: 3V3 / VDD_SPI
blocked.append(box(U1X + 2.85, U1Y - 1.2, U1X + 2.85 + 1.6, U1Y + 3.0))   # right side: USB / XTAL (fan-out vias)
FIXED = {'U1', 'AE1', 'LED1', 'L3'}          # placed by hand: RF chain + diffuser centre
def shape(ref, x, y, rot):
    x0, y0, x1, y1 = cy[ref]
    return translate(rotate(box(x0, y0, x1, y1), rot, origin=(0, 0)), x, y)
placed = {}
obst = list(blocked)
for ref in FIXED:
    x, y, r = PLACE[ref]; placed[ref] = (x, y, r)
    if ref != 'LED1': obst.append(shape(ref, x, y, r).buffer(GAP))
# order: parts nearest the RF/crystal first, then the rest by original listing order
order = [r for r in PLACE if PLACE[r] and r not in FIXED]
TALL_PARTS = {'C8', 'C9'}               # 0805 22 uF = 1.25 mm; everything else <= 1.1 mm
tall_zone = Point(0, 0).buffer(TALL, 64)
def legal(s, ref=''):
    if ref in TALL_PARTS and s.intersects(tall_zone): return False
    return board.contains(s) and not any(s.intersects(o) for o in obst)
moved = []
for ref in order:
    x, y, r = PLACE[ref]
    best = None
    for rr in (r, (r + 90) % 360):
        for rad in [i * 0.1 for i in range(0, 140)]:
            n = max(1, int(2 * math.pi * rad / 0.1))
            for k in range(n):
                a = 2 * math.pi * k / n
                px, py = round(x + rad * math.cos(a), 2), round(y + rad * math.sin(a), 2)
                s = shape(ref, px, py, rr)
                if legal(s, ref):
                    best = (px, py, rr, rad + (0.3 if rr != r else 0)); break
            if best: break
        if best and best[2] == r: break
    if not best: raise SystemExit(f'no legal spot for {ref}')
    placed[ref] = best[:3]; obst.append(shape(ref, *best[:3]).buffer(GAP))
    if best[3] > 0.05: moved.append((ref, round(best[3], 1)))
json.dump(placed, open(os.path.join(HERE, 'place.json'), 'w'), indent=0)
used = unary_union([shape(r, *placed[r]) for r in placed]).area
print('legal placement for %d parts; moved: %s' % (len(placed), moved))
print('top area used by courtyards %.0f mm2 of %.0f mm2 allowed' % (used, board.difference(unary_union(blocked)).area))

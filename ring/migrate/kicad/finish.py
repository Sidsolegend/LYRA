# Finish the routing Freerouting leaves behind. Run with KiCad's Python after route.py + a DRC
# report (drc.rpt):  .../python3 finish.py
# For each unconnected pair in drc.rpt: GND -> drop a via to the In1 GND plane next to the
# fragment; other nets -> A* on a 0.05 mm grid over F.Cu / In2.Cu / B.Cu (vias between them),
# keeping clearance from every other net's copper. Adds tracks/vias and saves the board.
# KiCad's DRC stays the referee: re-run it afterwards.
import os, re, sys, heapq, math
HERE = os.path.dirname(os.path.abspath(__file__))
import pcbnew
MM, TO = pcbnew.FromMM, pcbnew.ToMM
PCB = os.path.join(HERE, 'lyra_ring.kicad_pcb')
G = 0.05                                    # grid (mm)
CLR = 0.155                                 # clearance used here (board rule 0.13; margin for grid
                                            # diagonals and track-to-via-HOLE 0.25 rule)
TW = {'Power': 0.25}                        # track width per netclass, default below
TW_DEF = 0.13
VIA_D, VIA_H = 0.5, 0.3
LAYERS = [pcbnew.F_Cu, pcbnew.In2_Cu, pcbnew.B_Cu]
POWER = {'VBAT', '3V3', 'VCHG', 'CHG_IN', 'VDD3P3', 'MOTOR_N'}

board = pcbnew.LoadBoard(PCB)
bb = board.GetBoardEdgesBoundingBox()
X0, Y0 = TO(bb.GetLeft()), TO(bb.GetTop())
NX, NY = int(TO(bb.GetWidth()) / G) + 2, int(TO(bb.GetHeight()) / G) + 2
edge = board.GetBoardEdgesBoundingBox()
outline = pcbnew.SHAPE_POLY_SET(); board.GetBoardPolygonOutlines(outline, False)

def cell(x, y): return int(round((x - X0) / G)), int(round((y - Y0) / G))
def pos(i, j): return X0 + i * G, Y0 + j * G

def inside_board(x, y, margin):
    p = pcbnew.VECTOR2I(MM(x), MM(y))
    if not outline.Contains(p): return False
    # distance to the outline edge >= margin
    return outline.SquaredDistance(p) >= MM(margin) ** 2 if hasattr(outline, 'SquaredDistance') else True

copper = []                                 # (net, layer, shape, bbox)
def collect():
    copper.clear()
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            for L in LAYERS + [pcbnew.In1_Cu]:
                if pad.IsOnLayer(L):
                    copper.append((pad.GetNetname(), L, pad.GetEffectiveShape(L), pad.GetBoundingBox()))
    for t in board.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T:
            for L in LAYERS + [pcbnew.In1_Cu]:
                copper.append((t.GetNetname(), L, t.GetEffectiveShape(L), t.GetBoundingBox()))
        else:
            copper.append((t.GetNetname(), t.GetLayer(), t.GetEffectiveShape(t.GetLayer()), t.GetBoundingBox()))
collect()
keepouts = [z for z in board.Zones() if z.GetIsRuleArea()]

_edge_cache = {}
def edge_mask(half):
    # cells within (0.33 mm + half) of the outside of the board, computed once per width
    if half in _edge_cache: return _edge_cache[half]
    outside = bytearray(NX * NY)
    for j in range(NY):
        for i in range(NX):
            x, y = pos(i, j)
            if not outline.Contains(pcbnew.VECTOR2I(MM(x), MM(y))): outside[j * NX + i] = 1
    m = int(math.ceil((0.33 + half) / G)); eg = bytearray(outside)
    disk = [(di, dj) for dj in range(-m, m + 1) for di in range(-m, m + 1) if di * di + dj * dj <= m * m]
    for k in range(NX * NY):
        if not outside[k]: continue
        i, j = k % NX, k // NX
        # only cells bordering the inside matter
        if all(outside[(j + dj) * NX + i + di] for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)) if 0 <= i + di < NX and 0 <= j + dj < NY): continue
        for di, dj in disk:
            ii, jj = i + di, j + dj
            if 0 <= ii < NX and 0 <= jj < NY: eg[jj * NX + ii] = 1
    _edge_cache[half] = eg; return eg

def blocked_grid(net, L, half, block_own_vias=False):
    """cells on layer L where a track/via of half-width `half` (mm) for `net` would violate clearance"""
    g = bytearray(NX * NY)
    r = half + CLR
    for n, lay, shp, b in copper:
        if lay != L or (n == net and not (block_own_vias and b.GetWidth() <= MM(0.6) and b.GetHeight() <= MM(0.6))): continue
        i0, j0 = cell(TO(b.GetLeft()) - r, TO(b.GetTop()) - r)
        i1, j1 = cell(TO(b.GetRight()) + r, TO(b.GetBottom()) + r)
        rr = MM(r)
        for j in range(max(j0, 0), min(j1 + 1, NY)):
            for i in range(max(i0, 0), min(i1 + 1, NX)):
                if g[j * NX + i]: continue
                x, y = pos(i, j)
                if shp.Collide(pcbnew.VECTOR2I(MM(x), MM(y)), rr): g[j * NX + i] = 1
    eg = bytearray(a | b for a, b in zip(g, edge_mask(half)))
    for z in keepouts:                       # antenna / no-track rule areas
        if not z.GetDoNotAllowTracks() or not z.IsOnLayer(L): continue
        zb = z.GetBoundingBox()
        i0, j0 = cell(TO(zb.GetLeft()), TO(zb.GetTop())); i1, j1 = cell(TO(zb.GetRight()), TO(zb.GetBottom()))
        for j in range(max(j0, 0), min(j1 + 1, NY)):
            for i in range(max(i0, 0), min(i1 + 1, NX)):
                x, y = pos(i, j)
                if z.Outline().Contains(pcbnew.VECTOR2I(MM(x), MM(y))): eg[j * NX + i] = 1
    return eg

def parse_pairs():
    txt = open(os.path.join(HERE, 'drc.rpt')).read()
    pairs = []
    for blk in re.findall(r'\[unconnected_items\][^\n]*\n(?:.*\n){1}((?:\s+@.*\n){2})', txt):
        items = []
        for line in blk.strip().splitlines():
            m = re.match(r'\s*@\(([\d.]+) mm, ([\d.]+) mm\): (.*)', line)
            x, y, desc = float(m.group(1)), float(m.group(2)), m.group(3)
            net = re.search(r'\[([^\]]+)\]', desc).group(1)
            lay = pcbnew.F_Cu if ' on F.Cu' in desc and 'B.Cu' not in desc else (pcbnew.B_Cu if desc.rstrip().endswith('B.Cu') else (pcbnew.In2_Cu if 'In2' in desc else pcbnew.F_Cu))
            items.append((x, y, lay, desc))
        pairs.append((net, items))
    return pairs

def add_track(net, L, pts, w):
    ni = board.FindNet(net)
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(board); t.SetStart(pcbnew.VECTOR2I(MM(x1), MM(y1))); t.SetEnd(pcbnew.VECTOR2I(MM(x2), MM(y2)))
        t.SetWidth(MM(w)); t.SetLayer(L); t.SetNet(ni); board.Add(t)

def add_via(net, x, y):
    v = pcbnew.PCB_VIA(board); v.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y))); v.SetWidth(MM(VIA_D)); v.SetDrill(MM(VIA_H))
    v.SetNet(board.FindNet(net)); board.Add(v)

def simplify(cells):
    if len(cells) < 3: return cells
    out = [cells[0]]
    for a, b, c in zip(cells, cells[1:], cells[2:]):
        if (b[0] - a[0], b[1] - a[1]) != (c[0] - b[0], c[1] - b[1]): out.append(b)
    out.append(cells[-1]); return out

def route(net, a, b):
    w = TW.get('Power' if net in POWER else '', TW_DEF)
    trk = {L: blocked_grid(net, L, w / 2) for L in LAYERS}
    via = [max(trk[L][k] for L in LAYERS) for k in range(NX * NY)]
    vb = {L: blocked_grid(net, L, VIA_D / 2 + 0.1, True) for L in LAYERS}
    vok = [not any(vb[L][k] for L in LAYERS) for k in range(NX * NY)]
    li = {L: n for n, L in enumerate(LAYERS)}
    (ax, ay, aL, _), (bx, by, bL, _) = a, b
    s = (*cell(ax, ay), li.get(aL, 0)); goal = (*cell(bx, by), li.get(bL, 0))
    # start/goal sit inside same-net copper: free them
    for (i, j, l) in (s, goal):
        for dj in range(-3, 4):
            for di in range(-3, 4):
                k = (j + dj) * NX + i + di
                if 0 <= k < NX * NY: trk[LAYERS[l]][k] = 0
    h = lambda c: math.hypot(c[0] - goal[0], c[1] - goal[1]) + 6 * abs(c[2] - goal[2])
    openq = [(h(s), 0, s)]; came = {s: None}; cost = {s: 0}
    D8 = [(1, 0, 1), (-1, 0, 1), (0, 1, 1), (0, -1, 1), (1, 1, 1.414), (1, -1, 1.414), (-1, 1, 1.414), (-1, -1, 1.414)]
    n = 0
    while openq:
        _, c, cur = heapq.heappop(openq); n += 1
        if cur[:2] == goal[:2] and cur[2] == goal[2]: break
        if n > 400000: return False
        i, j, l = cur
        steps = [(i + di, j + dj, l, dc) for di, dj, dc in D8]
        if vok[j * NX + i]:
            steps += [(i, j, l2, 8.0) for l2 in range(len(LAYERS)) if l2 != l]
        for ni, nj, nl, dc in steps:
            if not (0 <= ni < NX and 0 <= nj < NY): continue
            if trk[LAYERS[nl]][nj * NX + ni]: continue
            nc = cost[cur] + dc + (0.3 if nl == 1 else 0)
            nxt = (ni, nj, nl)
            if nc < cost.get(nxt, 1e18):
                cost[nxt] = nc; came[nxt] = cur; heapq.heappush(openq, (nc + h(nxt), nc, nxt))
    else:
        return False
    path = []; c = cur
    while c: path.append(c); c = came[c]
    path.reverse()
    # split into per-layer runs, vias at layer changes
    run = [path[0]]
    for p in path[1:]:
        if p[2] != run[-1][2]:
            add_track(net, LAYERS[run[-1][2]], [pos(q[0], q[1]) for q in simplify(run)], w)
            add_via(net, *pos(p[0], p[1])); run = [p]
        else: run.append(p)
    add_track(net, LAYERS[run[-1][2]], [pos(q[0], q[1]) for q in simplify(run)], w)
    return True

def on_plane(x, y):
    """GND vias only help where the In1 GND plane really has copper (not in the touch / antenna cut-outs)"""
    for z in board.Zones():
        if z.GetZoneName() == 'PLANE_GND':
            f = z.GetFilledPolysList(pcbnew.In1_Cu)
            return f.Contains(pcbnew.VECTOR2I(MM(x), MM(y)), -1, MM(0.3))
    return True

def gnd_via(item):
    """GND fragment: nearest legal via spot (all copper layers clear of other nets), short track to it"""
    x, y, L, _ = item
    vb = {Lx: blocked_grid('GND', Lx, VIA_D / 2 + 0.1, True) for Lx in LAYERS}
    tb = blocked_grid('GND', L if L in LAYERS else pcbnew.F_Cu, TW_DEF / 2)
    i0, j0 = cell(x, y)
    best = None
    for r in range(0, 40):
        for dj in range(-r, r + 1):
            for di in range(-r, r + 1):
                if max(abs(di), abs(dj)) != r: continue
                i, j = i0 + di, j0 + dj
                if not (0 <= i < NX and 0 <= j < NY): continue
                k = j * NX + i
                if all(not vb[Lx][k] for Lx in LAYERS) and on_plane(*pos(i, j)):
                    # straight track from fragment to via must be clear too
                    ns = max(2, 2 * r)
                    ok = all(not tb[(j0 + round(dj * t / ns)) * NX + i0 + round(di * t / ns)] for t in range(0, ns + 1)) if r > 0 else True
                    if ok: best = (i, j); break
            if best: break
        if best: break
    if not best: return False
    vx, vy = pos(*best)
    if best != (i0, j0): add_track('GND', L if L in LAYERS else pcbnew.F_Cu, [(x, y), (vx, vy)], TW_DEF)
    add_via('GND', vx, vy)
    return True

done = fail = 0
for net, items in parse_pairs():
    if any('Zone' in d for *_, d in items):
        # pour fragment pairs: drop a via on the non-zone item, if any
        items = [it for it in items if 'Zone' not in it[3]]
        if not items: continue
    if net == 'GND':
        ok = all(gnd_via(it) for it in items[:1])
    else:
        if len(items) < 2: continue
        ok = route(net, items[0], items[1])
    collect()
    print(('OK  ' if ok else 'FAIL'), net, ' | '.join(d[3][:50] for d in items))
    done += ok; fail += (not ok)
pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(PCB, board)
print('finished', done, 'failed', fail)

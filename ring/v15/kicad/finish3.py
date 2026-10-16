# Second-stage finisher: closes the connections finish.py can't. Run with KiCad's Python:
#   .../python3 finish2.py board.kicad_pcb drc.json
# (drc.json from: kicad-cli pcb drc --format json). For every unconnected pair it groups the
# net's copper into connected pieces (pads, tracks, vias and zone fills, by real overlap), then
# runs A* from ANY cell of one piece to ANY cell of another, over F.Cu / In2.Cu / B.Cu with vias.
# Starting/ending anywhere on a piece (not at one fixed point) is what finds the routes the
# point-to-point finisher misses. Zone fills of other nets are not obstacles: they re-pour.
# KiCad's DRC stays the referee: re-run it afterwards.
import sys, json, heapq, math, os
import pcbnew
MM, TO = pcbnew.FromMM, pcbnew.ToMM
PCB, DRC = (sys.argv[1], sys.argv[2]) if __name__ == '__main__' else (os.environ['RR_PCB'], None)
G = float(os.environ.get('GRID', 0.05))
CLR = float(sys.argv[3]) if __name__ == '__main__' and len(sys.argv) > 3 else float(os.environ.get('CLR', 0.104))   # board rule 0.13 + grid margin
import os
TW_POWER, TW_DEF = float(os.environ.get('TW_POWER', 0.25)), float(os.environ.get('TW_DEF', 0.13))
POWER = {'VBAT', '3V3', 'VCHG', 'CHG_IN', 'VDD3P3', 'MOTOR_N'}
VIA_D, VIA_H = float(os.environ.get('VIA_D', 0.5)), float(os.environ.get('VIA_H', 0.3))   # v2: 0.45 / 0.2
HOLE_CLR = float(os.environ.get('HOLE_CLR', 0.25))   # via hole to other copper
LAYERS = [pcbnew.F_Cu, pcbnew.In2_Cu, pcbnew.B_Cu]
import os as _os
ROUTE_LAYERS = {'F': [0], 'FB': [0, 2]}.get(_os.environ.get('ONLY_LAYERS', ''), [0, 1, 2])   # indices into LAYERS
ALL_CU = LAYERS + [pcbnew.In1_Cu]

board = pcbnew.LoadBoard(PCB)
pcbnew.ZONE_FILLER(board).Fill(board.Zones())
outline = pcbnew.SHAPE_POLY_SET(); board.GetBoardPolygonOutlines(outline, False)
bb = board.GetBoardEdgesBoundingBox()
X0, Y0 = TO(bb.GetLeft()), TO(bb.GetTop())
NX, NY = int(TO(bb.GetWidth()) / G) + 2, int(TO(bb.GetHeight()) / G) + 2
def cell(x, y): return int(round((x - X0) / G)), int(round((y - Y0) / G))
def pos(i, j): return X0 + i * G, Y0 + j * G
def V(x, y): return pcbnew.VECTOR2I(MM(x), MM(y))

def copper_items():
    """(item, net, layer, shape) for every pad / track / via copper shape"""
    out = []
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            for L in ALL_CU:
                if pad.IsOnLayer(L) and pad.FlashLayer(L): out.append((pad, pad.GetNetname(), L, pad.GetEffectiveShape(L)))
    for t in board.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T:
            for L in ALL_CU: out.append((t, t.GetNetname(), L, t.GetEffectiveShape(L)))
        else:
            out.append((t, t.GetNetname(), t.GetLayer(), t.GetEffectiveShape(t.GetLayer())))
    return out

def fills(net):
    """(layer, SHAPE_POLY_SET) of every filled zone of this net"""
    out = []
    for z in board.Zones():
        if z.GetIsRuleArea() or z.GetNetname() != net: continue
        for L in z.GetLayerSet().Seq():
            if L in ALL_CU: out.append((L, z.GetFilledPolysList(L)))
    return out

edge_cache = {}
def edge_blocked(half):
    if half in edge_cache: return edge_cache[half]
    m = MM(float(os.environ.get('EDGE', 0.33)) + half)
    g = bytearray(NX * NY)
    for j in range(NY):
        for i in range(NX):
            p = V(*pos(i, j))
            if not outline.Contains(p) or outline.Outline(0).SquaredDistance(p, True) < m * m: g[j * NX + i] = 1
    edge_cache[half] = g; return g

keepouts = [z for z in board.Zones() if z.GetIsRuleArea()]
# touch pads: no other signal under them on ANY layer (In1 is cut out there, so a trace on In2/B
# would couple straight into the electrode). Disc = the two half rings + 0.2 mm.
_tp = [None, None]   # v1.5: the TOUCH_NO_* rule areas keep other copper away from the pads
TOUCH_C = ((TO(_tp[0].GetX()) + TO(_tp[1].GetX())) / 2, (TO(_tp[0].GetY()) + TO(_tp[1].GetY())) / 2) if all(_tp) else None
TOUCH_R = max(max(TO(p.GetBoundingBox().GetRight()) - TOUCH_C[0], TOUCH_C[0] - TO(p.GetBoundingBox().GetLeft())) for f in _tp for p in f.Pads()) + 0.2 if TOUCH_C else 0
def blocked(net, L, r_extra, items, for_via=False):
    """cells where copper of half-size r_extra (track half-width or via radius) on layer L would
    break clearance to other nets (and, for vias, to any other via hole / same-net pad)"""
    g = bytearray(edge_blocked(r_extra))
    for it, n, lay, shp in items:
        if lay != L: continue
        if n == net and not for_via: continue
        r = r_extra + (CLR if n != net else 0.05)
        if it.Type() == pcbnew.PCB_VIA_T and n != net:
            r = max(r, r_extra + VIA_H / 2 + HOLE_CLR)          # copper to another net's via HOLE: 0.25 mm
        if for_via and n != net: r = max(r, VIA_H / 2 + HOLE_CLR + 0.02)  # new via's HOLE to other copper
        if for_via and it.Type() == pcbnew.PCB_VIA_T: r = max(r, VIA_D / 2 + HOLE_CLR) if n != net else VIA_D
        if for_via and n == net and it.Type() != pcbnew.PCB_VIA_T:
            # same-net copper: a via may land on tracks and on bare test pads, never inside a part's pad
            if it.Type() != pcbnew.PCB_PAD_T or it.GetParentFootprint().GetReference().startswith(('TP_', 'J1')): continue
            r = max(0.0, r_extra - float(os.environ.get('VIA_PAD_OVERLAP', -0.05)))
        b = it.GetBoundingBox()
        i0, j0 = cell(TO(b.GetLeft()) - r, TO(b.GetTop()) - r); i1, j1 = cell(TO(b.GetRight()) + r, TO(b.GetBottom()) + r)
        rr = MM(r)
        for j in range(max(j0, 0), min(j1 + 1, NY)):
            for i in range(max(i0, 0), min(i1 + 1, NX)):
                k = j * NX + i
                if not g[k] and shp.Collide(V(*pos(i, j)), rr): g[k] = 1
    if TOUCH_C and not net.startswith('TPAD'):
        rr2 = (TOUCH_R + r_extra) ** 2
        i0, j0 = cell(TOUCH_C[0] - TOUCH_R - r_extra, TOUCH_C[1] - TOUCH_R - r_extra)
        i1, j1 = cell(TOUCH_C[0] + TOUCH_R + r_extra, TOUCH_C[1] + TOUCH_R + r_extra)
        for j in range(max(j0, 0), min(j1 + 1, NY)):
            for i in range(max(i0, 0), min(i1 + 1, NX)):
                x, y = pos(i, j)
                if (x - TOUCH_C[0]) ** 2 + (y - TOUCH_C[1]) ** 2 < rr2: g[j * NX + i] = 1
    for z in keepouts:
        if not z.IsOnLayer(L): continue
        if not (z.GetDoNotAllowVias() if for_via else z.GetDoNotAllowTracks()): continue
        zb = z.GetBoundingBox(); poly = z.Outline()
        i0, j0 = cell(TO(zb.GetLeft()) - r_extra, TO(zb.GetTop()) - r_extra); i1, j1 = cell(TO(zb.GetRight()) + r_extra, TO(zb.GetBottom()) + r_extra)
        for j in range(max(j0, 0), min(j1 + 1, NY)):
            for i in range(max(i0, 0), min(i1 + 1, NX)):
                if poly.Contains(V(*pos(i, j)), -1, MM(r_extra)): g[j * NX + i] = 1
    return g

def pieces(net, items):
    """connected pieces of the net: list of sets of indices into `parts`; parts = [(layer, shape|poly, is_fill)]"""
    parts = [(L, shp, False, it) for it, n, L, shp in items if n == net]
    for L, poly in fills(net):
        for k in range(poly.OutlineCount()):
            sp = pcbnew.SHAPE_POLY_SET(); sp.AddOutline(poly.COutline(k))
            for h in range(poly.HoleCount(k)): sp.AddHole(poly.CHole(k, h))
            parts.append((L, sp, True, None))
    par = list(range(len(parts)))
    def find(a):
        while par[a] != a: par[a] = par[par[a]]; a = par[a]
        return a
    # same item on several layers (vias, through pads) is one piece
    byitem = {}
    for k, (L, s, f, it) in enumerate(parts):
        if it is not None: byitem.setdefault(id(it) if False else it.m_Uuid.AsString(), []).append(k)
    for ks in byitem.values():
        for k in ks[1:]: par[find(k)] = find(ks[0])
    def touch(a, b):
        (La, sa, fa, ia), (Lb, sb, fb, ib) = parts[a], parts[b]
        if La != Lb: return False
        if fa and fb: return False
        if fa or fb:
            poly, other = (sa, sb) if fa else (sb, sa)
            o = other.Centre() if hasattr(other, 'Centre') else None
            # an item touches a fill if any of its anchor points is inside the fill
            it = ib if fa else ia
            pts = [it.GetPosition()]
            if it.Type() in (pcbnew.PCB_TRACE_T, pcbnew.PCB_ARC_T): pts = [it.GetStart(), it.GetEnd()]
            return any(poly.Contains(p) for p in pts)
        return sa.Collide(sb, 0)
    for a in range(len(parts)):
        for b in range(a + 1, len(parts)):
            if find(a) != find(b) and touch(a, b): par[find(a)] = find(b)
    groups = {}
    for k in range(len(parts)): groups.setdefault(find(k), []).append(k)
    return parts, list(groups.values())

def cells_of(parts, group, L, margin):
    """grid cells (on layer L) lying inside the piece's copper, at least `margin` inside for fills"""
    out = set()
    for k in group:
        Lk, s, is_fill, it = parts[k]
        if Lk != L: continue
        if is_fill:
            bbx = s.BBox()
            i0, j0 = cell(TO(bbx.GetLeft()), TO(bbx.GetTop())); i1, j1 = cell(TO(bbx.GetRight()), TO(bbx.GetBottom()))
            for j in range(max(j0, 0), min(j1 + 1, NY), 2):
                for i in range(max(i0, 0), min(i1 + 1, NX), 2):
                    p = V(*pos(i, j))
                    if s.Contains(p) and s.Outline(0).SquaredDistance(p, True) >= MM(margin) ** 2 and all(s.Contains(V(pos(i, j)[0] + dx, pos(i, j)[1] + dy)) for dx, dy in ((margin, 0), (-margin, 0), (0, margin), (0, -margin))):
                        out.add((i, j))
        else:
            b = it.GetBoundingBox()
            i0, j0 = cell(TO(b.GetLeft()), TO(b.GetTop())); i1, j1 = cell(TO(b.GetRight()), TO(b.GetBottom()))
            for j in range(max(j0, 0), min(j1 + 1, NY)):
                for i in range(max(i0, 0), min(i1 + 1, NX)):
                    if s.Collide(V(*pos(i, j)), 0): out.add((i, j))
    return out

def add_track(net, L, pts, w):
    ni = board.FindNet(net)
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(board); t.SetStart(V(x1, y1)); t.SetEnd(V(x2, y2))
        t.SetWidth(MM(w)); t.SetLayer(L); t.SetNet(ni); board.Add(t)
def add_via(net, x, y):
    v = pcbnew.PCB_VIA(board); v.SetPosition(V(x, y)); v.SetWidth(MM(VIA_D)); v.SetDrill(MM(VIA_H))
    v.SetNet(board.FindNet(net)); board.Add(v)
def simplify(c):
    if len(c) < 3: return c
    out = [c[0]]
    for a, b, d in zip(c, c[1:], c[2:]):
        if (b[0] - a[0], b[1] - a[1]) != (d[0] - b[0], d[1] - b[1]): out.append(b)
    return out + [c[-1]]

def clear_line(a, b, grid):
    """straight segment a->b (grid cells) only crosses free cells (sampled every quarter cell)"""
    n = int(max(abs(b[0] - a[0]), abs(b[1] - a[1])) * 4) + 1
    for t in range(n + 1):
        i = a[0] + (b[0] - a[0]) * t / n; j = a[1] + (b[1] - a[1]) * t / n
        for ii in (math.floor(i), math.ceil(i)):
            for jj in (math.floor(j), math.ceil(j)):
                if grid[jj * NX + ii]: return False
    return True

def pull(path, trk):
    """string-pulling: per layer run, replace the grid staircase with the fewest straight segments
    that still clear everything (A* on a grid gives 0/45 deg zig-zags)"""
    out = []; k = 0
    while k < len(path):
        l = path[k][2]; run = [path[k]]
        while k + 1 < len(path) and path[k + 1][2] == l: k += 1; run.append(path[k])
        grid = trk[LAYERS[l]]
        res = [run[0]]; a = 0
        while a < len(run) - 1:
            b = len(run) - 1
            while b > a + 1 and not clear_line(run[a], run[b], grid): b -= 1
            res.append(run[b]); a = b
        out.extend(res); k += 1
    return out

def connect(net, w):
    items = copper_items()
    parts, groups = pieces(net, items)
    if len(groups) < 2: print('  already one piece'); return True
    # the smaller pieces are the ones to join: source = smallest, goal = everything else
    groups.sort(key=len)
    src_g, goal_gs = groups[0], [k for g in groups[1:] for k in g]
    trk = {L: blocked(net, L, w / 2, items) for L in LAYERS}
    vb = {L: blocked(net, L, VIA_D / 2, items, True) for L in LAYERS}
    vok = bytearray(1 if not any(vb[L][k] for L in LAYERS) else 0 for k in range(NX * NY))
    src = {L: cells_of(parts, src_g, L, 0.0) for L in LAYERS}
    goal = {L: cells_of(parts, goal_gs, L, w / 2 + 0.05) for L in LAYERS}
    if not any(src.values()) or not any(goal.values()): print('  no cells'); return False
    goal_set = {(i, j, l) for l, L in enumerate(LAYERS) for i, j in goal[L]}
    gl = list(goal_set)
    import random; random.seed(1); sample = random.sample(gl, min(200, len(gl)))
    def h(c): return min(math.hypot(c[0] - g[0], c[1] - g[1]) for g in sample) * 0.9
    openq = []; came = {}; cost = {}
    for l, L in enumerate(LAYERS):
        for i, j in src[L]:
            s = (i, j, l); cost[s] = 0; came[s] = None; heapq.heappush(openq, (h(s), 0, s))
    # free source/goal cells of their own copper (they are inside same-net copper)
    D8 = [(1, 0, 1), (-1, 0, 1), (0, 1, 1), (0, -1, 1), (1, 1, 1.414), (1, -1, 1.414), (-1, 1, 1.414), (-1, -1, 1.414)]
    n = 0; end = None
    while openq:
        f, c, cur = heapq.heappop(openq); n += 1
        if c > cost.get(cur, 1e18): continue
        if cur in goal_set: end = cur; break
        if n > 8_000_000: break
        i, j, l = cur
        steps = [(i + di, j + dj, l, dc) for di, dj, dc in D8]
        if vok[j * NX + i]: steps += [(i, j, l2, 10.0) for l2 in range(len(LAYERS)) if l2 != l]
        for ni, nj, nl, dc in steps:
            if not (0 <= ni < NX and 0 <= nj < NY): continue
            k = nj * NX + ni
            if nl not in ROUTE_LAYERS: continue
            if trk[LAYERS[nl]][k] and (ni, nj, nl) not in goal_set: continue
            nc = c + dc + (0.2 if nl == 1 else 0)
            nxt = (ni, nj, nl)
            if nc < cost.get(nxt, 1e18):
                cost[nxt] = nc; came[nxt] = cur; heapq.heappush(openq, (nc + (h(nxt) if n % 1 == 0 else 0), nc, nxt))
    if not end: print('  no path (expanded %d)' % n); return False
    path = []; c = end
    while c: path.append(c); c = came[c]
    path.reverse()
    path = pull(path, trk)
    run = [path[0]]; nv = 0
    for p in path[1:]:
        if p[2] != run[-1][2]:
            if len(run) > 1: add_track(net, LAYERS[run[-1][2]], [pos(q[0], q[1]) for q in simplify(run)], w)
            add_via(net, *pos(p[0], p[1])); nv += 1; run = [p]
        else: run.append(p)
    if len(run) > 1: add_track(net, LAYERS[run[-1][2]], [pos(q[0], q[1]) for q in simplify(run)], w)
    print('  routed: %d cells, %d vias, %.1f mm (touch keep-out r %.2f)' % (len(path), nv, len(path) * G, TOUCH_R))
    return True

if __name__ == '__main__':
  d = json.load(open(DRC))
  nets = []
  for u in d.get('unconnected_items', []):
      for it in u['items']:
          n = it['description'].split('[')[1].split(']')[0] if '[' in it['description'] else None
          if n and n not in nets: nets.append(n)
  only = sys.argv[4].split(',') if len(sys.argv) > 4 else None
  for net in nets:
      if only and net not in only: continue
      w = TW_POWER if net in POWER else TW_DEF
      print(net)
      ok = connect(net, w)
      pcbnew.ZONE_FILLER(board).Fill(board.Zones())
  pcbnew.SaveBoard(PCB, board)

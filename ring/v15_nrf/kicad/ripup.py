# Rip-up and reroute one net: A* where other nets' (unlocked) tracks/vias are passable at a cost,
# then delete the tracks/vias the new route collides with and reroute those nets with finish3.connect.
#   RR_PCB=in.kicad_pcb KPY ripup.py NET out.kicad_pcb [penalty]
import os, sys, heapq, math, random
NET, OUT = sys.argv[1], sys.argv[2]
PEN = float(sys.argv[3]) if len(sys.argv) > 3 else 4.0
import finish3 as f
import pcbnew
MM, TO = pcbnew.FromMM, pcbnew.ToMM
b = f.board
w = f.TW_POWER if NET in f.POWER else f.TW_DEF

def soft(it, n):
    return n != NET and it.Type() in (pcbnew.PCB_TRACE_T, pcbnew.PCB_ARC_T, pcbnew.PCB_VIA_T) and not it.IsLocked()

items = f.copper_items()
hard_items = [x for x in items if not soft(x[0], x[1])]
parts, groups = f.pieces(NET, items)
if len(groups) < 2: print('already one piece'); pcbnew.SaveBoard(OUT, b); sys.exit(0)
groups.sort(key=len)
src_g, goal_gs = groups[0], [k for g in groups[1:] for k in g]
L3 = f.LAYERS
trkH = {L: f.blocked(NET, L, w / 2, hard_items) for L in L3}
trkA = {L: f.blocked(NET, L, w / 2, items) for L in L3}
vbH = {L: f.blocked(NET, L, f.VIA_D / 2, hard_items, True) for L in L3}
vbA = {L: f.blocked(NET, L, f.VIA_D / 2, items, True) for L in L3}
N = f.NX * f.NY
vokH = bytearray(0 if any(vbH[L][k] for L in L3) else 1 for k in range(N))
vokA = bytearray(0 if any(vbA[L][k] for L in L3) else 1 for k in range(N))
src = {L: f.cells_of(parts, src_g, L, 0.0) for L in L3}
goal = {L: f.cells_of(parts, goal_gs, L, w / 2 + 0.05) for L in L3}
goal_set = {(i, j, l) for l, L in enumerate(L3) for i, j in goal[L]}
if not goal_set or not any(src.values()): print('no cells'); sys.exit(2)
random.seed(1); sample = random.sample(list(goal_set), min(200, len(goal_set)))
def h(c): return min(math.hypot(c[0] - g[0], c[1] - g[1]) for g in sample) * 0.9
D8 = [(1, 0, 1), (-1, 0, 1), (0, 1, 1), (0, -1, 1), (1, 1, 1.414), (1, -1, 1.414), (-1, 1, 1.414), (-1, -1, 1.414)]
openq, came, cost = [], {}, {}
for l, L in enumerate(L3):
    for i, j in src[L]:
        s = (i, j, l); cost[s] = 0; came[s] = None; heapq.heappush(openq, (h(s), 0, s))
end = None; n = 0
while openq:
    _, c, cur = heapq.heappop(openq); n += 1
    if c > cost.get(cur, 1e18): continue
    if cur in goal_set: end = cur; break
    if n > 6_000_000: break
    i, j, l = cur
    k0 = j * f.NX + i
    steps = [(i + di, j + dj, l, dc) for di, dj, dc in D8]
    if vokH[k0]: steps += [(i, j, l2, 10.0 + (0 if vokA[k0] else 40 * PEN)) for l2 in range(3) if l2 != l]
    for ni, nj, nl, dc in steps:
        if not (0 <= ni < f.NX and 0 <= nj < f.NY): continue
        k = nj * f.NX + ni; nxt = (ni, nj, nl); L = L3[nl]
        if nxt not in goal_set:
            if trkH[L][k]: continue
            if trkA[L][k]: dc += PEN
        nc = c + dc + (0.2 if nl == 1 else 0)
        if nc < cost.get(nxt, 1e18):
            cost[nxt] = nc; came[nxt] = cur; heapq.heappush(openq, (nc + h(nxt), nc, nxt))
if not end: print('no path even with rip-up (expanded %d)' % n); sys.exit(3)
path = []; c = end
while c: path.append(c); c = came[c]
path.reverse()
# string-pull against the ALL grid would fail where we cross soft copper; pull against hard grid
path = f.pull(path, trkH)
before = set(t.m_Uuid.AsString() for t in b.GetTracks())
run = [path[0]]
for p in path[1:]:
    if p[2] != run[-1][2]:
        if len(run) > 1: f.add_track(NET, L3[run[-1][2]], [f.pos(q[0], q[1]) for q in f.simplify(run)], w)
        f.add_via(NET, *f.pos(p[0], p[1])); run = [p]
    else: run.append(p)
if len(run) > 1: f.add_track(NET, L3[run[-1][2]], [f.pos(q[0], q[1]) for q in f.simplify(run)], w)
new = [t for t in b.GetTracks() if t.m_Uuid.AsString() not in before]
# find collisions with other nets' tracks/vias
CL = MM(f.CLR)
victims = {}
for t in b.GetTracks():
    if t.m_Uuid.AsString() in before and soft(t, t.GetNetname()):
        for nt in new:
            for L in f.ALL_CU:
                if not (t.IsOnLayer(L) and nt.IsOnLayer(L)): continue
                if t.Type() == pcbnew.PCB_VIA_T and nt.Type() == pcbnew.PCB_VIA_T: cl = MM(f.HOLE_CLR + 0.1)
                elif pcbnew.PCB_VIA_T in (t.Type(), nt.Type()): cl = MM(max(f.CLR, f.HOLE_CLR - f.VIA_H / 2 + 0.0))
                else: cl = CL
                if t.GetEffectiveShape(L).Collide(nt.GetEffectiveShape(L), cl):
                    victims[t.m_Uuid.AsString()] = t; break
            else: continue
            break
ripped = sorted(set(t.GetNetname() for t in victims.values()))
print('routed %s; ripped %d items of %s' % (NET, len(victims), ripped))
for t in victims.values(): b.Remove(t)
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
def prune(net):
    """drop pieces of the net made only of tracks/vias (no pad, no fill): leftovers of the rip-up"""
    while True:
        it = f.copper_items(); ps, gs = f.pieces(net, it); gone = 0
        for g in gs:
            if any(ps[k][2] or ps[k][3].Type() == pcbnew.PCB_PAD_T for k in g): continue
            seen = set()
            for k in g:
                t = ps[k][3]; u = t.m_Uuid.AsString()
                if u not in seen and not t.IsLocked(): seen.add(u); b.Remove(t); gone += 1
        if not gone: return

for rn in ripped + [x for x in (NET, 'GND', '3V3') if x not in ripped]:
    if rn in ripped: prune(rn)
    rw = f.TW_POWER if rn in f.POWER else f.TW_DEF
    for _ in range(4):
        it = f.copper_items(); _, gs = f.pieces(rn, it)
        if len(gs) < 2: break
        print(' reroute', rn);
        if not f.connect(rn, rw): break
        pcbnew.ZONE_FILLER(b).Fill(b.Zones())
pcbnew.SaveBoard(OUT, b)

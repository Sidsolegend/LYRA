# Second stitch pass: for every GND copper group that isn't joined to the main GND net, try via spots
# (board rule clearances: copper 0.104, hole 0.25, edge 0.3) around its pads, nearest first, keeping the
# first via (never in or touching a pad) that joins the group to the In1 plane after a refill. KiCad Python:
#   .../python3 gnd_stitch2.py in.kicad_pcb out.kicad_pcb
import sys, pcbnew
MM, TO = pcbnew.FromMM, pcbnew.ToMM
VIA_D, VIA_H, CLR, HCLR, EDGE = 0.45, 0.3, 0.104, 0.25, 0.3
b = pcbnew.LoadBoard(sys.argv[1]); fill = lambda: pcbnew.ZONE_FILLER(b).Fill(b.Zones())
gnd = b.FindNet('GND'); CU = [pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu]
ol = pcbnew.SHAPE_POLY_SET(); b.GetBoardPolygonOutlines(ol, False)
keep = [z for z in b.Zones() if z.GetIsRuleArea() and z.GetDoNotAllowVias()]
def groups():
    c = b.GetConnectivity(); c.RecalculateRatsnest() if hasattr(c, 'RecalculateRatsnest') else None
    pads = [p for f in b.GetFootprints() for p in f.Pads() if p.GetNetname() == 'GND']
    seen, gs = set(), []
    for p in pads:
        if p.m_Uuid.AsString() in seen: continue
        g = [p] + [x for x in c.GetConnectedItems(p, False)]
        seen |= {x.m_Uuid.AsString() for x in g}; gs.append(g)
    return sorted(gs, key=len, reverse=True)
def obstacles():
    o = []
    for f in b.GetFootprints():
        for p in f.Pads():
            for L in CU:
                if p.IsOnLayer(L) and p.FlashLayer(L): o.append(p.GetEffectiveShape(L) if p.GetNetname() != 'GND' else ('gpad', p.GetEffectiveShape(L)))
            if p.GetDrillSizeX() > 0: o.append(p.GetEffectiveHoleShape())
    for t in b.GetTracks():
        if t.GetNetname() == 'GND':
            if t.Type() == pcbnew.PCB_VIA_T: o.append(('gvia', t.GetPosition()))
            continue
        for L in CU:
            if t.IsOnLayer(L): o.append(t.GetEffectiveShape(L))
    return o
def ok(c, obs):
    if not ol.Contains(c) or ol.Outline(0).SquaredDistance(c, True) < MM(VIA_D / 2 + EDGE) ** 2: return False
    if any(k.Outline().Contains(c) for k in keep): return False
    for s in obs:
        if isinstance(s, tuple) and s[0] == 'gpad':
            if s[1].Collide(c, MM(VIA_D / 2 + 0.1)): return False          # keep vias out of GND pads too (solder wicking)
        elif isinstance(s, tuple):
            if (s[1] - c).EuclideanNorm() < MM(VIA_D + 0.25): return False
        elif s.Collide(c, MM(VIA_D / 2 + CLR)) or s.Collide(c, MM(VIA_H / 2 + HCLR)): return False
    return True
fill(); added = 0; failed = set()
for rnd in range(10):
    gs = [g for g in groups()[1:] if min(x.m_Uuid.AsString() for x in g if x.Type() == pcbnew.PCB_PAD_T) not in failed]
    if not gs: break
    g = gs[0]; pads = [x for x in g if x.Type() == pcbnew.PCB_PAD_T]
    print('group', sorted('%s.%s' % (p.GetParentFootprint().GetReference(), p.GetNumber()) for p in pads))
    obs = obstacles(); cands = []
    for p in pads:
        P = p.GetPosition()
        for i in range(-30, 31):
            for j in range(-30, 31):
                c = pcbnew.VECTOR2I(P.x + MM(0.05 * i), P.y + MM(0.05 * j))
                cands.append(((c - P).EuclideanNorm(), c))
    cands.sort(key=lambda t: t[0]); n0 = len(groups()); done = False; tried = 0
    for d, c in cands:
        if not ok(c, obs): continue
        tried += 1
        v = pcbnew.PCB_VIA(b); v.SetPosition(c); v.SetWidth(MM(VIA_D)); v.SetDrill(MM(VIA_H)); v.SetNet(gnd); b.Add(v); fill()
        if len(groups()) < n0: print('  via at kicad (%.2f, %.2f), %.2f mm from pad' % (TO(c.x), TO(c.y), TO(d))); added += 1; done = True; break
        b.Remove(v); fill()
        if tried > 80: break
    if not done: print('  no spot joins it'); failed.add(min(x.m_Uuid.AsString() for x in pads))
pcbnew.SaveBoard(sys.argv[2], b); print('added', added, '| GND groups left', len(groups()))

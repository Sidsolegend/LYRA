# GND fill islands on F.Cu / B.Cu that touch nothing: drop one via in each (to the In1 GND plane) at a spot that
# clears every other net's copper on all layers (0.1 mm copper, 0.25 mm hole) and no via keep-out. KiCad Python:
#   .../python3 gnd_stitch.py lyra_ring.kicad_pcb
import sys, pcbnew
MM, TO = pcbnew.FromMM, pcbnew.ToMM
PCB = sys.argv[1]; VIA_D, VIA_H = 0.45, 0.3
b = pcbnew.LoadBoard(PCB); pcbnew.ZONE_FILLER(b).Fill(b.Zones())
gnd = b.FindNet('GND')
CU = [pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu]
def others():
    o = []
    for f in b.GetFootprints():
        for p in f.Pads():
            if p.GetNetname() == 'GND': continue
            for L in CU:
                if p.IsOnLayer(L) and p.FlashLayer(L): o.append(p.GetEffectiveShape(L))
    for t in b.GetTracks():
        if t.GetNetname() == 'GND': continue
        for L in CU:
            if t.IsOnLayer(L): o.append(t.GetEffectiveShape(L))
    return o
keep = [z for z in b.Zones() if z.GetIsRuleArea() and z.GetDoNotAllowVias()]
ol = pcbnew.SHAPE_POLY_SET(); b.GetBoardPolygonOutlines(ol, False)
gvias = lambda: [t for t in b.GetTracks() if t.Type() == pcbnew.PCB_VIA_T and t.GetNetname() == 'GND']
gpads = [p for f in b.GetFootprints() for p in f.Pads() if p.GetNetname() == 'GND']
added = 0
for z in [z for z in b.Zones() if not z.GetIsRuleArea() and z.GetNetname() == 'GND' and z.GetFirstLayer() in (pcbnew.F_Cu, pcbnew.B_Cu)]:
    L = z.GetFirstLayer(); polys = z.GetFilledPolysList(L)
    obs = others()
    for i in range(polys.OutlineCount()):
        sp = pcbnew.SHAPE_POLY_SET(); sp.AddOutline(polys.COutline(i))
        for h in range(polys.HoleCount(i)): sp.AddHole(polys.CHole(i, h))
        if any(sp.Contains(v.GetPosition()) for v in gvias()): continue                    # already has a via
        if any(p.IsOnLayer(L) and sp.Contains(p.GetPosition()) for p in gpads if p.GetAttribute() != pcbnew.PAD_ATTRIB_SMD or True) and \
           any(p.IsOnLayer(L) and sp.Contains(p.GetPosition()) and p.GetParentFootprint().GetReference() == 'U1' for p in gpads): continue
        bb = sp.BBox(); best = None
        x = bb.GetLeft()
        while x <= bb.GetRight() and best is None:
            y = bb.GetTop()
            while y <= bb.GetBottom():
                c = pcbnew.VECTOR2I(int(x), int(y))
                if sp.Contains(c) and sp.Outline(0).SquaredDistance(c, True) >= MM(VIA_D / 2 + 0.05) ** 2 and ol.Contains(c) \
                   and ol.Outline(0).SquaredDistance(c, True) >= MM(0.6) ** 2 \
                   and not any(k.Outline().Contains(c) for k in keep) \
                   and not any(s.Collide(c, MM(VIA_D / 2 + 0.1)) or s.Collide(c, MM(VIA_H / 2 + 0.25)) for s in obs) \
                   and not any((v.GetPosition() - c).EuclideanNorm() < MM(VIA_D + 0.25) for v in gvias()):
                    best = c; break
                y += MM(0.1)
            x += MM(0.1)
        if best is None: print('  island %.1f mm2 on %s: no via spot' % (sp.Area() / 1e12, b.GetLayerName(L))); continue
        v = pcbnew.PCB_VIA(b); v.SetPosition(best); v.SetWidth(MM(VIA_D)); v.SetDrill(MM(VIA_H)); v.SetNet(gnd); b.Add(v); added += 1
        print('  via in %s island %.1f mm2 at (%.2f, %.2f)' % (b.GetLayerName(L), sp.Area() / 1e12, TO(best.x) - 100, 100 - TO(best.y)))
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
pcbnew.SaveBoard(PCB, b); print('added', added, 'GND vias')

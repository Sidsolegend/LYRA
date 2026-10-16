# Free via spots for a net inside a box (board mm, y up): clear of every other net's copper on all layers
# (0.104 copper, 0.25 hole), the board edge (0.3) and via keep-outs; 0.05 mm grid. KiCad Python:
#   .../python3 via_spots.py board.kicad_pcb NET x0 x1 y0 y1
import sys, pcbnew
MM, TO = pcbnew.FromMM, pcbnew.ToMM
b = pcbnew.LoadBoard(sys.argv[1]); NET = sys.argv[2]; x0, x1, y0, y1 = map(float, sys.argv[3:7])
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
VD, VH = 0.45, 0.3
CU = [b.GetLayerID(n) for n in ('F.Cu', 'In1.Cu', 'In2.Cu', 'B.Cu')]
obs = []
for f in b.GetFootprints():
    for p in f.Pads():
        if p.GetNetname() == NET: continue
        for L in CU:
            if p.IsOnLayer(L) and p.FlashLayer(L): obs.append(p.GetEffectiveShape(L))
for t in b.GetTracks():
    if t.GetNetname() == NET: continue
    for L in CU:
        if t.IsOnLayer(L): obs.append(t.GetEffectiveShape(L))
# copper fills are ignored: they re-pour round a new via
keep = [z.Outline() for z in b.Zones() if z.GetIsRuleArea() and z.GetDoNotAllowVias()]
ol = pcbnew.SHAPE_POLY_SET(); b.GetBoardPolygonOutlines(ol, False)
def free(c):
    if not ol.Contains(c) or ol.Outline(0).SquaredDistance(c, True) < MM(VD / 2 + 0.3) ** 2: return False
    for k in keep:
        if k.Collide(c, MM(VD / 2)): return False
    for s in obs:
        if isinstance(s, pcbnew.SHAPE_POLY_SET):
            if s.Collide(c, MM(VD / 2 + 0.104)): return False
        elif s.Collide(c, MM(VD / 2 + 0.104)) or s.Collide(c, MM(VH / 2 + 0.25)): return False
    return True
hits = []
y = y0
while y <= y1 + 1e-9:
    x = x0
    while x <= x1 + 1e-9:
        if free(pcbnew.VECTOR2I(MM(100 + x), MM(100 - y))): hits.append((round(x, 2), round(y, 2)))
        x += 0.05
    y += 0.05
print('%d free spots' % len(hits))
for h in hits[:60]: print(h)

# Replace the TOUCH_NO_* rule areas with one per touch pad (from place.json '_touch_keep') and drop every
# unlocked track / via that sits inside a no-track one, ready for a re-route. KiCad Python:
#   .../python3 fix_touch_keep.py board.kicad_pcb
import sys, json, pcbnew
from collections import Counter
MM = pcbnew.FromMM; P = lambda x, y: pcbnew.VECTOR2I(MM(100 + x), MM(100 - y))
b = pcbnew.LoadBoard(sys.argv[1])
tracks = list(b.GetTracks())                    # list before removing zones (KiCad's swig iterator breaks after)
for z in [z for z in b.Zones() if z.GetZoneName().startswith('TOUCH_NO')]: b.Remove(z)
K = json.load(open('place.json'))['_touch_keep']
def add(name, pts, tr, layers):
    z = pcbnew.ZONE(b); z.SetIsRuleArea(True); z.SetZoneName(name); ls = pcbnew.LSET()
    for l in layers: ls.AddLayer(l)
    z.SetLayerSet(ls); z.SetDoNotAllowTracks(tr); z.SetDoNotAllowVias(tr); z.SetDoNotAllowZoneFills(True)
    z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
    sp = pcbnew.SHAPE_POLY_SET(); sp.NewOutline()
    for x, y in pts: sp.Append(P(x, y))
    z.SetOutline(sp); b.Add(z); return z, sp
ALL = (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu); INN = ALL[1:]
keep = []
for i, pts in enumerate(K.values()):
    add('TOUCH_NO_POUR_%d' % i, pts, False, ALL); keep.append(add('TOUCH_NO_TRACK_INNER_%d' % i, pts, True, INN)[1])
rm = []
for t in tracks:
    if t.IsLocked(): continue
    for sp in keep:
        if t.Type() == pcbnew.PCB_VIA_T:
            if sp.Collide(t.GetPosition(), MM(0.225)): rm.append(t); break
        elif t.GetLayer() in INN and sp.Collide(pcbnew.SEG(t.GetStart(), t.GetEnd()), t.GetWidth() // 2): rm.append(t); break
print('removed', dict(Counter(t.GetNetname() for t in rm)))
for t in rm: b.Remove(t)
pcbnew.ZONE_FILLER(b).Fill(b.Zones()); pcbnew.SaveBoard(sys.argv[1], b)

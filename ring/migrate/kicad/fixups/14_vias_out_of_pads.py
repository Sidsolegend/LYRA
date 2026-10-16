# Vias inside small SMD pads wick solder during reflow (weak joint). Two found by the audit:
# C8 pad 1 (3V3, 0805) and U4 pad 3 (TPAD_R, SOT-23-6 = right touch input). Remove each via and the
# short tracks that touch it; finish2.py then reconnects the net (it never puts vias in part pads).
# (U1's exposed-pad GND vias stay: standard thermal vias.)
import pcbnew, sys
MM, TO = pcbnew.FromMM, pcbnew.ToMM
pcb = sys.argv[1] if len(sys.argv) > 1 else 'lyra_ring.kicad_pcb'
b = pcbnew.LoadBoard(pcb)
def at(p, x, y): return abs(TO(p.x) - x) < 0.02 and abs(TO(p.y) - y) < 0.02
rm = []
for net, (x, y) in (('3V3', (101.35, 88.1)), ('TPAD_R', (107.05, 101.85))):
    for t in b.GetTracks():
        if t.GetNetname() != net: continue
        pts = [t.GetPosition()] if t.Type() == pcbnew.PCB_VIA_T else [t.GetStart(), t.GetEnd()]
        if any(at(p, x, y) for p in pts): rm.append(t)
# U4.3 is boxed in by the GND star between U4's pins (U4.2/U4.4/U4.6 -> C13): those F.Cu GND tracks
# are redundant now (each of those pads has its own GND via, stitch.py) -> remove to free a path
for t in b.GetTracks():
    if t.GetNetname() == 'GND' and t.Type() != pcbnew.PCB_VIA_T and t.GetLayer() == pcbnew.F_Cu:
        if all(104.9 < TO(p.x) < 108.7 and 99.5 < TO(p.y) < 102.3 for p in (t.GetStart(), t.GetEnd())): rm.append(t)
print('removing', len(rm), 'items:', [('via' if t.Type() == pcbnew.PCB_VIA_T else b.GetLayerName(t.GetLayer()), t.GetNetname()) for t in rm])
for t in rm: b.Remove(t)
pcbnew.ZONE_FILLER(b).Fill(b.Zones()); pcbnew.SaveBoard(pcb, b)

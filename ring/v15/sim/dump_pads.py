# KiCad's python: dump every pad (ring coords: x = kx - 100, y = 100 - ky) for fit_assembly.py
#   /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 sim/dump_pads.py kicad/lyra_ring.kicad_pcb out.json
import sys, json, pcbnew
TO = pcbnew.ToMM
b = pcbnew.LoadBoard(sys.argv[1]); out = []
for f in b.GetFootprints():
    for p in f.Pads():
        bb = p.GetBoundingBox()
        out.append(dict(ref=f.GetReference(), pad=p.GetNumber(), net=p.GetNetname(), side='B' if p.IsOnLayer(pcbnew.B_Cu) else 'F',
                        x0=TO(bb.GetLeft()) - 100, x1=TO(bb.GetRight()) - 100, y0=100 - TO(bb.GetBottom()), y1=100 - TO(bb.GetTop())))
json.dump(out, open(sys.argv[2], 'w'))
print(len(out), 'pads')

# (KiCad Python) dump each placed footprint's courtyard bbox (mm, unrotated) -> courtyards.json
import sys, os, json
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import pcbnew, gen_sch
FPL = '/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints/'
out = {}
for ref, lib, sym, val, fp, lcsc, nets, dnp in gen_sch.PARTS:
    if fp.startswith('TestPoint') or ref == 'J1': continue
    l, n = fp.split(':'); f = pcbnew.FootprintLoad(FPL + l + '.pretty', n)
    c = f.GetCourtyard(pcbnew.F_CrtYd)
    bb = c.BBox() if c.OutlineCount() else f.GetBoundingBox(False)
    out[ref] = [pcbnew.ToMM(bb.GetX()), -pcbnew.ToMM(bb.GetBottom()), pcbnew.ToMM(bb.GetRight()), -pcbnew.ToMM(bb.GetY())]  # ring view x0,y0,x1,y1
json.dump(out, open(os.path.join(HERE, 'courtyards.json'), 'w'), indent=0)
print(len(out), 'courtyards')

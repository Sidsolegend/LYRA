# (KiCad Python) dump each part's courtyard bbox (mm, unrotated, ring view x0,y0,x1,y1) and body height
# -> courtyards.json. lyra: footprints load from ./lyra.pretty; bare pads (TP_*) are placed by gen_pcb.
import sys, os, json
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import pcbnew, gen_sch
FPL = '/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints/'
# body heights (mm, max) from the part datasheets: what decides top / bottom / under-the-disc placement
HEIGHT = {'U1': 0.85, 'U2': 0.86, 'U3': 1.45, 'U4': 1.45, 'U5': 1.45, 'U6': 1.1, 'Q1': 1.1, 'Y1': 0.80,
          'AE1': 1.20, 'D1': 0.50, 'D2': 0.50, 'FB1': 0.55, 'C8': 0.90, 'C9': 0.90, 'C1': 0.55, 'C31': 0.55,
          'J2': 1.20, 'P1': 3.0, 'P2': 3.0, 'P3': 3.0, 'P4': 3.0}
out = {}
for ref, lib, sym, val, fp, lcsc, nets, dnp in gen_sch.PARTS:
    if ref.startswith('TP_'): continue
    l, n = fp.split(':')
    f = pcbnew.FootprintLoad((os.path.join(HERE, 'lyra.pretty') if l == 'lyra' else FPL + l + '.pretty'), n)
    c = f.GetCourtyard(pcbnew.F_CrtYd)
    bb = c.BBox() if c.OutlineCount() else f.GetBoundingBox(False)
    hand_bb = None
    if ref in gen_sch.HAND:                         # hand-soldered: the real pads + 0.3 mm (KiCad courtyards are generous)
        xs, ys = [], []
        for p in f.Pads():
            q = p.GetBoundingBox(); xs += [pcbnew.ToMM(q.GetLeft()), pcbnew.ToMM(q.GetRight())]; ys += [pcbnew.ToMM(q.GetTop()), pcbnew.ToMM(q.GetBottom())]
        hand_bb = [min(xs) - 0.3, -(max(ys) + 0.3), max(xs) + 0.3, -(min(ys) - 0.3)]
    out[ref] = (hand_bb or [pcbnew.ToMM(bb.GetX()), -pcbnew.ToMM(bb.GetBottom()), pcbnew.ToMM(bb.GetRight()), -pcbnew.ToMM(bb.GetY())]) + \
               [HEIGHT.get(ref, 0.55)]                    # 0402 / 0603 passives: <= 0.55
json.dump(out, open(os.path.join(HERE, 'courtyards.json'), 'w'), indent=0)
print(len(out), 'courtyards')

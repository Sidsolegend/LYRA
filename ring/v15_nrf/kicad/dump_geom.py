# KiCad Python: dump a board's copper / pads / keep-outs / fills to JSON for plot_board.py
#   .../python3 dump_geom.py board.kicad_pcb out.json
import sys, json, pcbnew
TO = pcbnew.ToMM
b = pcbnew.LoadBoard(sys.argv[1]); pcbnew.ZONE_FILLER(b).Fill(b.Zones())
X = lambda p: (TO(p.x) - 100, 100 - TO(p.y))
out = {'pads': [], 'tracks': [], 'vias': [], 'keep': [], 'outline': [], 'fp': [], 'fills': []}
for f in b.GetFootprints():
    out['fp'].append([f.GetReference(), *X(f.GetPosition()), 'B' if f.GetLayer() == pcbnew.B_Cu else 'F'])
    for p in f.Pads():
        bb = p.GetBoundingBox()
        out['pads'].append([X(pcbnew.VECTOR2I(bb.GetLeft(), bb.GetBottom())), X(pcbnew.VECTOR2I(bb.GetRight(), bb.GetTop())), p.GetNetname(), 'F' if p.IsOnLayer(pcbnew.F_Cu) else 'B', p.GetDrillSizeX() > 0])
for t in b.GetTracks():
    if t.Type() == pcbnew.PCB_VIA_T: out['vias'].append([*X(t.GetPosition()), t.GetNetname()])
    else: out['tracks'].append([*X(t.GetStart()), *X(t.GetEnd()), b.GetLayerName(t.GetLayer()), TO(t.GetWidth()), t.GetNetname()])
for z in b.Zones():
    if z.GetIsRuleArea():
        o = z.Outline().Outline(0); out['keep'].append([z.GetZoneName(), [X(o.CPoint(i)) for i in range(o.PointCount())]])
    else:
        L = z.GetFirstLayer(); fp = z.GetFilledPolysList(L)
        for k in range(fp.OutlineCount()):
            o = fp.COutline(k); out['fills'].append([b.GetLayerName(L), z.GetNetname(), [X(o.CPoint(i)) for i in range(o.PointCount())]])
ol = pcbnew.SHAPE_POLY_SET(); b.GetBoardPolygonOutlines(ol, False); o = ol.Outline(0); out['outline'] = [X(o.CPoint(i)) for i in range(o.PointCount())]
json.dump(out, open(sys.argv[2], 'w'))

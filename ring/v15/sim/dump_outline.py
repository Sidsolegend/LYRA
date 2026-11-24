# KiCad's python: dump the board outline (Edge.Cuts) in ring coords (x = kx - 100, y = 100 - ky) for b3d_check.py
#   /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 sim/dump_outline.py kicad/lyra_ring.kicad_pcb kicad/outline.json
import sys, json, pcbnew
TO = pcbnew.ToMM
b = pcbnew.LoadBoard(sys.argv[1])
ol = pcbnew.SHAPE_POLY_SET(); b.GetBoardPolygonOutlines(ol, False); o = ol.Outline(0)
pts = [(TO(o.CPoint(i).x) - 100, 100 - TO(o.CPoint(i).y)) for i in range(o.PointCount())]
json.dump({'outline': pts, 'thickness': TO(b.GetDesignSettings().GetBoardThickness())}, open(sys.argv[2], 'w'))
print(len(pts), 'outline points, thickness', TO(b.GetDesignSettings().GetBoardThickness()))

# List the copper in a box (board mm, y up): pads, vias and tracks with their nets. KiCad Python:
#   .../python3 region.py board.kicad_pcb x0 x1 y0 y1
import sys, pcbnew
TO = pcbnew.ToMM
b = pcbnew.LoadBoard(sys.argv[1]); x0, x1, y0, y1 = map(float, sys.argv[2:6])
X = lambda p: (TO(p.x) - 100, 100 - TO(p.y))
inb = lambda x, y: x0 <= x <= x1 and y0 <= y <= y1
for f in b.GetFootprints():
    for p in f.Pads():
        x, y = X(p.GetPosition()); s = p.GetSize()
        if inb(x, y):
            print('PAD %s.%s %-12s %s (%.2f,%.2f) %.2fx%.2f rot%.0f' % (f.GetReference(), p.GetNumber(), p.GetNetname()[:12],
                  'F' if p.IsOnLayer(pcbnew.F_Cu) else 'B', x, y, TO(s.x), TO(s.y), p.GetOrientationDegrees()))
for t in b.GetTracks():
    if t.Type() == pcbnew.PCB_VIA_T:
        x, y = X(t.GetPosition())
        if inb(x, y): print('VIA %-12s (%.2f,%.2f) d%.2f %s' % (t.GetNetname()[:12], x, y, TO(t.GetWidth(pcbnew.F_Cu)), 'L' if t.IsLocked() else ''))
    else:
        (xa, ya), (xb, yb) = X(t.GetStart()), X(t.GetEnd())
        if inb(xa, ya) or inb(xb, yb):
            print('TRK %-12s %s (%.2f,%.2f)-(%.2f,%.2f) w%.2f %s' % (t.GetNetname()[:12], b.GetLayerName(t.GetLayer()), xa, ya, xb, yb, TO(t.GetWidth()), 'L' if t.IsLocked() else ''))

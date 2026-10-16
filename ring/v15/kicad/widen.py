# (KiCad Python) widen tracks the router necked below the JLC minimum (0.09 mm) back to MIN_W.
import sys, pcbnew
MIN_W = float(sys.argv[2]) if len(sys.argv) > 2 else 0.09
b = pcbnew.LoadBoard(sys.argv[1]); n = 0
for t in b.GetTracks():
    if t.Type() == pcbnew.PCB_TRACE_T and pcbnew.ToMM(t.GetWidth()) < MIN_W - 1e-4:
        t.SetWidth(pcbnew.FromMM(MIN_W)); n += 1
pcbnew.SaveBoard(sys.argv[1], b); print('widened', n, 'tracks to', MIN_W)

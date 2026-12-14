# Remove dangling vias / track stubs reported by KiCad's DRC (json), e.g. a fan-out via left
# unused after finish2.py routed a net straight from the pad. Run with KiCad's Python:
#   .../python3 cleanup.py board.kicad_pcb drc.json
import sys, json, pcbnew
TO = pcbnew.ToMM
b = pcbnew.LoadBoard(sys.argv[1])
d = json.load(open(sys.argv[2]))
spots = []
for v in d['violations']:
    if v['type'] in ('via_dangling', 'track_dangling'):
        for it in v['items']: spots.append((v['type'], it['pos']['x'], it['pos']['y'], it['description']))
rm = []
for kind, x, y, desc in spots:
    for t in b.GetTracks():
        isvia = t.Type() == pcbnew.PCB_VIA_T
        if (kind == 'via_dangling') != isvia: continue
        net = desc.split('[')[1].split(']')[0]
        if t.GetNetname() != net: continue
        p = t.GetPosition() if isvia else None
        if isvia and abs(TO(p.x) - x) < 0.01 and abs(TO(p.y) - y) < 0.01: rm.append(t)
        if not isvia and any(abs(TO(q.x) - x) < 0.01 and abs(TO(q.y) - y) < 0.01 for q in (t.GetStart(), t.GetEnd())): rm.append(t)
for t in rm:
    print('removing dangling', 'via' if t.Type() == pcbnew.PCB_VIA_T else 'track', t.GetNetname(), TO(t.GetPosition().x), TO(t.GetPosition().y))
    b.Remove(t)
pcbnew.ZONE_FILLER(b).Fill(b.Zones()); pcbnew.SaveBoard(sys.argv[1], b)

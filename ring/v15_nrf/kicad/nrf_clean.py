# Remove every track / via that KiCad's DRC says collides with something (the new parts sit on old v1.5 copper).
#   KPY nrf_clean.py board.kicad_pcb drc.json      (in place)
import sys, json, pcbnew
b = pcbnew.LoadBoard(sys.argv[1]); d = json.load(open(sys.argv[2]))
BAD = {'shorting_items', 'clearance', 'hole_clearance', 'solder_mask_bridge', 'tracks_crossing', 'copper_edge_clearance'}
ids = set()
for v in d['violations']:
    if v['type'] in BAD and v['severity'] == 'error':
        for it in v['items']: ids.add(it['uuid'])
dead = [t for t in b.GetTracks() if t.m_Uuid.AsString() in ids]
for t in dead: b.Remove(t)
pcbnew.SaveBoard(sys.argv[1], b)
print('removed', len(dead))

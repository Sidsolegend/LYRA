# Pads DRC reports as starved_thermal (too small for two thermal spokes): connect them solid to the fill.
#   .../python3 solid_starved.py board.kicad_pcb drc.json
import sys, json, pcbnew
b = pcbnew.LoadBoard(sys.argv[1]); d = json.load(open(sys.argv[2])); n = 0
for v in d['violations']:
    if v['type'] != 'starved_thermal': continue
    for it in v['items']:
        if not it['description'].startswith('Pad'): continue
        num, ref = it['description'].split()[1], it['description'].split(' of ')[1].split()[0]
        p = next(p for p in b.FindFootprintByReference(ref).Pads() if p.GetNumber() == num)
        p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL); n += 1; print('solid', ref, num)
pcbnew.ZONE_FILLER(b).Fill(b.Zones()); pcbnew.SaveBoard(sys.argv[1], b); print(n, 'pads')

# NC pins: give each the single-pin 'unconnected-(...)' net KiCad's schematic assigns (what
# "Update PCB from Schematic" would do) so schematic parity is exact. No electrical effect.
import pcbnew, json, re
b=pcbnew.LoadBoard('lyra_ring.kicad_pcb')
d=json.load(open('full.json'))
n=0
for v in d['schematic_parity']:
    m=re.match(r"Pad missing net given by schematic \((unconnected-.*)\)", v['description'])
    if not m: continue
    net=m.group(1); desc=v['items'][0]['description']           # 'Pad 19 [<no net>] of U1 on F.Cu'
    mm=re.match(r'Pad (\S+) \[.*\] of (\S+) on', desc)
    pad=[p for p in b.FindFootprintByReference(mm.group(2)).Pads() if p.GetNumber()==mm.group(1)][0]
    ni=b.FindNet(net)
    if ni is None:
        ni=pcbnew.NETINFO_ITEM(b, net); b.Add(ni)
    pad.SetNet(ni); n+=1
print('assigned',n,'NC pads')
pcbnew.ZONE_FILLER(b).Fill(b.Zones()); pcbnew.SaveBoard('lyra_ring.kicad_pcb',b)

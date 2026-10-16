import pcbnew
MM,TO=pcbnew.FromMM,pcbnew.ToMM
b=pcbnew.LoadBoard('lyra_ring.kicad_pcb')
V=lambda x,y: pcbnew.VECTOR2I(MM(x),MM(y))
def at(p,x,y,t=0.02): return abs(TO(p.x)-x)<t and abs(TO(p.y)-y)<t
c7=b.FindFootprintByReference('C7'); c7.SetOrientationDegrees(0); c7.SetPosition(V(100.6,112.65))
rm=[]
for t in b.GetTracks():
    if t.GetNetname()!='VDD_SPI': continue
    if t.Type()==pcbnew.PCB_VIA_T: rm.append(t); continue
    s,e=t.GetStart(),t.GetEnd()
    keep = (at(s,98.75,111.45) or at(e,98.75,111.45) or at(s,98.75,111.86) and at(e,99.48,112.6))
    if not keep: rm.append(t)
print('removing VDD_SPI items:',len(rm))
for t in rm: b.Remove(t)
t=pcbnew.PCB_TRACK(b); t.SetStart(V(99.48,112.6)); t.SetEnd(V(100.12,112.65)); t.SetWidth(MM(0.13)); t.SetLayer(pcbnew.F_Cu); t.SetNet(b.FindNet('VDD_SPI')); b.Add(t)
pcbnew.ZONE_FILLER(b).Fill(b.Zones()); pcbnew.SaveBoard('lyra_ring.kicad_pcb',b)

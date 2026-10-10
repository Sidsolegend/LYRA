import pcbnew
MM,TO=pcbnew.FromMM,pcbnew.ToMM
b=pcbnew.LoadBoard('lyra_ring.kicad_pcb')
V=lambda x,y: pcbnew.VECTOR2I(MM(x),MM(y))
def at(p,x,y,t=0.02): return abs(TO(p.x)-x)<t and abs(TO(p.y)-y)<t
c2=b.FindFootprintByReference('C2'); c2.SetOrientationDegrees(0); c2.SetPosition(V(101.6,105.1))
for p in c2.Pads(): print('C2 pad',p.GetNumber(),p.GetNetname(),TO(p.GetX()),TO(p.GetY()))
rm=[]
for t in b.GetTracks():
    n=t.GetNetname()
    if t.Type()==pcbnew.PCB_VIA_T: continue
    s,e=t.GetStart(),t.GetEnd()
    # old C7 GND stub (C7 moved away)
    if n=='GND' and ((at(s,102.71,104.56) and at(e,102.71,105.15)) or (at(s,103.8,103.47) and at(e,102.71,104.56))): rm.append(t)
    # old C2 VDD3P3 hop: keep FB1 -> C1 chain, it still passes old C2's spot
print('removing',len(rm))
for t in rm: b.Remove(t)
def trk(net,pts,w,L=pcbnew.F_Cu):
    for (x1,y1),(x2,y2) in zip(pts,pts[1:]):
        t=pcbnew.PCB_TRACK(b); t.SetStart(V(x1,y1)); t.SetEnd(V(x2,y2)); t.SetWidth(MM(w)); t.SetLayer(L); t.SetNet(b.FindNet(net)); b.Add(t)
trk("VDD3P3",[(101.0,106.55),(101.0,105.25)],0.25)
pcbnew.ZONE_FILLER(b).Fill(b.Zones()); pcbnew.SaveBoard('lyra_ring.kicad_pcb',b)

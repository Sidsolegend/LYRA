import pcbnew
MM,TO=pcbnew.FromMM,pcbnew.ToMM
b=pcbnew.LoadBoard('lyra_ring.kicad_pcb')
V=lambda x,y: pcbnew.VECTOR2I(MM(x),MM(y))
def near(p,x,y,t=0.01): return abs(TO(p.x)-x)<t and abs(TO(p.y)-y)<t
# move R1 down 0.4 and drag its track ends
r1=b.FindFootprintByReference('R1'); pos=r1.GetPosition(); r1.SetPosition(pcbnew.VECTOR2I(pos.x,pos.y+MM(0.3)))
for t in b.GetTracks():
    if t.Type()==pcbnew.PCB_VIA_T: continue
    for get,setf in ((t.GetStart,t.SetStart),(t.GetEnd,t.SetEnd)):
        p=get()
        if near(p,90.82,108.49): setf(V(90.82,108.79))
        if near(p,90.82,109.51): setf(V(90.82,109.81))
# 3V3 via inside the TP_3V3 pad -> In2 3V3 fill
v=pcbnew.PCB_VIA(b); v.SetPosition(V(90.9,107.95)); v.SetWidth(MM(0.5)); v.SetDrill(MM(0.3)); v.SetNet(b.FindNet('3V3')); b.Add(v)
pcbnew.ZONE_FILLER(b).Fill(b.Zones()); pcbnew.SaveBoard('lyra_ring.kicad_pcb',b)

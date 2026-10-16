import pcbnew
MM,TO=pcbnew.FromMM,pcbnew.ToMM
b=pcbnew.LoadBoard('lyra_ring.kicad_pcb')
V=lambda x,y: pcbnew.VECTOR2I(MM(x),MM(y))
def at(p,x,y,t=0.003): return abs(TO(p.x)-x)<t and abs(TO(p.y)-y)<t
def seg(t,a,b): return (at(t.GetStart(),*a) and at(t.GetEnd(),*b)) or (at(t.GetStart(),*b) and at(t.GetEnd(),*a))
def track(net,L,pts,w):
    for (x1,y1),(x2,y2) in zip(pts,pts[1:]):
        t=pcbnew.PCB_TRACK(b); t.SetStart(V(x1,y1)); t.SetEnd(V(x2,y2)); t.SetWidth(MM(w)); t.SetLayer(L); t.SetNet(b.FindNet(net)); b.Add(t)
kill=[((99.65,91.6),(99.25,91.2)),((99.25,91.2),(99.2,91.2)),((99.2,91.2),(99.05,91.05)),((99.05,91.05),(99.0,91.05)),
      ((99.151,91.215),(98.996,91.06)),((98.996,91.06),(98.895,91.06)),((98.895,91.06),(98.797,90.962)),
      ((93.994,89.131),None)]
rm=[]
for t in b.GetTracks():
    if t.Type()==pcbnew.PCB_VIA_T: continue
    n=t.GetNetname()
    if n=='3V3' and any(k[1] and seg(t,*k) for k in kill): rm.append(t)
    if n=='PROG' and t.GetLayer()==pcbnew.B_Cu and (at(t.GetStart(),93.9943,89.1307,0.01) or at(t.GetEnd(),93.9943,89.1307,0.01)): rm.append(t)
    if n=='TPAD_R' and t.GetLayer()==pcbnew.F_Cu and abs(TO(t.GetWidth())-0.2)<0.01: rm.append(t)
print('removing',len(rm),[ (r.GetNetname(),round(TO(r.GetLength()),3)) for r in rm])
for t in rm: b.Remove(t)
# 3V3: via -> x=99.151 riser, riser top -> west run (narrow jog between U6.1 and U6.3)
track('3V3',pcbnew.F_Cu,[(99.65,91.6),(99.151,91.6)],0.25)
track('3V3',pcbnew.F_Cu,[(99.151,91.215),(98.95,91.03),(98.797,90.962)],0.15)
# TPAD_R stub: touch pad edge -> via only (was overshooting toward U4 pin 1)
track('TPAD_R',pcbnew.F_Cu,[(103.765,101.019),(104.25,101.25)],0.2)
# small parts' GND pads: solid zone connection (no thermal spokes to starve)
for ref,num in (('U6','1'),('U5','2')):
    p=[x for x in b.FindFootprintByReference(ref).Pads() if x.GetNumber()==num][0]; p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
pcbnew.ZONE_FILLER(b).Fill(b.Zones()); pcbnew.SaveBoard('lyra_ring.kicad_pcb',b)

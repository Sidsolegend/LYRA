# crystal fan-out: short stub + via for ESP32 pins 30 (XTAL_P) and 29 (XTAL_N), so the RF trace
# can run on F.Cu past them and the crystal lines drop to In2 underneath (shielded by the In1 plane)
import pcbnew
MM,TO=pcbnew.FromMM,pcbnew.ToMM
b=pcbnew.LoadBoard('lyra_ring.kicad_pcb')
V=lambda x,y: pcbnew.VECTOR2I(MM(x),MM(y))
for net,(px,py),(vx,vy) in (('XTAL_P',(102.45,108.25),(103.3,108.25)),('XTAL_N',(102.45,108.75),(103.95,108.75))):
    t=pcbnew.PCB_TRACK(b); t.SetStart(V(px,py)); t.SetEnd(V(vx,vy)); t.SetWidth(MM(0.13)); t.SetLayer(pcbnew.F_Cu); t.SetNet(b.FindNet(net)); t.SetLocked(True); b.Add(t)
    v=pcbnew.PCB_VIA(b); v.SetPosition(V(vx,vy)); v.SetWidth(MM(0.5)); v.SetDrill(MM(0.3)); v.SetNet(b.FindNet(net)); v.SetLocked(True); b.Add(v)
pcbnew.ZONE_FILLER(b).Fill(b.Zones()); pcbnew.SaveBoard('lyra_ring.kicad_pcb',b)

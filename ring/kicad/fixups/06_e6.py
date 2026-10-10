import pcbnew
MM,TO=pcbnew.FromMM,pcbnew.ToMM
b=pcbnew.LoadBoard('lyra_ring.kicad_pcb')
V=lambda x,y: pcbnew.VECTOR2I(MM(x),MM(y))
v=pcbnew.PCB_VIA(b); v.SetPosition(V(100.95,104.5)); v.SetWidth(MM(0.5)); v.SetDrill(MM(0.3)); v.SetNet(b.FindNet('VDD3P3')); b.Add(v)
t=pcbnew.PCB_TRACK(b); t.SetStart(V(100.95,104.5)); t.SetEnd(V(101.0,105.1)); t.SetWidth(MM(0.25)); t.SetLayer(pcbnew.F_Cu); t.SetNet(b.FindNet('VDD3P3')); b.Add(t)
pcbnew.ZONE_FILLER(b).Fill(b.Zones()); pcbnew.SaveBoard('lyra_ring.kicad_pcb',b)

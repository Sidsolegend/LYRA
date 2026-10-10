import pcbnew
MM,TO=pcbnew.FromMM,pcbnew.ToMM
b=pcbnew.LoadBoard('lyra_ring.kicad_pcb')
for z in b.Zones():
    if z.GetIsRuleArea(): continue
    print(z.GetZoneName(), z.GetNetname(), 'islands mode', z.GetIslandRemovalMode())
    if z.GetZoneName() in ('FILL_GND_F','FILL_GND_B'): z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
vs=[t for t in b.GetTracks() if t.Type()==pcbnew.PCB_VIA_T and t.GetNetname()=='PROG' and abs(TO(t.GetX())-93.994)<0.02 and abs(TO(t.GetY())-89.131)<0.02]
for v in vs: b.Remove(v); print('removed PROG via')
pcbnew.ZONE_FILLER(b).Fill(b.Zones()); pcbnew.SaveBoard('lyra_ring.kicad_pcb',b)

import pcbnew
b=pcbnew.LoadBoard('lyra_ring.kicad_pcb')
fps=[f for f in b.GetFootprints() if f.GetReference()=='C41']
print('found',len(fps))
for f in fps: b.Delete(f)
print('left',sum(1 for f in b.GetFootprints() if f.GetReference()=='C41'))
pcbnew.ZONE_FILLER(b).Fill(b.Zones()); print(pcbnew.SaveBoard('lyra_ring.kicad_pcb',b))

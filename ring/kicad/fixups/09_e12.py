# silkscreen off: the board is sealed inside the ring and JLC places parts from the CPL file, so
# printed labels only add silk-over-pad / overlap warnings. Move every silk item to the Fab layer
# (still visible in KiCad and in the assembly drawing, not printed).
import pcbnew
b=pcbnew.LoadBoard('lyra_ring.kicad_pcb')
m={pcbnew.F_SilkS:pcbnew.F_Fab, pcbnew.B_SilkS:pcbnew.B_Fab}
n=0
for f in b.GetFootprints():
    for t in list(f.GetFields()):
        if t.GetLayer() in m: t.SetLayer(m[t.GetLayer()]); n+=1
    for g in f.GraphicalItems():
        if g.GetLayer() in m: g.SetLayer(m[g.GetLayer()]); n+=1
for d in b.GetDrawings():
    if d.GetLayer() in m: d.SetLayer(m[d.GetLayer()]); n+=1
print('moved',n,'silk items to Fab')
pcbnew.SaveBoard('lyra_ring.kicad_pcb',b)

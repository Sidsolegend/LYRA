# export the board's custom footprints (bare pads, touch half rings, battery tab pads) into a
# project library lyra.pretty so KiCad can find them (DRC 'library not configured' warnings)
import pcbnew, os, sys
out=sys.argv[1]
b=pcbnew.LoadBoard('lyra_ring.kicad_pcb')
os.makedirs(out, exist_ok=True)
done=set()
for f in b.GetFootprints():
    if f.GetFPID().GetLibNickname().wx_str()!='lyra': continue
    name=f.GetFPID().GetLibItemName().wx_str()
    if name in done: continue
    c=pcbnew.FOOTPRINT(f)                       # copy, normalised to origin / 0 deg / front
    if c.IsFlipped(): c.Flip(c.GetPosition(), pcbnew.FLIP_DIRECTION_TOP_BOTTOM if hasattr(pcbnew,'FLIP_DIRECTION_TOP_BOTTOM') else False)
    c.SetOrientationDegrees(0); c.SetPosition(pcbnew.VECTOR2I(0,0))
    for p in c.Pads(): p.SetNetCode(0)
    io=pcbnew.PCB_IO_MGR.FindPlugin(pcbnew.PCB_IO_MGR.KICAD_SEXP); io.FootprintSave(out, c); done.add(name)
print('saved', sorted(done))

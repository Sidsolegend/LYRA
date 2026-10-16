# Copy whole nets' routing from a donor board into a target board (same placement), then delete every
# unlocked track / via of OTHER nets that now collides with them, so those nets can be re-routed (try.sh).
#   .../python3 transplant.py target.kicad_pcb donor.kicad_pcb out.kicad_pcb NET [NET ...]
#   donor '-' = only another collision-clearing round on out.kicad_pcb (target = out)
# Collisions come from KiCad's own DRC (clearance / shorting / crossing / hole clearance), repeated until clean.
import sys, os, json, subprocess, shutil, pcbnew
K = '/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli'
TGT, DON, OUT, NETS = sys.argv[1], sys.argv[2], sys.argv[3], set(sys.argv[4:])
here = os.path.dirname(os.path.abspath(OUT))
b = pcbnew.LoadBoard(TGT); d = pcbnew.LoadBoard(DON) if DON != '-' else None
n = 0
mine = list(b.GetTracks()) if d else []
for t in mine:
    if t.GetNetname() in NETS: b.Remove(t)
for t in (list(d.GetTracks()) if d else []):
    if t.GetNetname() not in NETS: continue
    if t.Type() == pcbnew.PCB_VIA_T:
        c = pcbnew.PCB_VIA(b); c.SetPosition(t.GetPosition()); c.SetWidth(t.GetWidth(pcbnew.F_Cu)); c.SetDrill(t.GetDrill())
    else:
        c = pcbnew.PCB_TRACK(b); c.SetStart(t.GetStart()); c.SetEnd(t.GetEnd()); c.SetWidth(t.GetWidth()); c.SetLayer(t.GetLayer())
    c.SetNet(b.FindNet(t.GetNetname())); c.SetLocked(True); b.Add(c); n += 1
print('copied %d items of %s' % (n, sorted(NETS)))
if d: pcbnew.ZONE_FILLER(b).Fill(b.Zones()); pcbnew.SaveBoard(OUT, b)
shutil.copy(os.path.join(here, 'lyra_ring.kicad_pro'), OUT[:-10] + '.kicad_pro') if os.path.abspath(OUT)[:-10] + '.kicad_pro' != os.path.join(here, 'lyra_ring.kicad_pro') else None
for rnd in range(int(os.environ.get('ROUNDS', '1'))):   # one round per process: KiCad's swig track list breaks on a 2nd LoadBoard
    js = os.path.join(here, 'tp_drc.json')
    subprocess.run([K, 'pcb', 'drc', '--severity-all', '--format', 'json', '-o', js, OUT], capture_output=True)
    v = json.load(open(js))
    hits = []
    for e in v['violations']:
        if e['type'] not in ('clearance', 'shorting_items', 'tracks_crossing', 'hole_clearance', 'via_dangling', 'track_dangling', 'solder_mask_bridge'): continue
        for it in e['items']:
            desc = it['description']
            if '[' not in desc or not (desc.startswith('Track') or desc.startswith('Via')): continue
            net = desc.split('[')[1].split(']')[0]
            if net in NETS: continue
            hits.append((net, it['pos']['x'], it['pos']['y'], desc.startswith('Via')))
    if not hits: print('clean after %d rounds' % rnd); break
    b = pcbnew.LoadBoard(OUT); gone = set(); removed = []
    for t in list(b.GetTracks()):
        if t.IsLocked(): continue
        for net, x, y, isvia in hits:
            if t.GetNetname() != net or (t.Type() == pcbnew.PCB_VIA_T) != isvia: continue
            c = pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y))
            ok = (t.GetPosition() - c).EuclideanNorm() < pcbnew.FromMM(0.02) if isvia else t.HitTest(c, pcbnew.FromMM(0.02))
            if ok and t.m_Uuid.AsString() not in gone: gone.add(t.m_Uuid.AsString()); removed.append(t)
    for t in removed: b.Remove(t)
    print('round %d: removed %d colliding items (%s)' % (rnd, len(removed), sorted({t.GetNetname() for t in removed})))
    if not removed: print('collisions left that are locked / unmatched:', hits[:6]); break
    pcbnew.ZONE_FILLER(b).Fill(b.Zones()); pcbnew.SaveBoard(OUT, b)

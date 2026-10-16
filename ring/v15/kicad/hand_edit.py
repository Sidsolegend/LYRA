# Hand-routing edits, applied from a small JSON script and kept only if the DRC gets better. Coordinates are
# board mm (x right, y up, centre at 0,0 = KiCad 100,100). KiCad Python:
#   .../python3 hand_edit.py board.kicad_pcb edits.json
# edits.json: [{"op": "rm", "net": "3V3", "near": [x, y], "r": 0.1},                 remove tracks / vias of a net near a point
#              {"op": "trk", "net": "VDD_SPI", "layer": "F.Cu", "w": 0.1, "pts": [[x, y], ...]},
#              {"op": "via", "net": "3V3", "at": [x, y]}]
import sys, json, subprocess, os, shutil, pcbnew
MM = pcbnew.FromMM
P = lambda x, y: pcbnew.VECTOR2I(MM(100 + x), MM(100 - y))
K = '/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli'
PCB, EDITS = os.path.abspath(sys.argv[1]), json.load(open(sys.argv[2]))
here = os.path.dirname(os.path.abspath(PCB))

def score(pcb):
    out = os.path.join(here, 'he_drc.json')
    pro = os.path.abspath(pcb)[:-10] + '.kicad_pro'
    if pro != os.path.join(here, 'lyra_ring.kicad_pro'): shutil.copy(os.path.join(here, 'lyra_ring.kicad_pro'), pro)
    subprocess.run([K, 'pcb', 'drc', '--severity-all', '--format', 'json', '-o', out, pcb], capture_output=True)
    d = json.load(open(out))
    errs = [v for v in d['violations'] if v['severity'] == 'error']
    return len(errs), len(d['unconnected_items']), errs

b = pcbnew.LoadBoard(PCB)
ALL = list(b.GetTracks()); GONE = set()          # snapshot: KiCad's swig track iterator breaks after a Remove()
for e in EDITS:
    net = b.FindNet(e['net'])
    if e['op'] == 'rm':
        c = P(*e['near']); r = MM(e.get('r', 0.1)); gone = []
        for t in ALL:
            if t.m_Uuid.AsString() in GONE or t.GetNetname() != e['net']: continue
            hit = (t.GetPosition() - c).EuclideanNorm() <= r if t.Type() == pcbnew.PCB_VIA_T else t.HitTest(c, r)
            if hit: gone.append(t)
        for t in gone: GONE.add(t.m_Uuid.AsString()); b.Remove(t)
        print('rm %s near %s: %d items' % (e['net'], e['near'], len(gone)))
    elif e['op'] == 'trk':
        L = b.GetLayerID(e['layer']); pts = e['pts']
        for a, c in zip(pts, pts[1:]):
            t = pcbnew.PCB_TRACK(b); t.SetStart(P(*a)); t.SetEnd(P(*c)); t.SetWidth(MM(e.get('w', 0.1))); t.SetLayer(L); t.SetNet(net); b.Add(t)
    elif e['op'] == 'via':
        v = pcbnew.PCB_VIA(b); v.SetPosition(P(*e['at'])); v.SetWidth(MM(e.get('d', 0.45))); v.SetDrill(MM(e.get('h', 0.3))); v.SetNet(net); b.Add(v)
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
cand = os.path.join(here, 'he_cand.kicad_pcb'); pcbnew.SaveBoard(cand, b)
e0, u0, _ = score(PCB); e1, u1, errs = score(cand)
print('before: %d err / %d open   after: %d err / %d open' % (e0, u0, e1, u1))
for v in errs:
    if v['type'] != 'courtyards_overlap':
        print('  ', v['type'], [(i['description'][:45], round(i['pos']['x'] - 100, 2), round(100 - i['pos']['y'], 2)) for i in v['items']])
if (u1 < u0 and e1 <= e0) or (os.environ.get('FORCE') == '1' and e1 <= e0):   # FORCE: keep a step that frees room (rerouted next)
    shutil.copy(cand, PCB); print('KEPT')
else:
    print('REJECTED (candidate left in he_cand.kicad_pcb)')

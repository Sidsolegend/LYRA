# v1.5 -> v1.5-nRF board edit (KiCad Python). Keeps every part and track outside the MCU corner exactly as on
# the hand-finished v1.5 board; swaps the ESP32-C3 section for the nRF52840-QFAA section from gen_sch.py.
#   KPY nrf_board.py dump  src.kicad_pcb obstacles.json      -> what stays (courtyards), new parts' courtyards / pads
#   KPY nrf_board.py build src.kicad_pcb place.json out.kicad_pcb
# Board mm, KiCad frame (y down).
import sys, os, json
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import pcbnew, gen_sch
TO, MM = pcbnew.ToMM, pcbnew.FromMM
FPL = '/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints/'

REMOVE = {'U1', 'Y1', 'C12', 'C13', 'R1', 'R2', 'R3', 'C11', 'C7', 'L3', 'TP_BOOT', 'C1'}
RENAME = {'TP_USB_DP': ('TP_SWDIO', 'SWDIO'), 'TP_USB_DN': ('TP_SWDCLK', 'SWDCLK'), 'TP_EN': ('TP_NRESET', 'NRESET')}
MOVE = {'C5', 'C2', 'C3', 'C4'}         # existing 3V3 caps re-placed by the placer
DEAD = {'EN', 'GPIO2_PU', 'GPIO8_PU', 'VDD_SPI', 'XTAL_P', 'XTAL_N', 'USB_DN', 'USB_DP', 'BOOT', 'RF_CHIP', 'ANT_FEED'}
ZONE = (90.0, 102.0, 106.8, 109.8)              # MCU corner: all copper here is re-routed (except VCHG on the bottom)
KEEP_NETS = set()                               # v1.5's VCHG cut diagonally across the corner on In2: rerouted too
PARTS = {p[0]: p for p in gen_sch.PARTS}
NEW = sorted((REMOVE - {'R1', 'R2', 'R3', 'C11', 'C7', 'TP_BOOT', 'C1'}) | {'C18', 'C19', 'C20', 'C21', 'L1', 'L2', 'C22', 'L4', 'C23'})

def load_fp(ref):
    lib, name = PARTS[ref][4].split(':')
    return pcbnew.FootprintLoad(os.path.join(HERE, 'lyra.pretty') if lib == 'lyra' else FPL + lib + '.pretty', name)

def crt(fp):
    c = fp.GetCourtyard(pcbnew.F_CrtYd)
    bb = c.BBox() if c.OutlineCount() else fp.GetBoundingBox(False)
    return [TO(bb.GetLeft()), TO(bb.GetTop()), TO(bb.GetRight()), TO(bb.GetBottom())]

def inside(p):
    return ZONE[0] <= TO(p.x) <= ZONE[2] and ZONE[1] <= TO(p.y) <= ZONE[3]

mode, src = sys.argv[1], sys.argv[2]
b = pcbnew.LoadBoard(src)

if mode == 'dump':
    out = {'fixed': [], 'new': {}, 'outline': []}
    for f in b.GetFootprints():
        r = f.GetReference()
        if r in REMOVE or r in MOVE or not f.IsOnLayer(pcbnew.F_Cu) and f.GetLayer() != pcbnew.F_Cu: continue
        if f.GetLayer() != pcbnew.F_Cu: continue
        f.SetOrientationDegrees(f.GetOrientationDegrees())
        out['fixed'].append([r] + crt(f))
    for r in NEW + sorted(MOVE):
        fp = load_fp(r)
        pads = [[p.GetNumber(), TO(p.GetPosition().x), TO(p.GetPosition().y), PARTS[r][6].get(p.GetNumber())] for p in fp.Pads()]
        out['new'][r] = {'crt': crt(fp), 'pads': pads}
    ol = pcbnew.SHAPE_POLY_SET(); b.GetBoardPolygonOutlines(ol, False)
    o = ol.Outline(0); out['outline'] = [[TO(o.CPoint(i).x), TO(o.CPoint(i).y)] for i in range(o.PointCount())]
    json.dump(out, open(sys.argv[3], 'w'), indent=0)
    print('fixed', len(out['fixed']), 'new', len(out['new']))
    sys.exit()

# ---------------------------------------------------------------- strip / build (two processes: KiCad's swig loses its
# type table after a footprint Remove(), so the strip is saved and the build starts from a fresh load)
#   KPY nrf_board.py strip src.kicad_pcb stripped.kicad_pcb ; KPY nrf_board.py build stripped.kicad_pcb place.json out.kicad_pcb
def net(name):
    if name is None: return None
    n = b.FindNet(name)
    if not n:
        n = pcbnew.NETINFO_ITEM(b, name); b.Add(n)
    return n

if mode == 'strip':                             # all reads first, all Remove() calls last
    for f in b.GetFootprints():
        r = f.GetReference()
        if r in RENAME:
            nr, nt = RENAME[r]
            f.SetReference(nr); f.SetValue(nt); f.SetPath(pcbnew.KIID_PATH('/' + gen_sch.U('sym', nr)))
            for p in f.Pads(): p.SetNet(net(nt))
    gone = [f for f in b.GetFootprints() if f.GetReference() in REMOVE]
    dead = []
    for t in b.GetTracks():
        n = t.GetNetname()
        pts = [t.GetPosition()] if t.Type() == pcbnew.PCB_VIA_T else [t.GetStart(), t.GetEnd()]
        if n in DEAD or (n not in KEEP_NETS and any(inside(p) for p in pts)): dead.append(t)
    for t in dead: b.Remove(t)
    for f in gone: b.Remove(f)
    pcbnew.SaveBoard(sys.argv[3], b)
    print('strip: removed tracks/vias', len(dead), 'footprints', len(gone))
    sys.exit()

place = json.load(open(sys.argv[3]))
import re
NETL = {}                                       # (ref, pin) -> net name from the schematic's netlist (incl. unconnected-(...))
_t = open(os.path.join(HERE, 'lyra_ring.net')).read()
for m in re.finditer(r'\(net\s+\(code "\d+"\)\s+\(name "([^"]+)"\)(.*?)\n\t\t\)', _t, re.S):
    for r_, p_ in re.findall(r'\(ref "([^"]+)"\)\s+\(pin "([^"]+)"\)', m.group(2)): NETL[(r_, p_)] = m.group(1)
for r, (x, y, rot) in place.items():
    if r in MOVE:
        f = b.FindFootprintByReference(r)
    else:
        f = load_fp(r)
        ref, lib, sym, val, fpn, lcsc, pn, dnp = PARTS[r]
        f.SetReference(r); f.SetValue(val)
        l_, n_ = fpn.split(':'); f.SetFPID(pcbnew.LIB_ID(l_, n_))
        f.SetPath(pcbnew.KIID_PATH('/' + gen_sch.U('sym', r)))
        b.Add(f)
        if lcsc:
            f.SetField('LCSC', lcsc)
        for p in f.Pads():
            n = pn.get(p.GetNumber()) or NETL.get((r, p.GetNumber()))
            if n: p.SetNet(net(n))
    f.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y))); f.SetOrientationDegrees(rot)
# ---- hand-laid copper (locked): RF path, the RF shunts' and the chip's ground vias
def pad_xy(ref, num):
    f = b.FindFootprintByReference(ref)
    for p in f.Pads():
        if p.GetNumber() == num: return TO(p.GetPosition().x), TO(p.GetPosition().y)
def trk(netname, pts, w, layer=pcbnew.F_Cu):
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(b); t.SetStart(pcbnew.VECTOR2I(MM(x0), MM(y0))); t.SetEnd(pcbnew.VECTOR2I(MM(x1), MM(y1)))
        t.SetWidth(MM(w)); t.SetLayer(layer); t.SetNet(net(netname)); t.SetLocked(True); b.Add(t)
def via(netname, x, y):
    v = pcbnew.PCB_VIA(b); v.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y))); v.SetWidth(MM(0.45)); v.SetDrill(MM(0.3))
    v.SetNet(net(netname)); v.SetLocked(True); b.Add(v)
RFW = 0.3
a = pad_xy('U1', '31'); c22 = pad_xy('C22', '1'); l4a = pad_xy('L4', '1'); l4b = pad_xy('L4', '2')
c23 = pad_xy('C23', '1'); l3a = pad_xy('L3', '1'); l3b = pad_xy('L3', '2'); ae = pad_xy('AE1', '1')
trk('RF_CHIP', [(a[0] + 0.2, a[1]), c22, l4a], RFW)
trk('RF_MID', [l4b, c23, (l3a[0], c23[1]), l3a], RFW)
trk('ANT_FEED', [l3b, (ae[0], l3b[1] + 0.5), (ae[0], ae[1] - 0.5)], RFW)
for r_ in ('C23',):                                            # C22's via: nrf_stitch.py finds a legal spot
    g = pad_xy(r_, '2'); via('GND', g[0], g[1] + 0.5); trk('GND', [g, (g[0], g[1] + 0.5)], 0.25)
ux, uy = TO(b.FindFootprintByReference('U1').GetPosition().x), TO(b.FindFootprintByReference('U1').GetPosition().y)
for dx in (-1.2, 0, 1.2):
    for dy in (-1.2, 0, 1.2): via('GND', ux + dx, uy + dy)        # exposed pad -> In1 ground plane
for pn_, inward in (('32', (-0.75, 0)), ('45', (0, 0.75))):       # VSS_PA / VSS straight into the exposed pad
    q = pad_xy('U1', pn_); trk('GND', [q, (q[0] + inward[0], q[1] + inward[1])], 0.2)
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
pcbnew.SaveBoard(sys.argv[4], b)
print('build: placed', len(place))

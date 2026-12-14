# v1.5 crystal fix on a routed board (KiCad Python):  .../python3 crystal_fix.py in.kicad_pcb out.kicad_pcb
# The ESP32 has XTAL_P (pin 30) above XTAL_N (pin 29) but the crystal's two signal pads are diagonal, so on
# one layer the two traces had to cross. A crystal has no polarity, so:
#   - Y1 pad 3 (top-left) = XTAL_P, pad 1 (bottom-right) = XTAL_N   (gen_sch.py does the same)
#   - XTAL_P: pin 30 -> pad 3, then over the top of the crystal to C12, which now stands in the 0.9 mm strip
#     between the crystal and the RF feed (C12 pad 2 -> crystal GND pad 2)
#   - XTAL_N: pin 29 -> under the crystal's GND pad 4 -> pad 1 -> C13
#   - CHRG_N moves from U1 pin 27 (boxed in beside the crystal) to pin 5 / GPIO1 (free since swipe was dropped)
#   - the VCHG via that sat where C12 goes is removed; VCHG is re-routed afterwards (try.sh VCHG)
import sys, pcbnew
MM = pcbnew.FromMM
P = lambda x, y: pcbnew.VECTOR2I(MM(100 + x), MM(100 - y))
b = pcbnew.LoadBoard(sys.argv[1])
net = lambda n: b.FindNet(n)
def pad(ref, num): return next(p for p in b.FindFootprintByReference(ref).Pads() if p.GetNumber() == num)
ALL = list(b.GetTracks())
def rm(pred):
    n = 0
    for t in ALL:
        if t.m_Uuid.AsString() in GONE: continue
        if pred(t): GONE.add(t.m_Uuid.AsString()); b.Remove(t); n += 1
    return n
GONE = set()
def near(t, x, y, r=0.06):
    c = P(x, y)
    return (t.GetPosition() - c).EuclideanNorm() <= MM(r) if t.Type() == pcbnew.PCB_VIA_T else t.HitTest(c, MM(r))
def trk(n, pts, w=0.1, layer=pcbnew.F_Cu):
    for a, c in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(b); t.SetStart(P(*a)); t.SetEnd(P(*c)); t.SetWidth(MM(w)); t.SetLayer(layer); t.SetNet(net(n)); b.Add(t)
def via(n, x, y):
    v = pcbnew.PCB_VIA(b); v.SetPosition(P(x, y)); v.SetWidth(MM(0.45)); v.SetDrill(MM(0.3)); v.SetNet(net(n)); b.Add(v)

# old routing that the new nets / parts replace
print('removed XTAL tracks', rm(lambda t: t.GetNetname() in ('XTAL_P', 'XTAL_N')))
print('removed CHRG_N at pin 27', rm(lambda t: t.GetNetname() == 'CHRG_N' and near(t, 1.27, -6.70, 0.15)))
print('removed GND over the crystal', rm(lambda t: t.GetNetname() == 'GND' and any(near(t, x, y, 0.03) for x, y in
      ((3.60, -2.55), (3.70, -2.80), (4.05, -3.30)))))
print('removed VCHG via + its stubs', rm(lambda t: t.GetNetname() == 'VCHG' and near(t, 5.34, -2.86, 0.1)))
# pad nets (match the schematic)
pad('Y1', '3').SetNet(net('XTAL_P')); pad('Y1', '1').SetNet(net('XTAL_N'))
p27, p5 = pad('U1', '27'), pad('U1', '5')
old5 = p5.GetNetname()
p27.SetNet(net('unconnected-(U1-U0RXD-Pad27)')); p5.SetNet(net('CHRG_N'))
for t in ALL:                                      # pin 5's fan-out stub + via carry CHRG_N now
    if t.m_Uuid.AsString() not in GONE and t.GetNetname() == old5: t.SetNet(net('CHRG_N'))
# C12 upright between the crystal and the RF feed, pad 1 (XTAL_P) on top
c12 = b.FindFootprintByReference('C12'); c12.SetPosition(P(5.45, -3.40)); c12.SetOrientationDegrees(90)
if pcbnew.ToMM(pad('C12', '1').GetPosition().y) > pcbnew.ToMM(pad('C12', '2').GetPosition().y):   # pad 1 must be the upper one
    c12.SetOrientationDegrees(270)
# (VCHG is left open here and re-routed by try.sh VCHG: its old via sat where C12 goes)
# XTAL_P: pin 30 -> crystal pad 3, then over the crystal -> C12 pad 1
trk('XTAL_P', [(1.67, -5.20), (1.95, -4.92), (1.95, -4.25), (2.30, -4.00)])
trk('XTAL_P', [(2.70, -3.00), (2.70, -2.70), (5.45, -2.70), (5.45, -2.92)])
trk('GND', [(5.45, -3.88), (4.90, -3.88)])          # C12 pad 2 -> crystal GND pad 2
# XTAL_N: pin 29 -> under crystal pad 4 -> pad 1 -> C13 pad 1
trk('XTAL_N', [(1.67, -5.70), (1.85, -5.88), (1.85, -6.56), (2.03, -6.74), (4.40, -6.74), (4.40, -6.30)])
trk('XTAL_N', [(4.40, -6.74), (4.55, -7.14)])
pad('C12', '2').SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)   # too small for two thermal spokes
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
pcbnew.SaveBoard(sys.argv[2], b)
print('C12 pads:', [(p.GetNumber(), p.GetNetname(), round(pcbnew.ToMM(p.GetPosition().x) - 100, 2), round(100 - pcbnew.ToMM(p.GetPosition().y), 2)) for p in c12.Pads()])

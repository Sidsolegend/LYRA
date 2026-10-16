# R31: 10k pull-up CHRG_N -> 3V3 (see gen_sch.py: TP4054 keeps a weak pull-down after charging
# ends; without it GPIO20 can read 'charging' forever). 0402 above-left of U5, via into the In2 3V3 fill.
import pcbnew, sys
MM, TO = pcbnew.FromMM, pcbnew.ToMM
V = lambda x, y: pcbnew.VECTOR2I(MM(x), MM(y))
pcb = sys.argv[1] if len(sys.argv) > 1 else 'lyra_ring.kicad_pcb'
b = pcbnew.LoadBoard(pcb)
if b.FindFootprintByReference('R31'): raise SystemExit('R31 already placed')
lib = '/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints/Resistor_SMD.pretty'
fp = pcbnew.FootprintLoad(lib, 'R_0402_1005Metric')
fp.SetFPID(pcbnew.LIB_ID('Resistor_SMD', 'R_0402_1005Metric'))
fp.SetReference('R31'); fp.SetValue('10k')
fp.SetField('LCSC', 'C25744') if hasattr(fp, 'SetField') else None
b.Add(fp)
fp.SetPosition(V(90.7, 87.25))   # courtyard clear of U5 (x>=91.78) and C31 (y>=87.97); fp.SetOrientationDegrees(0)
nets = {'1': '3V3', '2': 'CHRG_N'}
for p in fp.Pads(): p.SetNet(b.FindNet(nets[p.GetNumber()]))
m = {pcbnew.F_SilkS: pcbnew.F_Fab}
for t in list(fp.GetFields()) + list(fp.GraphicalItems()):
    if t.GetLayer() in m: t.SetLayer(m[t.GetLayer()])
p1 = [p for p in fp.Pads() if p.GetNumber() == '1'][0]; p2 = [p for p in fp.Pads() if p.GetNumber() == '2'][0]
print('R31 pads', TO(p1.GetX()), TO(p1.GetY()), TO(p2.GetX()), TO(p2.GetY()))
def trk(net, a, c, w):
    t = pcbnew.PCB_TRACK(b); t.SetStart(V(*a)); t.SetEnd(V(*c)); t.SetWidth(MM(w)); t.SetLayer(pcbnew.F_Cu); t.SetNet(b.FindNet(net)); b.Add(t)
v = pcbnew.PCB_VIA(b); v.SetPosition(V(89.6, 87.25)); v.SetWidth(MM(0.5)); v.SetDrill(MM(0.3)); v.SetNet(b.FindNet('3V3')); b.Add(v)
trk('3V3', (89.6, 87.25), (TO(p1.GetX()), TO(p1.GetY())), 0.2)
u5 = [p for p in b.FindFootprintByReference('U5').Pads() if p.GetNumber() == '1'][0]
trk('CHRG_N', (TO(p2.GetX()), TO(p2.GetY())), (TO(u5.GetX()), TO(u5.GetY()) - 0.2), 0.13)
pcbnew.ZONE_FILLER(b).Fill(b.Zones()); pcbnew.SaveBoard(pcb, b)

# LYRA ring v2 lens disc PCB - run with KiCad's bundled Python (see gen_pcb.py).
# A round 0.6 mm board glued in the recess under the lens gem (build_ring.py: TONGUE_R, DISC_T).
#   top (faces the lens): green LED in the centre (sits in the lens's LED pocket) + two half-ring touch
#                         pads (copper under solder mask: the lens plastic is the only dielectric)
#   bottom (faces the island): 4 landing pads for the island's pogo pins P1-P4 (gen_pcb.py PLACE)
# Pins and pads share ring-view coordinates (x across, y along the finger, looking down), so every
# landing pad sits exactly over its pogo pin. Hand-routed here; no schematic (5 nets).
import os, sys, math, json, ast
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import pcbnew
MM = pcbnew.FromMM
CX, CY = 100.0, 100.0
def P(x, y): return pcbnew.VECTOR2I(MM(CX + x), MM(CY - y))
ISLAND = json.load(open(os.path.join(HERE, '..', 'out', 'island.json')))
R = ISLAND['disc_r']                                   # disc radius
src = open(os.path.join(HERE, 'gen_pcb.py')).read()
PLACE = next(eval(compile(ast.Expression(n.value), 'PLACE', 'eval'), {'ISLAND': ISLAND})
             for n in ast.parse(src).body if isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '') == 'PLACE')
PINS = {'TPAD_L': PLACE['P1'][:2], 'TPAD_R': PLACE['P2'][:2], 'LED_A': PLACE['P3'][:2], 'GND': PLACE['P4'][:2]}
R0, R1, GAP = 2.1, R - 0.35, 0.8                        # touch half rings: inner / outer radius, centre gap
LAND_D = 1.4                                           # landing pad: plunger 0.9 mm + 0.25 placement tolerance
OUT = os.path.join(HERE, 'lyra_disc.kicad_pcb')
FPL = '/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints/'

board = pcbnew.BOARD()
ds = board.GetDesignSettings(); ds.SetCopperLayerCount(4); ds.SetBoardThickness(MM(0.6))
ds.m_MinClearance = MM(0.1); ds.m_TrackMinWidth = MM(0.1); ds.m_CopperEdgeClearance = MM(0.25)
ds.m_MinThroughDrill = MM(0.2); ds.m_ViasMinSize = MM(0.4)
nets = {}
def net(n):
    if n not in nets:
        x = pcbnew.NETINFO_ITEM(board, n); board.Add(x); nets[n] = x
    return nets[n]

c = pcbnew.PCB_SHAPE(board); c.SetShape(pcbnew.SHAPE_T_CIRCLE); c.SetCenter(P(0, 0)); c.SetEnd(P(R, 0))
c.SetLayer(pcbnew.Edge_Cuts); c.SetWidth(MM(0.1)); board.Add(c)

def fp_new(ref, val):
    f = pcbnew.FOOTPRINT(board); f.SetReference(ref); f.SetValue(val); board.Add(f)
    f.Reference().SetVisible(False); f.Value().SetVisible(False); return f

# LED (0805 along y, cathode pad 1 at -y) from the KiCad library, LCSC part for JLC
led = pcbnew.FootprintLoad(FPL + 'LED_SMD.pretty', 'LED_0805_2012Metric')
led.SetReference('LED1'); led.SetValue('KT-0805G green')
try: led.SetField('LCSC', 'C2297')
except Exception: pass
board.Add(led); led.SetPosition(P(0, 0)); led.SetOrientationDegrees(90)
for g in [g for g in led.GraphicalItems() if g.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS)]:   # no silkscreen (under the lens)
    led.Remove(g)
led.Reference().SetVisible(False)
for p in led.Pads(): p.SetNet(net('GND' if p.GetNumber() == '1' else 'LED_A'))

# touch half rings (top copper, mask-covered)
for side, n in ((-1, 'TPAD_L'), (1, 'TPAD_R')):
    f = fp_new('TP_T' + ('L' if side < 0 else 'R'), n)
    f.SetAttributes(pcbnew.FP_EXCLUDE_FROM_POS_FILES | pcbnew.FP_EXCLUDE_FROM_BOM)
    pad = pcbnew.PAD(f); pad.SetNumber('1'); pad.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
    pad.SetShape(pcbnew.F_Cu, pcbnew.PAD_SHAPE_CUSTOM); pad.SetAnchorPadShape(pcbnew.F_Cu, pcbnew.PAD_SHAPE_CIRCLE)
    pad.SetSize(pcbnew.F_Cu, pcbnew.VECTOR2I(MM(0.5), MM(0.5)))
    pts = [(side * R1 * math.cos(t), R1 * math.sin(t)) for t in [-math.pi / 2 + math.pi * i / 40 for i in range(41)]]
    pts += [(side * R0 * math.cos(t), R0 * math.sin(t)) for t in [math.pi / 2 - math.pi * i / 40 for i in range(41)]]
    pts = [(x if abs(x) >= GAP / 2 else side * GAP / 2, y) for x, y in pts]
    ax = side * (R0 + R1) / 2
    poly = pcbnew.VECTOR_VECTOR2I()
    for x, y in pts: poly.append(pcbnew.VECTOR2I(MM(x - ax), MM(-y)))
    pad.AddPrimitivePoly(pcbnew.F_Cu, poly, 0, True)
    ls = pcbnew.LSET(); ls.AddLayer(pcbnew.F_Cu); pad.SetLayerSet(ls); pad.SetNet(net(n)); f.Add(pad)
    f.SetPosition(P(ax, 0))

# landing pads (bottom), each with a via up
def track(a, b, n, layer, w=0.2):
    t = pcbnew.PCB_TRACK(board); t.SetStart(a); t.SetEnd(b); t.SetWidth(MM(w)); t.SetLayer(layer); t.SetNet(net(n)); board.Add(t)
def via(p, n):
    v = pcbnew.PCB_VIA(board); v.SetPosition(p); v.SetWidth(MM(0.45)); v.SetDrill(MM(0.2)); v.SetNet(net(n)); board.Add(v)
for i, (n, (x, y)) in enumerate(PINS.items()):
    f = fp_new('LP%d' % (i + 1), n); f.SetAttributes(pcbnew.FP_EXCLUDE_FROM_POS_FILES | pcbnew.FP_EXCLUDE_FROM_BOM)
    pad = pcbnew.PAD(f); pad.SetNumber('1'); pad.SetAttribute(pcbnew.PAD_ATTRIB_SMD); pad.SetShape(pcbnew.PAD_SHAPE_CIRCLE)
    pad.SetSize(pcbnew.VECTOR2I(MM(LAND_D), MM(LAND_D)))
    ls = pcbnew.LSET(); ls.AddLayer(pcbnew.F_Cu); ls.AddLayer(pcbnew.F_Mask); pad.SetLayerSet(ls); pad.SetNet(net(n)); f.Add(pad)
    board.Add(f) if False else None
    f.SetPosition(P(x, y)); f.SetLayerAndFlip(pcbnew.B_Cu)
    if n in ('TPAD_L', 'TPAD_R'):          # pad sits under its own half ring: via straight up into it
        via(P(x, y), n)
    else:                                  # LED nets: bottom-copper trace to a via beside the LED (inside the clear
        lp = next(p for p in led.Pads() if p.GetNetname() == n).GetPosition()   # centre, so no via pierces a ring)
        vpos = pcbnew.VECTOR2I(lp.x + MM(1.25 if n == 'LED_A' else -1.25), lp.y)   # vias on opposite sides of the LED
        track(P(x, y), vpos, n, pcbnew.B_Cu); via(vpos, n); track(vpos, lp, n, pcbnew.F_Cu)
pcbnew.SaveBoard(OUT, board)
print('saved', OUT, '| disc R %.2f, landing pads at %s' % (R, PINS))

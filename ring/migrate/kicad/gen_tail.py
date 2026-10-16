# LYRA ring v2 flex tail - run with KiCad's bundled Python (see gen_pcb.py). No parts: copper + coverlay.
# The tail is a straight strip because every fold in its path runs along y (build_ring.py):
#   island ledge (pads up, clamped by the island) -> down the motor pocket's inner wall -> across the
#   pocket floor under the motor's spring contacts -> down the channel in the band's side wall ->
#   groove in the bore (under the liner) -> cell tabs at the palm.
# Unfolded coordinates: s along the strip (KiCad x) from the island end, w = ring y (KiCad -y).
# Every pad is on the SAME face (F.Cu): that face points up on the ledge and the floor and outward in
# the groove, i.e. toward the island pads, the motor contacts and the cell tabs.
# Order as 1-layer (or 2-layer) flex, 0.1 mm PI; 0.2 mm FR4 stiffener behind the island-end pads and
# behind the motor pads (s ranges printed below); gold (ENIG) pads.
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__))
import pcbnew
MM = pcbnew.FromMM
ISL = json.load(open(os.path.join(HERE, '..', 'out', 'island.json')))
SEG, TY, W = ISL['tail_seg'], ISL['tail_y'], ISL['tail_w']
L = sum(SEG.values())
s_floor = SEG['ledge'] + SEG['drop']                     # floor segment starts at the pocket's inner wall
X_WALL = ISL['motor_pocket'][0]
mx = ISL['motor_x']; mc = (mx[0] + mx[1]) / 2
MCY = ISL['motor_contact_y']
CX, CY = 100.0, 100.0
def P(s, w): return pcbnew.VECTOR2I(MM(CX + s), MM(CY - w))
OUT = os.path.join(HERE, 'lyra_tail.kicad_pcb')

w0, w1 = TY - W / 2, TY + W / 2
FLARE_S = L - SEG['cell'] - 1.0                          # strip widens under the cell tabs
W_FLARE = -2.5
board = pcbnew.BOARD()
ds = board.GetDesignSettings(); ds.SetCopperLayerCount(2); ds.SetBoardThickness(MM(0.11))
ds.m_MinClearance = MM(0.1); ds.m_TrackMinWidth = MM(0.1); ds.m_CopperEdgeClearance = MM(0.2)
nets = {}
def net(n):
    if n not in nets:
        x = pcbnew.NETINFO_ITEM(board, n); board.Add(x); nets[n] = x
    return nets[n]
outline = [(0, w0), (FLARE_S, w0), (FLARE_S + 0.8, W_FLARE), (L, W_FLARE), (L, w1), (0, w1)]
for (a, b), (c, d) in zip(outline, outline[1:] + outline[:1]):
    e = pcbnew.PCB_SHAPE(board); e.SetShape(pcbnew.SHAPE_T_SEGMENT); e.SetStart(P(a, b)); e.SetEnd(P(c, d))
    e.SetLayer(pcbnew.Edge_Cuts); e.SetWidth(MM(0.1)); board.Add(e)

def pad(ref, n, s, w, size):
    f = pcbnew.FOOTPRINT(board); f.SetReference(ref); f.SetValue(n); board.Add(f)
    f.SetAttributes(pcbnew.FP_EXCLUDE_FROM_POS_FILES | pcbnew.FP_EXCLUDE_FROM_BOM)
    p = pcbnew.PAD(f); p.SetNumber('1'); p.SetAttribute(pcbnew.PAD_ATTRIB_SMD); p.SetShape(pcbnew.PAD_SHAPE_ROUNDRECT)
    p.SetRoundRectRadiusRatio(0.2); p.SetSize(pcbnew.VECTOR2I(MM(size[0]), MM(size[1])))
    ls = pcbnew.LSET(); ls.AddLayer(pcbnew.F_Cu); ls.AddLayer(pcbnew.F_Mask); p.SetLayerSet(ls); p.SetNet(net(n)); f.Add(p)
    f.SetPosition(P(s, w)); f.Reference().SetVisible(False); f.Value().SetVisible(False)
    return (s, w)

def trk(pts, n, w=0.3):
    for (a, b), (c, d) in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(board); t.SetStart(P(a, b)); t.SetEnd(P(c, d)); t.SetWidth(MM(w))
        t.SetLayer(pcbnew.F_Cu); t.SetNet(net(n)); board.Add(t)

# island end: island pads at x = 4.35 (ring)
S_ISL = 0.6                                              # tip 0.6 mm before the island pads
gnd0 = pad('TG', 'GND', S_ISL, TY - 1.3, (0.7, 0.9))
vb0 = pad('TV', 'VBAT', S_ISL, TY, (0.7, 0.9))
mn0 = pad('TM', 'MOTOR_N', S_ISL, TY + 1.3, (0.7, 0.9))
# motor springs: contact pads 1.9 wide, 0.8 apart (centres +-1.35 from the motor axis), on the floor
c_hi = min(MCY[1], TY + W / 2 - 0.25)                     # keep 0.25 mm of strip outside the pads
mcw = (MCY[0] + c_hi) / 2; mch = c_hi - MCY[0]
s_mn = s_floor + (mc - 1.35 - X_WALL); s_mv = s_floor + (mc + 1.35 - X_WALL)
mn1 = pad('MM', 'MOTOR_N', s_mn, mcw, (1.9, mch))
mv1 = pad('MV', 'VBAT', s_mv, mcw, (1.9, mch))
# cell tabs (position depends on the cell you buy: + at w 2.0, - at w -1.0 here)
S_CELL = L - SEG['cell'] / 2
cp = pad('C+', 'VBAT', S_CELL, 2.0, (2.0, 1.6))
cn = pad('C-', 'GND', S_CELL, -1.0, (2.0, 1.6))
# traces: three lanes; MOTOR_N ends at the first motor pad, VBAT passes under it to the second and on to C+
trk([mn0, (s_mn, TY + 1.3), (s_mn, mcw)], 'MOTOR_N')
trk([vb0, (s_mv, TY), mv1], 'VBAT'); trk([(s_mv, TY), (S_CELL - 1.4, TY), (S_CELL - 1.4, 2.0), cp], 'VBAT')
trk([gnd0, (FLARE_S + 1.1, TY - 1.3), (FLARE_S + 1.1, -1.0), cn], 'GND')
pcbnew.SaveBoard(OUT, board)
print('saved %s: %.1f x %.1f mm strip (flare to w=%.1f at the cell)' % (OUT, L, W, W_FLARE))
print('stiffeners (0.2 mm FR4, back face): s 0..1.2 (island end), s %.1f..%.1f (motor pads)' % (s_mn - 1.2, s_mv + 1.2))
print('segment lengths:', {k: round(v, 2) for k, v in SEG.items()})

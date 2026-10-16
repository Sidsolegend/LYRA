# LYRA ring v1.5 PCB generator (HBO face board, battery under it) - run with KiCad's bundled Python:
#   /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 gen_pcb.py
# Builds lyra_ring.kicad_pcb from gen_sch.PARTS: outline (from ../out/island.json, written by
# ../build_ring.py), parts on BOTH sides (place.json from legalize.py, else PLACE below), antenna
# keep-out, pre-routed RF feed, bare pads (charge rods, flex tail, programming). Routing: route.py.
#
# Coordinates are "ring view" mm: x across the finger, y along it, looking DOWN on the top side
# (top side faces the frame / lens; bottom side faces the finger). KiCad's y points down: P() flips.
import sys, os, math, json
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pcbnew
import gen_sch

FPL = '/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints/'
OUT = os.path.join(HERE, 'lyra_ring.kicad_pcb')
ISLAND = json.load(open(os.path.join(HERE, '..', 'out', 'A', 'board.json')))
BC_X = ISLAND['bc'][0]
CX, CY = 100.0, 100.0
BOARD_T = 1.0
MM = pcbnew.FromMM

def P(x, y):
    return pcbnew.VECTOR2I(MM(CX + x), MM(CY - y))

# ---------------------------------------------------------------- placement intent (x, y, rot, side)
# Board = the HBO face outline inset by the wall (../out/A/board.json): two 3 mm bars at |y| > 6.5 and a
# narrower middle (the logo's crescent cut-outs). Lens + LED + touch pads in the centre (r <= TOUCH_R1).
# legalize.py moves each part the least distance to a legal spot (outline, courtyards, keep-outs, the
# touch pads on top; battery / motor pockets on the bottom) and may flip a part to the other side.
ANT_KEEPOUT = (5.55, 9.9, -9.7, -5.4)            # x0, x1, y0, y1: antenna corner (bottom-right), no copper pour / vias
FEED_X = 6.8                                    # tracks allowed left of this inside the keep-out (RF feed)
FEED_Y = -2.2                                   # RF feed: up from U1 pin 1 to this y, right through L3, down to the antenna
FEED_XD = 6.0                                   # x of the feed's way down to the antenna (= its feed pad)
PLACE = {
    # RF + MCU: ESP32 bottom-centre (0.7 mm off the bottom edge so pins 17/18 can escape under it), rot 270 (NC flash side 17-24 on the bottom edge; RF/VDD3P3/touch pins up,
    # strapping/I2C/PWM pins left, XTAL/USB/VDDA right), crystal at its right, antenna in the bottom-right corner
    'U1': (BC_X - 1.2, -5.95, 270, 'top'), 'Y1': (3.55, -4.75, 90, 'top'), 'C12': (5.45, -3.18, 270, 'top'), 'C13': (4.55, -7.3, 90, 'top'),
    'AE1': (7.45, -8.25, 0, 'top'), 'L3': (3.5, FEED_Y, 0, 'top'),
    # lens: LED just below the centre, touch pads in the upper half (drawn by gen_pcb from place.json)
    'LED1': (BC_X, -1.0, 0, 'top'), 'R50': (-2.4, -1.4, 90, 'top'),
    # ESP32 support (top, 0402 / 0603 / 0805)
    'C2': (-0.6, -2.6, 0, 'top'), 'C1': (-1.9, -2.2, 0, 'top'),
    'C5': (-4.6, -4.6, 90, 'top'), 'C6': (-7.45, -8.85, 0, 'top'), 'C7': (-5.35, -8.85, 0, 'top'),
    'C3': (2.9, -4.0, 90, 'top'), 'C4': (2.0, -3.6, 0, 'top'),
    'R1': (-6.2, -3.8, 90, 'top'), 'C11': (-7.4, -3.8, 90, 'top'), 'R2': (-6.2, -6.2, 90, 'top'), 'R3': (-7.4, -6.2, 90, 'top'),
    # IMU (top-right corner) + I2C pull-ups
    'U2': (-6.4, 7.6, 0, 'top'), 'C16': (-3.9, 7.8, 90, 'top'), 'C17': (-8.6, 5.8, 90, 'top'), 'R8': (-6.6, 4.4, 90, 'top'), 'R9': (-5.6, 4.4, 90, 'top'),
    # touch chips in the side strips, next to their half rings
    'U3': (-6.2, 1.0, 0, 'top'), 'C51': (-4.4, 5.6, 0, 'top'),
    # battery sense (top)
    'R32': (5.4, 7.2, 0, 'top'), 'C33': (7.0, 7.7, 90, 'top'), 'R33': (5.4, 8.2, 0, 'top'),
    # HAND-SOLDERED (bottom, 0805 / SOT-23 / SOD-323): charger + reverse diode by the charge pads (top bar),
    # LDO + reservoir caps and the motor driver in the bottom bar / left strip
    'D2': (-7.4, 1.8, 90, 'bottom'), 'U5': (0.0, 7.55, 0, 'bottom'), 'C30': (-7.4, -1.4, 90, 'bottom'), 'R30': (-1.6, 6.0, 0, 'top'), 'R31': (2.2, 4.6, 0, 'top'), 'C31': (5.85, 7.25, 90, 'bottom'),
    'U6': (2.6, 4.9, 0, 'top'), 'C32': (-4.4, 4.6, 0, 'top'), 'C8': (1.6, 5.8, 0, 'top'),
    'Q1': (6.8, -3.6, 0, 'top'), 'R40': (4.6, -1.0, 90, 'top'), 'R41': (5.4, -1.0, 90, 'top'), 'D1': (7.4, -0.4, 90, 'top'),
}
FIXED = {'U1', 'Y1', 'AE1', 'L3', 'LED1', 'C12'}   # C12: XTAL_P load cap between the crystal and the RF feed (y -3.18: XTAL_P pad 0.25 mm from Y1's GND pad)
TOUCH_ZONE = ISLAND['touch_zone']             # both pads (upper half of the lens window), split at x = BC_X
PRIORITY = ['C12', 'C13', 'C6', 'C7', 'C2', 'C4', 'C5', 'C1', 'C3', 'U3', 'U2', 'C16', 'C17', 'C51', 'R1', 'C11',
            'U5', 'U6', 'D2', 'Q1', 'C30', 'C31', 'C32', 'C8']
# bottom-side bare pads (no assembly cost): (x, y, diameter)
BOTTOM_PADS = {
    'TP_CHGP': (ISLAND['charge'][1][0], ISLAND['charge'][1][1], 2.0), 'TP_CHGN': (ISLAND['charge'][0][0], ISLAND['charge'][0][1], 2.0),
    'TP_BP': (-7.45, -1.3, 1.2), 'TP_BN': (-7.45, 4.4, 1.2),       # battery wires: left strip, by the cell's tab end (tabs to the left)
    'TP_MP': (8.0, 6.6, 1.5), 'TP_MN': (8.0, 8.2, 1.5),        # motor wires: top bar's right end, by the motor pocket's +y end
    # programming pads UNDER the battery: flash the board before the cell goes in (kapton tape over them)
    'TP_3V3': (BC_X - 3.9, -1.2, 1.0), 'TP_GND': (BC_X - 2.35, -1.2, 1.0), 'TP_USB_DP': (BC_X - 0.8, -1.2, 1.0),
    'TP_USB_DN': (BC_X + 0.75, -1.2, 1.0), 'TP_EN': (BC_X + 2.3, -1.2, 1.0), 'TP_BOOT': (BC_X + 3.85, -1.2, 1.0),
}
TOUCH = {'TP_TL': -1}                           # one pad over the whole lens (swipe dropped)
TOUCH_GAP = 0.9                                # gap between the left and right pads
TAIL_PAD = (0.7, 1.1)

def touch_poly_fp(board, ref, net, pts):
    """touch pad = top copper polygon (half ring, clipped by legalize.py round intruding parts), no mask opening"""
    fp = pcbnew.FOOTPRINT(board); fp.SetReference(ref); fp.SetValue('touch ' + ref[-1])
    fp.SetFPID(pcbnew.LIB_ID('lyra', 'TouchHalfRing_' + ref[-1]))
    fp.SetPath(pcbnew.KIID_PATH('/' + gen_sch.U('sym', ref)))
    fp.SetAttributes(pcbnew.FP_EXCLUDE_FROM_POS_FILES | pcbnew.FP_EXCLUDE_FROM_BOM)
    ax = sum(p[0] for p in pts[:-1]) / (len(pts) - 1); ay = sum(p[1] for p in pts[:-1]) / (len(pts) - 1)   # (pads are convex)
    pad = pcbnew.PAD(fp); pad.SetNumber('1'); pad.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
    pad.SetShape(pcbnew.F_Cu, pcbnew.PAD_SHAPE_CUSTOM); pad.SetAnchorPadShape(pcbnew.F_Cu, pcbnew.PAD_SHAPE_CIRCLE)
    pad.SetSize(pcbnew.F_Cu, pcbnew.VECTOR2I(MM(0.5), MM(0.5)))
    poly = pcbnew.VECTOR_VECTOR2I()
    for x, y in pts[:-1]: poly.append(pcbnew.VECTOR2I(MM(x - ax), MM(-(y - ay))))
    pad.AddPrimitivePoly(pcbnew.F_Cu, poly, 0, True)
    ls = pcbnew.LSET(); ls.AddLayer(pcbnew.F_Cu); pad.SetLayerSet(ls)
    pad.SetNet(net); fp.Add(pad)
    fp.SetPosition(P(ax, ay)); fp.Reference().SetVisible(False); fp.Value().SetVisible(False)
    return fp


def add_outline(board):
    pts = []
    for x, y in ISLAND['board']:                   # drop points closer than 0.05 mm (KiCad: 'malformed outline')
        if not pts or math.hypot(x - pts[-1][0], y - pts[-1][1]) > 0.05: pts.append((x, y))
    if math.hypot(pts[0][0] - pts[-1][0], pts[0][1] - pts[-1][1]) < 0.05: pts.pop()
    for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]):
        if math.hypot(x1 - x2, y1 - y2) < 1e-4: continue
        s = pcbnew.PCB_SHAPE(board); s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(P(x1, y1)); s.SetEnd(P(x2, y2)); s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(MM(0.1))
        board.Add(s)


def bare_pad_fp(board, ref, net, x, y, dia, size=None):
    fp = pcbnew.FOOTPRINT(board); fp.SetReference(ref); fp.SetValue(net.GetNetname())
    fp.SetFPID(pcbnew.LIB_ID('lyra', 'BarePad_' + ('%.1fx%.1f' % size if size else 'D%.1f' % dia)))
    fp.SetPath(pcbnew.KIID_PATH('/' + gen_sch.U('sym', ref)))
    fp.SetAttributes(pcbnew.FP_EXCLUDE_FROM_POS_FILES | pcbnew.FP_EXCLUDE_FROM_BOM)
    pad = pcbnew.PAD(fp); pad.SetNumber('1'); pad.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
    if size: pad.SetShape(pcbnew.PAD_SHAPE_ROUNDRECT); pad.SetSize(pcbnew.VECTOR2I(MM(size[0]), MM(size[1]))); pad.SetRoundRectRadiusRatio(0.2)
    else: pad.SetShape(pcbnew.PAD_SHAPE_CIRCLE); pad.SetSize(pcbnew.VECTOR2I(MM(dia), MM(dia)))
    ls = pcbnew.LSET(); ls.AddLayer(pcbnew.F_Cu); ls.AddLayer(pcbnew.F_Mask)   # built on top, flipped below
    pad.SetLayerSet(ls); pad.SetNet(net); fp.Add(pad)
    fp.SetPosition(P(x, y)); fp.SetLayerAndFlip(pcbnew.B_Cu)
    fp.Reference().SetVisible(False); fp.Value().SetVisible(False)
    return fp


def rule_area(board, name, x0, x1, y0, y1, tracks=True, vias=True, pour=True,
              layers=(pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu)):
    z = pcbnew.ZONE(board); z.SetIsRuleArea(True); z.SetZoneName(name)
    ls = pcbnew.LSET()
    for l in layers: ls.AddLayer(l)
    z.SetLayerSet(ls)
    z.SetDoNotAllowTracks(tracks); z.SetDoNotAllowVias(vias); z.SetDoNotAllowZoneFills(pour)
    z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
    o = z.Outline(); o.NewOutline()
    for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)): o.Append(P(x, y))
    board.Add(z)


def rule_poly(board, name, polys, tracks=True, vias=True, pour=True,
              layers=(pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu)):
    # one rule area per polygon: a KiCad zone keeps only its first outline
    for i, pts in enumerate(polys):
        z = pcbnew.ZONE(board); z.SetIsRuleArea(True); z.SetZoneName('%s_%d' % (name, i))
        ls = pcbnew.LSET()
        for l in layers: ls.AddLayer(l)
        z.SetLayerSet(ls)
        z.SetDoNotAllowTracks(tracks); z.SetDoNotAllowVias(vias); z.SetDoNotAllowZoneFills(pour)
        z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
        o = z.Outline(); o.NewOutline()
        for x, y in pts: o.Append(P(x, y))
        board.Add(z)


def track(board, a, b, net, w=0.13, layer=pcbnew.F_Cu):
    t = pcbnew.PCB_TRACK(board); t.SetStart(a); t.SetEnd(b); t.SetWidth(MM(w)); t.SetLayer(layer)
    t.SetNet(net); t.SetLocked(True); board.Add(t)


def pad_of(board, ref, num):
    return next(p for p in board.FindFootprintByReference(ref).Pads() if p.GetNumber() == num)


def build():
    board = pcbnew.BOARD()
    ds = board.GetDesignSettings()
    ds.SetCopperLayerCount(4)                    # F signals+parts | In1 GND plane | In2 signals | B signals+parts
    ds.SetBoardThickness(MM(BOARD_T))
    nc = ds.m_NetSettings.GetDefaultNetclass()
    nc.SetClearance(MM(0.1)); nc.SetTrackWidth(MM(0.1)); nc.SetViaDiameter(MM(0.45)); nc.SetViaDrill(MM(0.3))
    ds.m_MinClearance = MM(0.09); ds.m_TrackMinWidth = MM(0.09)          # JLC 4-layer: 3.5 mil
    ds.m_MinThroughDrill = MM(0.3); ds.m_ViasMinAnnularWidth = MM(0.075); ds.m_CopperEdgeClearance = MM(0.25); ds.m_HoleToHoleMin = MM(0.25)
    ds.m_ViasMinSize = MM(0.4)
    pc = pcbnew.NETCLASS('Power')
    pc.SetClearance(MM(0.1)); pc.SetTrackWidth(MM(0.2)); pc.SetViaDiameter(MM(0.45)); pc.SetViaDrill(MM(0.3))
    ds.m_NetSettings.SetNetclass('Power', pc)
    for n in ('VBAT', '3V3', 'VCHG', 'CHG_IN', 'MOTOR_N'):
        ds.m_NetSettings.SetNetclassPatternAssignment(n, 'Power')
    nets = {}
    def net(name):
        if name not in nets:
            n = pcbnew.NETINFO_ITEM(board, name); board.Add(n); nets[name] = n
        return nets[name]

    add_outline(board)
    place = dict(PLACE); TOUCH_POLY = {}; TOUCH_KEEP = {}
    lp = os.path.join(HERE, 'place.json')
    if os.path.exists(lp):
        _pj = json.load(open(lp)); TOUCH_POLY.update(_pj.get('_touch', {})); TOUCH_KEEP.update(_pj.get('_touch_keep', {}))
        place.update({k: tuple(v) for k, v in _pj.items() if not k.startswith('_')})
    for ref, lib, sym, val, fp_id, lcsc, pinnets, dnp in gen_sch.PARTS:
        if ref in TOUCH:
            board.Add(touch_poly_fp(board, ref, net(pinnets['1']), TOUCH_POLY[ref])); continue
        if ref in BOTTOM_PADS:
            x, y, d = BOTTOM_PADS[ref]
            board.Add(bare_pad_fp(board, ref, net(pinnets['1']), x, y, d, None if d else TAIL_PAD)); continue
        if ref not in place: raise SystemExit(f'no placement for {ref}')
        x, y, rot, side = place[ref]
        libname, fpname = fp_id.split(':')
        fp = pcbnew.FootprintLoad(os.path.join(HERE, 'lyra.pretty') if libname == 'lyra' else FPL + libname + '.pretty', fpname)
        fp.SetReference(ref); fp.SetValue(val); fp.SetFPID(pcbnew.LIB_ID(libname, fpname))
        fp.SetPath(pcbnew.KIID_PATH('/' + gen_sch.U('sym', ref)))
        try: fp.SetField('LCSC', lcsc)
        except Exception: pass
        for pad in fp.Pads():
            n = pinnets.get(pad.GetNumber())
            if n: pad.SetNet(net(n))
        fp.Value().SetVisible(False)
        board.Add(fp)                               # flip only once it belongs to the board (else KiCad segfaults)
        fp.SetPosition(P(x, y)); fp.SetOrientationDegrees(rot)
        if side == 'bottom': fp.SetLayerAndFlip(pcbnew.B_Cu)

    # antenna keep-out: no pour / vias anywhere in it; no tracks except the feed corridor on the left
    x0, x1, y0, y1 = ANT_KEEPOUT
    rule_area(board, 'ANT_NO_POUR_VIA', x0, x1, y0, y1, tracks=False)
    rule_area(board, 'ANT_NO_TRACK', FEED_X, x1, y0, y1, vias=False, pour=False)
    # touch pads: no copper pour on any layer under / round them (a GND plane there kills touch sensitivity), and
    # no tracks / vias on the inner and bottom layers (a signal under a pad couples straight into it). The TPAD
    # tracks reach their pads on F.Cu from the TTP223s.
    tz = ISLAND['touch_zone']; tx0 = min(p[0] for p in tz) - 0.6; tx1 = max(p[0] for p in tz) + 0.6
    ty0 = min(p[1] for p in tz) - 0.6; ty1 = max(p[1] for p in tz) + 0.6
    if TOUCH_KEEP:                                   # one keep-out per pad (+0.35), from legalize.py
        rule_poly(board, 'TOUCH_NO_POUR', list(TOUCH_KEEP.values()), tracks=False, vias=False, pour=True)
        rule_poly(board, 'TOUCH_NO_TRACK_INNER', list(TOUCH_KEEP.values()), tracks=True, vias=True, pour=True,
                  layers=(pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu))
    else:
        rule_area(board, 'TOUCH_NO_POUR', tx0, tx1, ty0, ty1, tracks=False, vias=False, pour=True)
        rule_area(board, 'TOUCH_NO_TRACK_INNER', tx0, tx1, ty0, ty1, tracks=True, vias=True, pour=True,
                  layers=(pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu))
    # RF feed, pre-routed and locked (top layer over the In1 GND plane): U1 pin 1 up to FEED_Y, right through
    # L3, then along FEED_Y to FEED_XD, down to the antenna's feed pad
    rf, l3a, l3b, ae = pad_of(board, 'U1', '1'), pad_of(board, 'L3', '1'), pad_of(board, 'L3', '2'), pad_of(board, 'AE1', '1')
    a = rf.GetPosition(); fy = P(0, FEED_Y).y; fx = P(FEED_XD, 0).x
    for p0, p1, n, w in ((a, pcbnew.VECTOR2I(a.x, fy), rf.GetNet(), 0.2), (pcbnew.VECTOR2I(a.x, fy), l3a.GetPosition(), rf.GetNet(), 0.2),
                         (l3b.GetPosition(), pcbnew.VECTOR2I(fx, fy), ae.GetNet(), 0.2),
                         (pcbnew.VECTOR2I(fx, fy), pcbnew.VECTOR2I(fx, ae.GetPosition().y), ae.GetNet(), 0.2),
                         (pcbnew.VECTOR2I(fx, ae.GetPosition().y), ae.GetPosition(), ae.GetNet(), 0.2)):
        if (p0 - p1).EuclideanNorm() > 0: track(board, p0, p1, n, w)
    # ESP32 exposed pad: ground vias to the In1 plane, only where no bottom-side pad sits under them
    ep = pad_of(board, 'U1', '33')
    bottom_pads = [p for f in board.GetFootprints() if f.IsFlipped() for p in f.Pads()]
    for dx in (-1.2, -0.4, 0.4, 1.2):
        for dy in (-1.2, -0.4, 0.4, 1.2):
            pos = pcbnew.VECTOR2I(ep.GetPosition().x + MM(dx), ep.GetPosition().y + MM(dy))
            if any(pcbnew.ToMM((p.GetPosition() - pos).EuclideanNorm()) < 0.55 + pcbnew.ToMM(max(p.GetSize().x, p.GetSize().y)) / 2
                   for p in bottom_pads): continue
            v = pcbnew.PCB_VIA(board); v.SetPosition(pos)
            v.SetWidth(MM(0.45)); v.SetDrill(MM(0.3)); v.SetNet(ep.GetNet()); v.SetLocked(True); board.Add(v)
    # ESP32 fan-out: each crowded signal pin gets a locked stub + via straight out from its side, at the
    # first of several distances whose via clears every bottom-side pad and the other fan-out vias; the
    # router then picks the signal up from the via on In2 / B.Cu (it can't escape a 0.5 mm QFN alone).
    u1 = board.FindFootprintByReference('U1'); c0 = u1.GetPosition()
    _ol = pcbnew.SHAPE_POLY_SET(); board.GetBoardPolygonOutlines(_ol, False)
    FANOUT = ['4', '5', '6', '7', '8', '9', '10', '12', '13', '14', '15', '16', '25', '26', '27']
    vias_done = []
    def clear(pos):
        if not _ol.Contains(pos) or _ol.Outline(0).SquaredDistance(pos, True) < MM(0.55) ** 2: return False
        for p in bottom_pads:
            if pcbnew.ToMM((p.GetPosition() - pos).EuclideanNorm()) < 0.5 + pcbnew.ToMM(max(p.GetSize().x, p.GetSize().y)) / 2: return False
        for q in vias_done:
            if pcbnew.ToMM((q - pos).EuclideanNorm()) < 0.75: return False
        for f in board.GetFootprints():                     # top pads other than U1's own
            if f.IsFlipped() or f.GetReference() == 'U1': continue
            for p in f.Pads():
                if pcbnew.ToMM((p.GetPosition() - pos).EuclideanNorm()) < 0.45 + pcbnew.ToMM(max(p.GetSize().x, p.GetSize().y)) / 2: return False
        return True
    for pad in sorted([p for p in u1.Pads() if p.GetNumber() in FANOUT], key=lambda p: int(p.GetNumber())):
        pp = pad.GetPosition(); dx, dy = pp.x - c0.x, pp.y - c0.y
        ux, uy = (1 if dx > 0 else -1, 0) if abs(dx) > abs(dy) else (0, 1 if dy > 0 else -1)
        for d in ((0.40, 1.05, 1.7) if int(pad.GetNumber()) % 2 else (1.05, 0.40, 1.7)):
            pos = pcbnew.VECTOR2I(int(pp.x + ux * MM(0.4 + d)), int(pp.y + uy * MM(0.4 + d)))
            if clear(pos):
                track(board, pp, pos, pad.GetNet(), 0.1)
                v = pcbnew.PCB_VIA(board); v.SetPosition(pos); v.SetWidth(MM(0.45)); v.SetDrill(MM(0.3))
                v.SetNet(pad.GetNet()); v.SetLocked(True); board.Add(v); vias_done.append(pos); break
        else:
            print('  fan-out: no via spot for U1 pin', pad.GetNumber())
    # NC pins get KiCad's own 'unconnected-(REF-PIN-PadN)' nets (exact schematic parity): names from the netlist
    import re
    netlist = open(os.path.join(HERE, 'lyra_ring.net')).read()
    for m in re.finditer(r'\(name "(unconnected-\([^"]+\))"\)(.{0,400}?)\(ref "([^"]+)"\)\s*\(pin "([^"]+)"', netlist, re.S):
        fpx = board.FindFootprintByReference(m.group(3))
        if fpx:
            for p in fpx.Pads():
                if p.GetNumber() == m.group(4): p.SetNet(net(m.group(1)))
    for fp in board.GetFootprints():
        fp.Reference().SetVisible(False)
        for g in list(fp.GraphicalItems()):       # sealed board: no silkscreen, JLC places from the CPL
            if g.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS): fp.Remove(g)
        for f_ in fp.GetFields():
            if f_.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS): f_.SetLayer(pcbnew.B_Fab if fp.IsFlipped() else pcbnew.F_Fab)
    for txt, ref in (('+', 'TP_CHGP'), ('-', 'TP_CHGN'), ('B+', 'TP_BP'), ('B-', 'TP_BN'), ('M+', 'TP_MP'), ('M-', 'TP_MN')):
        x, y, d = BOTTOM_PADS[ref]
        t = pcbnew.PCB_TEXT(board); t.SetText(txt); t.SetPosition(P(x, y - d / 2 - 0.55)); t.SetLayer(pcbnew.B_SilkS)
        t.SetTextSize(pcbnew.VECTOR2I(MM(0.5), MM(0.5))); t.SetTextThickness(MM(0.08)); t.SetMirrored(True); board.Add(t)
    # In1 = solid GND plane (route.py makes it power-only for Freerouting: it only drops vias into it)
    z = pcbnew.ZONE(board); z.SetLayer(pcbnew.In1_Cu); z.SetNet(net('GND')); z.SetZoneName('PLANE_GND')
    z.SetMinThickness(MM(0.15)); z.SetLocalClearance(MM(0.2)); z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    o = z.Outline(); o.NewOutline()
    for x, y in ((-11, -11), (11, -11), (11, 11), (-11, 11)): o.Append(P(x, y))
    board.Add(z)
    # In2 = solid 3V3 plane (v2): 3V3 reaches ~25 pads on both sides; as traces it never closed
    if os.environ.get('PLANE_3V3', '0') == '1':      # tried 2026-10-11: 32 left (2 signal layers too few)
        z = pcbnew.ZONE(board); z.SetLayer(pcbnew.In2_Cu); z.SetNet(net('3V3')); z.SetZoneName('PLANE_3V3')
        z.SetMinThickness(MM(0.15)); z.SetLocalClearance(MM(0.2)); z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        o = z.Outline(); o.NewOutline()
        for x, y in ((-11, -11), (11, -11), (11, 11), (-11, 11)): o.Append(P(x, y))
        board.Add(z)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    # the LDO's thermal pad is too small for two thermal spokes from the GND fill: connect it solid
    pad_of(board, 'U6', '5').SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
    pcbnew.SaveBoard(OUT, board)
    print('saved', OUT, 'footprints', len(board.GetFootprints()), 'nets', len(nets))
    return board


if __name__ == '__main__':
    build()

# LYRA ring v1 PCB generator - run with KiCad's bundled Python:
#   /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3 gen_pcb.py
# Builds lyra_ring.kicad_pcb from gen_sch.PARTS: outline (20 x 27 mm, frame-post notches),
# placement, nets, antenna keep-out, custom touch / battery / charge / motor / programming pads.
# Routing is done afterwards by route.py (Freerouting) - this file never routes.
#
# Coordinates below are "ring view" mm: origin = board centre, +X right, +Y toward the
# magnet/charge end, looking at the component (top) side. KiCad's y axis points down, so
# P() flips Y. Placement constraints come from ring/pcb_outline.py and ring/build_ring.py.
import sys, os, math, uuid
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pcbnew
import gen_sch

FPL = '/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints/'
OUT = os.path.join(HERE, 'lyra_ring.kicad_pcb')
CX, CY = 100.0, 100.0                       # board centre in KiCad page coords
W, H = 20.0, 27.0
NOTCHES = [(9.0, 4.5), (-9.0, -4.5)]        # frame posts (ring view), r 2.8
NOTCH_R = 2.8
DIFFUSER_R = 4.4                             # top keep-out: diffuser's flat centre presses here (LED + touch only);
                                             # r 4.4-6.7: diffuser underside pocketed 1.2 mm, parts <= 1.1 mm tall
TALL_R = 6.9                                 # parts taller than 1.1 mm (0805 caps) stay outside this
ANT_KEEPOUT = (5.0, 10.0, -13.5, -8.5)       # x0, x1, y0, y1: 5x5 mm empty area (Walsin asks 6x6 on a 45 mm board)
WING = (12.0, 9.4)                           # board widens to x +-12 for y > 9.4 (frame cavity is +-12.4 there)
MM = pcbnew.FromMM

def P(x, y):
    return pcbnew.VECTOR2I(MM(CX + x), MM(CY - y))

# ---------------------------------------------------------------- placement (ring view, deg CCW)
PLACE = {
    # antenna end: ESP32 next to the antenna corner, crystal above the keep-out
    'U1': (0.0, -9.0, -90),
    'AE1': (7.4, -12.2, 0), 'L3': (4.3, -11.6, 270),
    'Y1': (6.6, -5.6, 0), 'C12': (4.9, -3.9, 90), 'C13': (8.3, -3.9, 90),
    'C14': None,
    # ESP32 decoupling + straps (left of the chip, under the left notch)
    'C2': (-3.3, -8.2, 0), 'C3': (-3.3, -9.2, 0), 'C5': (-3.3, -10.2, 0), 'C6': (-3.3, -11.2, 0),
    'C4': (-3.3, -12.2, 0), 'C7': (2.6, -6.4, 0), 'C1': (-5.2, -12.6, 0),
    'FB1': (-5.6, -10.6, 90), 'R1': (-4.9, -8.6, 90), 'C11': (-6.1, -8.6, 90),
    'R2': (-7.3, -12.6, 90), 'R3': (-8.4, -12.6, 90), 'R4': (-9.4, -10.6, 90),
    
    # IMU + left touch (left strip, between the notch and the diffuser)
    'U2': (-7.9, 4.0, 0), 'C16': (-6.3, 1.4, 90), 'C17': (-7.4, 1.4, 90),
    'R8': (-8.5, 1.4, 90), 'R9': (-9.5, 1.4, 90),
    'U3': (-7.8, -0.9, 90), 'C41': (-9.5, 0.0, 90),
    # right touch (right strip, between crystal and right notch)
    'U4': (7.8, -1.0, 90), 'C51': (9.5, 0.4, 90),
    # magnet end: power, battery sense, motor, LED resistor
    'U5': (-6.6, 8.6, 0), 'R30': (-8.9, 7.0, 90), 'C30': (-4.4, 9.9, 90),
    'C31': (-8.6, 11.0, 0), 'D2': (-5.6, 12.1, 0),
    'U6': (-1.6, 9.4, 90), 'C32': (-3.0, 11.6, 90), 'C8': (0.9, 12.2, 0), 'C9': (1.0, 8.6, 90),
    'R32': (2.7, 6.6, 0), 'R33': (2.7, 7.6, 0), 'C33': (2.7, 8.6, 0),
    'Q1': (5.4, 10.2, 0), 'R40': (4.2, 12.5, 0), 'R41': (6.6, 12.5, 0), 'D1': (8.7, 12.2, 90),
    'R50': (-1.9, 6.4, 0),
    'LED1': (0.0, 0.0, 90),
}
# bottom-side bare pads (no assembly cost) - ring view coordinates
BOTTOM_PADS = {
    'TP_CHGP': (-5.0, 9.0), 'TP_CHGN': (-8.2, 9.0),
    'TP_MP': (9.0, 10.6), 'TP_MN': (7.0, 10.6),
    # programming pads: 2x4 block in the lower-left corner of the underside (clear of the ESP32 fan-out)
    'TP_3V3': (-9.1, -8.2), 'TP_GND': (-7.6, -8.2), 'TP_EN': (-9.1, -9.7), 'TP_BOOT': (-7.6, -9.7),
    'TP_USB_DP': (3.6, -6.9), 'TP_USB_DN': (5.0, -6.9),           # next to the ESP32's USB pins
}
J1_PADS = {'1': (2.6, 4.9), '2': (-2.6, 4.9)}      # battery tab pressure pads (bottom), +Y end of the cell
TOUCH = {'TP_TL': -1, 'TP_TR': 1}                 # half rings: left (x<0) / right (x>0)
TOUCH_R0, TOUCH_R1, TOUCH_GAP = 2.0, 4.2, 1.0


def outline_points():
    try:
        from shapely.geometry import box, Point
    except ImportError:
        return None
    poly = box(-W / 2, -H / 2, W / 2, H / 2)
    for x, y in NOTCHES: poly = poly.difference(Point(x, y).buffer(NOTCH_R, 64))
    poly = poly.buffer(-0.5, 32).buffer(0.5, 32)
    return list(poly.exterior.coords)


def outline_points_noshapely():
    """Rectangle with the two frame-post notch arcs (KiCad's Python has no shapely)."""
    hw, hh = W / 2, H / 2
    def notch(cx, cy, edge_x, t0, t1, n=40):
        return [(cx + NOTCH_R * math.cos(t0 + (t1 - t0) * i / n), cy + NOTCH_R * math.sin(t0 + (t1 - t0) * i / n)) for i in range(n + 1)]
    d = math.sqrt(NOTCH_R ** 2 - (hw - 9.0) ** 2)
    a = math.atan2(d, hw - 9.0)                       # 69.1 deg for the right notch
    pts = [(-hw, -hh), (hw, -hh)]
    pts += notch(9.0, 4.5, hw, -a, -(2 * math.pi - a))            # right notch, bulging inward
    pts += [(hw, WING[1]), (WING[0], WING[1]), (WING[0], hh), (-WING[0], hh), (-WING[0], WING[1]), (-hw, WING[1])]
    pts += notch(-9.0, -4.5, -hw, math.pi - a, -(math.pi - a))    # left notch
    return pts


def add_outline(board):
    pts = outline_points_noshapely()
    for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]):
        if abs(x1 - x2) < 1e-6 and abs(y1 - y2) < 1e-6: continue
        s = pcbnew.PCB_SHAPE(board); s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(P(x1, y1)); s.SetEnd(P(x2, y2)); s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(MM(0.1))
        board.Add(s)


def bare_pad_fp(board, ref, net, x, y, dia, layer_bottom=True, size=None):
    fp = pcbnew.FOOTPRINT(board); fp.SetReference(ref); fp.SetValue(net.GetNetname())
    fp.SetFPID(pcbnew.LIB_ID('lyra', 'BarePad_' + ('%.1fx%.1f' % size if size else 'D%.1f' % dia)))
    fp.SetAttributes(pcbnew.FP_EXCLUDE_FROM_POS_FILES | pcbnew.FP_EXCLUDE_FROM_BOM)
    pad = pcbnew.PAD(fp); pad.SetNumber('1'); pad.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
    if size: pad.SetShape(pcbnew.PAD_SHAPE_ROUNDRECT); pad.SetSize(pcbnew.VECTOR2I(MM(size[0]), MM(size[1]))); pad.SetRoundRectRadiusRatio(0.2)
    else: pad.SetShape(pcbnew.PAD_SHAPE_CIRCLE); pad.SetSize(pcbnew.VECTOR2I(MM(dia), MM(dia)))
    ls = pcbnew.LSET(); ls.AddLayer(pcbnew.F_Cu); ls.AddLayer(pcbnew.F_Mask)   # built on top, flipped below
    pad.SetLayerSet(ls); pad.SetNet(net); fp.Add(pad)
    fp.SetPosition(P(x, y))
    if layer_bottom: fp.SetLayerAndFlip(pcbnew.B_Cu)
    fp.Reference().SetVisible(False); fp.Value().SetVisible(False)
    return fp


def touch_fp(board, ref, net, side):
    """Half-ring touch pad under the diffuser: top copper only, under solder mask."""
    fp = pcbnew.FOOTPRINT(board); fp.SetReference(ref); fp.SetValue('touch ' + ('L' if side < 0 else 'R'))
    fp.SetFPID(pcbnew.LIB_ID('lyra', 'TouchHalfRing_' + ('L' if side < 0 else 'R')))
    fp.SetAttributes(pcbnew.FP_EXCLUDE_FROM_POS_FILES | pcbnew.FP_EXCLUDE_FROM_BOM)
    pad = pcbnew.PAD(fp); pad.SetNumber('1'); pad.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
    pad.SetShape(pcbnew.F_Cu, pcbnew.PAD_SHAPE_CUSTOM); pad.SetAnchorPadShape(pcbnew.F_Cu, pcbnew.PAD_SHAPE_CIRCLE)
    pad.SetSize(pcbnew.F_Cu, pcbnew.VECTOR2I(MM(0.6), MM(0.6)))
    g = TOUCH_GAP / 2
    pts = []
    for i in range(33):                       # outer arc, -90..90 deg on the pad's side
        t = -math.pi / 2 + math.pi * i / 32
        pts.append((side * TOUCH_R1 * math.cos(t), TOUCH_R1 * math.sin(t)))
    for i in range(33):                       # inner arc back
        t = math.pi / 2 - math.pi * i / 32
        pts.append((side * TOUCH_R0 * math.cos(t), TOUCH_R0 * math.sin(t)))
    pts = [(x if abs(x) >= g else side * g, y) for x, y in pts]
    pts = [p for i, p in enumerate(pts) if i == 0 or (abs(p[0] - pts[i-1][0]) > 1e-4 or abs(p[1] - pts[i-1][1]) > 1e-4)]
    # anchor sits at the outer middle of the half ring; polygon relative to the anchor
    ax, ay = side * (TOUCH_R0 + TOUCH_R1) / 2, 0.0
    poly = pcbnew.VECTOR_VECTOR2I()
    for x, y in pts: poly.append(pcbnew.VECTOR2I(MM(x - ax), MM(-(y - ay))))
    pad.AddPrimitivePoly(pcbnew.F_Cu, poly, 0, True)
    ls = pcbnew.LSET(); ls.AddLayer(pcbnew.F_Cu); pad.SetLayerSet(ls)   # no mask opening, no paste
    pad.SetNet(net); fp.Add(pad)
    fp.SetPosition(P(ax, ay))
    fp.Reference().SetVisible(False); fp.Value().SetVisible(False)
    return fp


def rule_area(board, name, x0, x1, y0, y1, layers=(pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu), tracks=True, vias=True, pour=True, footprints=False):
    z = pcbnew.ZONE(board); z.SetIsRuleArea(True); z.SetZoneName(name)
    ls = pcbnew.LSET()
    for l in layers: ls.AddLayer(l)
    z.SetLayerSet(ls)
    z.SetDoNotAllowTracks(tracks); z.SetDoNotAllowVias(vias); z.SetDoNotAllowZoneFills(pour)
    z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(footprints)
    o = z.Outline(); o.NewOutline()
    for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)): o.Append(P(x, y))
    board.Add(z)


def build():
    board = pcbnew.BOARD()
    ds = board.GetDesignSettings()
    ds.SetCopperLayerCount(4)                    # F.Cu signals | In1 solid GND plane | In2 signals | B.Cu signals
    ds.SetBoardThickness(MM(0.8))
    nc = ds.m_NetSettings.GetDefaultNetclass()
    nc.SetClearance(MM(0.13)); nc.SetTrackWidth(MM(0.13)); nc.SetViaDiameter(MM(0.5)); nc.SetViaDrill(MM(0.3))
    ds.m_MinClearance = MM(0.1); ds.m_TrackMinWidth = MM(0.09);   # JLC 4-layer: 3.5 mil ds.m_ViasMinSize = MM(0.45)
    ds.m_MinThroughDrill = MM(0.3); ds.m_CopperEdgeClearance = MM(0.3); ds.m_HoleToHoleMin = MM(0.25)

    # Power class: ~150 mA peak on this board, so 0.25 mm (2x signal width) is ample; 0.5-1 mm
    # (the usual "power trace" advice) is for amp-level boards and can't fit on a 20 mm board
    POWER_NETS = ('VBAT', '3V3', 'VCHG', 'CHG_IN', 'VDD3P3', 'MOTOR_N')
    pc = pcbnew.NETCLASS('Power')
    pc.SetClearance(MM(0.13)); pc.SetTrackWidth(MM(0.25)); pc.SetViaDiameter(MM(0.5)); pc.SetViaDrill(MM(0.3))
    ds.m_NetSettings.SetNetclass('Power', pc)
    for n in POWER_NETS: ds.m_NetSettings.SetNetclassPatternAssignment(n, 'Power')
    nets = {}
    def net(name):
        if name not in nets:
            n = pcbnew.NETINFO_ITEM(board, name); board.Add(n); nets[name] = n
        return nets[name]

    add_outline(board)
    placed = []
    lp = os.path.join(HERE, 'place.json')
    if os.path.exists(lp):                       # legalised positions from legalize.py
        import json
        PLACE.update({k: tuple(v) for k, v in json.load(open(lp)).items()})
    for ref, lib, sym, val, fp_id, lcsc, pinnets, dnp in gen_sch.PARTS:
        if ref in TOUCH:
            board.Add(touch_fp(board, ref, net(pinnets['1']), TOUCH[ref])); continue
        if ref in BOTTOM_PADS:
            x, y = BOTTOM_PADS[ref]
            d = 2.5 if ref.startswith('TP_CHG') else (1.5 if ref.startswith('TP_M') else 1.0)
            fp = bare_pad_fp(board, ref, net(pinnets['1']), x, y, d); board.Add(fp); continue
        if ref == 'J1':
            fp = pcbnew.FOOTPRINT(board); fp.SetReference('J1'); fp.SetValue('battery tab pads')
            fp.SetFPID(pcbnew.LIB_ID('lyra', 'BatteryTabPads_5.2mm'))
            fp.SetPath(pcbnew.KIID_PATH('/' + gen_sch.U('sym', 'J1')))
            fp.SetAttributes(pcbnew.FP_EXCLUDE_FROM_POS_FILES | pcbnew.FP_EXCLUDE_FROM_BOM)
            (x1, y1), (x2, y2) = J1_PADS['1'], J1_PADS['2']
            cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
            for pin, (x, y) in J1_PADS.items():
                pad = pcbnew.PAD(fp); pad.SetNumber(pin); pad.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
                pad.SetShape(pcbnew.PAD_SHAPE_ROUNDRECT); pad.SetSize(pcbnew.VECTOR2I(MM(2.4), MM(2.0))); pad.SetRoundRectRadiusRatio(0.2)
                ls = pcbnew.LSET(); ls.AddLayer(pcbnew.F_Cu); ls.AddLayer(pcbnew.F_Mask); pad.SetLayerSet(ls)
                pad.SetFPRelativePosition(pcbnew.VECTOR2I(MM(x - cx), MM(-(y - cy)))); pad.SetNet(net(pinnets[pin])); fp.Add(pad)
            fp.SetPosition(P(cx, cy)); fp.SetLayerAndFlip(pcbnew.B_Cu)
            fp.Reference().SetVisible(False); fp.Value().SetVisible(False)
            board.Add(fp); continue
        if ref not in PLACE or PLACE[ref] is None:
            raise SystemExit(f'no placement for {ref}')
        x, y, rot = PLACE[ref]
        libname, fpname = fp_id.split(':')
        fp = pcbnew.FootprintLoad(FPL + libname + '.pretty', fpname)
        fp.SetReference(ref); fp.SetValue(val)
        fp.SetFPID(pcbnew.LIB_ID(libname, fpname))
        fp.SetPath(pcbnew.KIID_PATH('/' + gen_sch.U('sym', ref)))
        try: fp.SetField('LCSC', lcsc)
        except Exception: pass
        for pad in fp.Pads():
            n = pinnets.get(pad.GetNumber())
            if n: pad.SetNet(net(n))
        fp.SetPosition(P(x, y)); fp.SetOrientationDegrees(rot)
        fp.Reference().SetTextSize(pcbnew.VECTOR2I(MM(0.5), MM(0.5))); fp.Reference().SetTextThickness(MM(0.08))
        fp.Value().SetVisible(False)
        board.Add(fp); placed.append(ref)

    # antenna keep-out (Walsin 6x6 mm empty area): no pours, no vias, no tracks except the
    # pre-routed feed, which enters from the left edge
    x0, x1, y0, y1 = ANT_KEEPOUT
    rule_area(board, 'ANT_NO_POUR_VIA', x0, x1, y0, y1, tracks=False)           # whole 5x5 area
    rule_area(board, 'ANT_NO_TRACK', 6.6, x1, y0, y1, vias=False, pour=False)    # right of the feed pad
    rule_area(board, 'ANT_NO_TRACK_TOP', x0, 6.6, -10.9, y1, vias=False, pour=False)  # above the feed corridor
    # no ground pour under / around the touch pads (a plane there kills touch sensitivity)
    z = pcbnew.ZONE(board); z.SetIsRuleArea(True); z.SetZoneName('TOUCH_NO_POUR')
    ls = pcbnew.LSET()
    for l in (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu): ls.AddLayer(l)
    z.SetLayerSet(ls)
    z.SetDoNotAllowZoneFills(True); z.SetDoNotAllowTracks(False); z.SetDoNotAllowVias(False); z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
    o = z.Outline(); o.NewOutline()
    for i in range(48): o.Append(P(4.6 * math.cos(2 * math.pi * i / 48), 4.6 * math.sin(2 * math.pi * i / 48)))
    board.Add(z)
    # pre-routed feed: L3 pad 2 -> antenna pad 1 (straight, locked)
    l3 = next(p for p in board.FindFootprintByReference('L3').Pads() if p.GetNumber() == '2')
    ae = next(p for p in board.FindFootprintByReference('AE1').Pads() if p.GetNumber() == '1')
    t = pcbnew.PCB_TRACK(board); t.SetStart(l3.GetPosition()); t.SetEnd(pcbnew.VECTOR2I(ae.GetPosition().x, l3.GetPosition().y))
    t.SetWidth(MM(0.4)); t.SetLayer(pcbnew.F_Cu); t.SetNet(l3.GetNet()); t.SetLocked(True); board.Add(t)
    # ESP32 fan-out: crowded QFN pins get a locked stub + via, staggered in two columns (0.40 /
    # 1.05 mm past the pad tip) so neighbouring vias fit at 0.5 mm pitch; the router then picks
    # the signal up from the via on In2 / B.Cu.
    u1 = board.FindFootprintByReference('U1'); c = u1.GetPosition()
    FANOUT = ['4', '5', '9', '10', '11', '12', '13', '14', '15', '16', '17', '25', '26', '27']
    for k, pad in enumerate(sorted([p for p in u1.Pads() if p.GetNumber() in FANOUT], key=lambda p: int(p.GetNumber()))):
        pp = pad.GetPosition(); dx, dy = pp.x - c.x, pp.y - c.y
        ux, uy = (1 if dx > 0 else -1, 0) if abs(dx) > abs(dy) else (0, 1 if dy > 0 else -1)
        tip = MM(0.4)                                   # pad half-length (0.8 mm pads)
        odd = int(pad.GetNumber()) % 2 == 1
        d = MM(0.40 if odd else 1.05)
        vx, vy = pp.x + ux * (tip + d), pp.y + uy * (tip + d)
        t = pcbnew.PCB_TRACK(board); t.SetStart(pp); t.SetEnd(pcbnew.VECTOR2I(int(vx), int(vy)))
        t.SetWidth(MM(0.13)); t.SetLayer(pcbnew.F_Cu); t.SetNet(pad.GetNet()); t.SetLocked(True); board.Add(t)
        v = pcbnew.PCB_VIA(board); v.SetPosition(pcbnew.VECTOR2I(int(vx), int(vy))); v.SetWidth(MM(0.5)); v.SetDrill(MM(0.3))
        v.SetNet(pad.GetNet()); v.SetLocked(True); board.Add(v)
    # ESP32 exposed pad: 2x2 thermal/ground vias to the In1 GND plane
    ep = next(p for p in board.FindFootprintByReference('U1').Pads() if p.GetNumber() == '33')
    for dx in (-0.8, 0.8):
        for dy in (-0.8, 0.8):
            v = pcbnew.PCB_VIA(board); v.SetPosition(pcbnew.VECTOR2I(ep.GetPosition().x + MM(dx), ep.GetPosition().y + MM(dy)))
            v.SetWidth(MM(0.5)); v.SetDrill(MM(0.3)); v.SetNet(ep.GetNet()); v.SetLocked(True); board.Add(v)
    # touch half-rings -> short locked stub pointing at each TTP223's SO pin, so the router only
    # has to reach the stub end (it can't route into its approximation of the half-ring)
    for tp, chip in (('TP_TL', 'U3'), ('TP_TR', 'U4')):
        so = next(p for p in board.FindFootprintByReference(chip).Pads() if p.GetNumber() == '3')
        sx, sy = pcbnew.ToMM(so.GetPosition().x) - CX, CY - pcbnew.ToMM(so.GetPosition().y)
        side = -1 if tp == 'TP_TL' else 1
        ang = math.atan2(sy, sx)
        if side * math.cos(ang) < 0.2:                       # keep the stub on the pad's own half
            ang = math.atan2(sy, side * 0.2 * math.hypot(sx, sy))
        ring = board.FindFootprintByReference(tp).Pads()[0]
        t = pcbnew.PCB_TRACK(board); t.SetStart(P(3.9 * math.cos(ang), 3.9 * math.sin(ang)))
        t.SetEnd(P(5.0 * math.cos(ang), 5.0 * math.sin(ang)))
        t.SetWidth(MM(0.2)); t.SetLayer(pcbnew.F_Cu); t.SetNet(ring.GetNet()); t.SetLocked(True); board.Add(t)
    # LED is boxed in by the two touch half-rings: hand-route it out through the 1 mm gap
    # (Freerouting approximates the half-rings and can't get in). GND side ends in a via to the
    # bottom pour; LED_A side ends outside the ring for the router to pick up.
    led = board.FindFootprintByReference('LED1')
    for pad in led.Pads():
        y_end = 5.0 if pad.GetNetname() == 'LED_A' else -4.6   # GND via kept clear of the ESP32 fan-out
        pp = pad.GetPosition()
        t = pcbnew.PCB_TRACK(board); t.SetStart(pp); t.SetEnd(pcbnew.VECTOR2I(pp.x, P(0, y_end).y))
        t.SetWidth(MM(0.25)); t.SetLayer(pcbnew.F_Cu); t.SetNet(pad.GetNet()); t.SetLocked(True); board.Add(t)
        if pad.GetNetname() == 'GND':
            # jog sideways before the via: the ESP32's touch-pin fan-out vias sit right below
            jog = P(-1.2, -4.5)
            t2 = pcbnew.PCB_TRACK(board); t2.SetStart(pcbnew.VECTOR2I(pp.x, P(0, y_end).y)); t2.SetEnd(jog)
            t2.SetWidth(MM(0.25)); t2.SetLayer(pcbnew.F_Cu); t2.SetNet(pad.GetNet()); t2.SetLocked(True); board.Add(t2)
            v = pcbnew.PCB_VIA(board); v.SetPosition(jog); v.SetWidth(MM(0.5)); v.SetDrill(MM(0.3))
            v.SetNet(pad.GetNet()); v.SetLocked(True); board.Add(v)
    for fp in board.GetFootprints():
        fp.Reference().SetVisible(False)   # refs live on the fab layer / BOM
        for g in list(fp.GraphicalItems()):   # no silkscreen: tiny board, JLC doesn't need it
            if g.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS): fp.Remove(g)
    for txt, x, y in (('+', 2.6, 6.6), ('-', -2.6, 6.6), ('CHG+', -5.0, 10.9), ('CHG-', -8.2, 10.9)):
        t = pcbnew.PCB_TEXT(board); t.SetText(txt); t.SetPosition(P(x, y)); t.SetLayer(pcbnew.B_SilkS)
        t.SetTextSize(pcbnew.VECTOR2I(MM(0.8), MM(0.8))); t.SetTextThickness(MM(0.12)); t.SetMirrored(True); board.Add(t)
    # diffuser keep-out: no top-side parts except LED / touch pads (copper is fine)
    # inner plane: In1 = solid GND (route.py marks it power-only for Freerouting, so it just drops vias)
    for layer, netname in ((pcbnew.In1_Cu, 'GND'),):
        z = pcbnew.ZONE(board); z.SetLayer(layer); z.SetNet(net(netname)); z.SetZoneName('PLANE_' + netname)
        z.SetMinThickness(MM(0.15)); z.SetLocalClearance(MM(0.2)); z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        o = z.Outline(); o.NewOutline()
        for x, y in ((-13, -14), (13, -14), (13, 14), (-13, 14)): o.Append(P(x, y))
        board.Add(z)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(OUT, board)
    print('saved', OUT, 'footprints', len(board.GetFootprints()), 'nets', len(nets))
    return board


if __name__ == '__main__':
    build()

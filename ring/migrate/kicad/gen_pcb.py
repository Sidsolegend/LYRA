# LYRA ring v2 island PCB generator - run with KiCad's bundled Python:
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
ISLAND = json.load(open(os.path.join(HERE, '..', 'out', 'island.json')))
CX, CY = 100.0, 100.0
BOARD_T = 0.6
MM = pcbnew.FromMM

def P(x, y):
    return pcbnew.VECTOR2I(MM(CX + x), MM(CY - y))

# ---------------------------------------------------------------- placement intent (x, y, rot, side)
# legalize.py moves parts the least distance needed to clear courtyards, the outline, the antenna
# keep-out and (bottom side) the height limit over the finger; it may flip a part to the other side.
ANT_KEEPOUT = (-9.8, -4.6, 6.35, 9.6)           # x0, x1, y0, y1 (all layers: no pour / vias)
FEED_X = -6.3                                   # tracks allowed left of this inside the keep-out (RF feed)
PLACE = {
    # RF corner: antenna along the top-left edge, ESP32 below it, match inductor between
    'AE1': (-6.5, 7.8, 0, 'top'), 'L3': (-6.7, 5.95, 90, 'top'), 'U1': (-4.0, 3.2, 0, 'top'),
    'Y1': (0.9, 7.2, 0, 'top'), 'C12': (-2.3, 8.5, 0, 'top'), 'C13': (3.9, 7.9, 90, 'top'),
    # lens-disc pogo pins (fixed: must land on the disc pads)
    'P1': (-2.6, -1.8, 0, 'top'), 'P2': (3.0, 1.2, 0, 'top'), 'P3': (2.8, -1.6, 0, 'top'), 'P4': (0.7, 3.1, 0, 'top'),
    # ESP32 support on the BOTTOM: the four core 100 nF / 1 uF caps right under the chip's centre (inside the
    # fan-out via ring), the rest just outside it. U1 at (-4.0, 3.2), rot 0.
    'C2': (-4.8, 4.0, 0, 'bottom'), 'C4': (-3.2, 4.0, 0, 'bottom'), 'C5': (-4.8, 2.4, 0, 'bottom'), 'C6': (-3.2, 2.4, 0, 'bottom'),
    'C7': (-0.4, 5.6, 0, 'bottom'), 'C3': (-1.6, 6.0, 0, 'bottom'), 'C1': (-0.2, 4.6, 0, 'bottom'), 'FB1': (-1.8, 5.0, 0, 'bottom'),
    'R1': (-7.4, 0.2, 90, 'bottom'), 'C11': (-6.4, -0.4, 0, 'bottom'),
    'R2': (-5.4, -2.6, 90, 'bottom'), 'R3': (-0.6, 0.4, 90, 'bottom'), 'R4': (-0.6, 2.2, 90, 'bottom'),
    # power: charger on top (SOT-23-5, 1.45 mm); LDO, diodes, caps underneath (all <= 0.9 mm, low-profile parts)
    'U5': (-6.1, -5.85, 0, 'top'), 'R30': (-5.6, -3.6, 0, 'bottom'), 'C30': (-3.9, -6.0, 90, 'top'), 'D2': (0.0, -8.2, 0, 'bottom'),
    'R31': (2.2, -4.0, 0, 'bottom'), 'C31': (0.2, -6.4, 0, 'bottom'),
    'U6': (1.6, -6.2, 0, 'bottom'), 'C32': (2.9, -6.6, 90, 'bottom'), 'C8': (3.4, -4.2, 90, 'bottom'), 'C9': (3.6, 5.8, 90, 'bottom'),
    'R32': (2.4, -2.6, 0, 'bottom'), 'R33': (2.4, -1.5, 0, 'bottom'), 'C33': (2.4, -0.4, 0, 'bottom'),
    # motor driver: underneath, next to the flex tail pads
    'Q1': (3.3, 2.3, 0, 'bottom'), 'R40': (2.0, 3.6, 0, 'bottom'), 'R41': (2.0, 2.4, 0, 'bottom'), 'D1': (3.3, 3.6, 90, 'bottom'),
    # IMU + touch (bottom, left side where the finger curves away)
    'U2': (-5.5, -7.0, 0, 'bottom'), 'C16': (-3.0, -6.0, 90, 'bottom'), 'C17': (-3.0, -7.6, 90, 'bottom'),
    'R8': (-6.2, -4.6, 0, 'bottom'), 'R9': (-4.6, -4.6, 0, 'bottom'),
    'U3': (-6.45, -1.8, 0, 'top'), 'U4': (2.6, -6.0, 0, 'top'), 'C51': (0.4, -5.4, 90, 'top'),
    'R50': (0.8, -0.8, 0, 'bottom'),
}
# placed right after the fixed parts (decoupling / crystal caps must sit at their pins)
PRIORITY = ['U3', 'U4', 'U5', 'U2', 'C2', 'C4', 'C5', 'C6', 'C1', 'FB1', 'C3', 'C7', 'R1', 'C11', 'C12', 'C13', 'C16', 'C17', 'C51', 'C32', 'C30', 'C31']
# bottom-side bare pads (no assembly cost)
BOTTOM_PADS = {
    'TP_CHGP': (ISLAND['charge'][1][0], ISLAND['charge'][1][1], 2.5), 'TP_CHGN': (ISLAND['charge'][0][0], ISLAND['charge'][0][1], 2.5),
    'TP_FG': (4.35, ISLAND['tail_y'] - 1.3, None), 'TP_FV': (4.35, ISLAND['tail_y'], None),      # flex tail (0.7 x 1.1)
    'TP_FM': (4.35, ISLAND['tail_y'] + 1.3, None),
    'TP_3V3': (-2.6, 8.0, 1.0), 'TP_GND': (-1.3, 8.0, 1.0), 'TP_EN': (0.0, 8.0, 1.0), 'TP_BOOT': (1.3, 8.0, 1.0),
    'TP_USB_DP': (2.6, 8.0, 1.0), 'TP_USB_DN': (3.85, 8.0, 1.0),
}
TAIL_PAD = (0.7, 1.1)


def add_outline(board):
    pts = []
    for x, y in ISLAND['island']:                  # drop points closer than 0.05 mm (KiCad: 'malformed outline')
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
    nc.SetClearance(MM(0.1)); nc.SetTrackWidth(MM(0.1)); nc.SetViaDiameter(MM(0.45)); nc.SetViaDrill(MM(0.2))
    ds.m_MinClearance = MM(0.09); ds.m_TrackMinWidth = MM(0.09)          # JLC 4-layer: 3.5 mil
    ds.m_MinThroughDrill = MM(0.2); ds.m_CopperEdgeClearance = MM(0.25); ds.m_HoleToHoleMin = MM(0.25)
    ds.m_ViasMinSize = MM(0.4)
    pc = pcbnew.NETCLASS('Power')
    pc.SetClearance(MM(0.1)); pc.SetTrackWidth(MM(0.2)); pc.SetViaDiameter(MM(0.45)); pc.SetViaDrill(MM(0.2))
    ds.m_NetSettings.SetNetclass('Power', pc)
    for n in ('VBAT', '3V3', 'VCHG', 'CHG_IN', 'VDD3P3', 'MOTOR_N'):
        ds.m_NetSettings.SetNetclassPatternAssignment(n, 'Power')
    nets = {}
    def net(name):
        if name not in nets:
            n = pcbnew.NETINFO_ITEM(board, name); board.Add(n); nets[name] = n
        return nets[name]

    add_outline(board)
    place = dict(PLACE)
    lp = os.path.join(HERE, 'place.json')
    if os.path.exists(lp):
        place.update({k: tuple(v) for k, v in json.load(open(lp)).items()})
    for ref, lib, sym, val, fp_id, lcsc, pinnets, dnp in gen_sch.PARTS:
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
    # RF feed, pre-routed and locked: U1 pin 1 -> L3 -> antenna pad 1 (short, top layer, over the In1 plane)
    rf, l3a, l3b, ae = pad_of(board, 'U1', '1'), pad_of(board, 'L3', '1'), pad_of(board, 'L3', '2'), pad_of(board, 'AE1', '1')
    a, b = rf.GetPosition(), l3a.GetPosition()
    track(board, a, pcbnew.VECTOR2I(b.x, a.y), rf.GetNet(), 0.2); track(board, pcbnew.VECTOR2I(b.x, a.y), b, rf.GetNet(), 0.2)
    c, e = l3b.GetPosition(), ae.GetPosition()
    track(board, c, pcbnew.VECTOR2I(c.x, e.y), ae.GetNet(), 0.3); track(board, pcbnew.VECTOR2I(c.x, e.y), e, ae.GetNet(), 0.3)
    # ESP32 exposed pad: ground vias to the In1 plane, only where no bottom-side pad sits under them
    ep = pad_of(board, 'U1', '33')
    bottom_pads = [p for f in board.GetFootprints() if f.IsFlipped() for p in f.Pads()]
    for dx in (-1.2, -0.4, 0.4, 1.2):
        for dy in (-1.2, -0.4, 0.4, 1.2):
            pos = pcbnew.VECTOR2I(ep.GetPosition().x + MM(dx), ep.GetPosition().y + MM(dy))
            if any(pcbnew.ToMM((p.GetPosition() - pos).EuclideanNorm()) < 0.55 + pcbnew.ToMM(max(p.GetSize().x, p.GetSize().y)) / 2
                   for p in bottom_pads): continue
            v = pcbnew.PCB_VIA(board); v.SetPosition(pos)
            v.SetWidth(MM(0.45)); v.SetDrill(MM(0.2)); v.SetNet(ep.GetNet()); v.SetLocked(True); board.Add(v)
    # ESP32 fan-out: each crowded signal pin gets a locked stub + via straight out from its side, at the
    # first of several distances whose via clears every bottom-side pad and the other fan-out vias; the
    # router then picks the signal up from the via on In2 / B.Cu (it can't escape a 0.5 mm QFN alone).
    u1 = board.FindFootprintByReference('U1'); c0 = u1.GetPosition()
    FANOUT = ['4', '5', '6', '7', '8', '9', '10', '12', '13', '14', '15', '16', '25', '26', '27']
    vias_done = []
    def clear(pos):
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
                v = pcbnew.PCB_VIA(board); v.SetPosition(pos); v.SetWidth(MM(0.45)); v.SetDrill(MM(0.2))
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
    for txt, x, y in (('+', 1.6, 7.0), ('-', -1.6, 7.0), ('B+', 3.2, ISLAND['tail_y']), ('G', 3.2, ISLAND['tail_y'] - 1.3), ('M', 3.2, ISLAND['tail_y'] + 1.3)):
        t = pcbnew.PCB_TEXT(board); t.SetText(txt); t.SetPosition(P(x, y)); t.SetLayer(pcbnew.B_SilkS)
        t.SetTextSize(pcbnew.VECTOR2I(MM(0.6), MM(0.6))); t.SetTextThickness(MM(0.1)); t.SetMirrored(True); board.Add(t)
    # In1 = solid GND plane (route.py makes it power-only for Freerouting: it only drops vias into it)
    z = pcbnew.ZONE(board); z.SetLayer(pcbnew.In1_Cu); z.SetNet(net('GND')); z.SetZoneName('PLANE_GND')
    z.SetMinThickness(MM(0.15)); z.SetLocalClearance(MM(0.2)); z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    o = z.Outline(); o.NewOutline()
    for x, y in ((-12, -12), (8, -12), (8, 12), (-12, 12)): o.Append(P(x, y))
    board.Add(z)
    # In2 = solid 3V3 plane (v2): 3V3 reaches ~25 pads on both sides; as traces it never closed
    if os.environ.get('PLANE_3V3', '0') == '1':      # tried 2026-10-11: 32 left (2 signal layers too few)
        z = pcbnew.ZONE(board); z.SetLayer(pcbnew.In2_Cu); z.SetNet(net('3V3')); z.SetZoneName('PLANE_3V3')
        z.SetMinThickness(MM(0.15)); z.SetLocalClearance(MM(0.2)); z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        o = z.Outline(); o.NewOutline()
        for x, y in ((-12, -12), (8, -12), (8, 12), (-12, 12)): o.Append(P(x, y))
        board.Add(z)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(OUT, board)
    print('saved', OUT, 'footprints', len(board.GetFootprints()), 'nets', len(nets))
    return board


if __name__ == '__main__':
    build()

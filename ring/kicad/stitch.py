# GND stitching: every GND pad must reach the In1 ground plane through a via, not just through
# a patch of the F.Cu / B.Cu ground fill (a fill patch with no via is floating ground; KiCad's
# DRC only reports it as "zone to zone" unconnected). For each GND pad on a piece of the GND
# net that doesn't contain the In1 plane, drop a via on the nearest legal spot inside that
# piece's F fill (or right next to the pad), where In1 really has copper.
# Run with KiCad's Python:  .../python3 stitch.py board.kicad_pcb
import sys
sys.argv = [sys.argv[0], sys.argv[1], '-']
exec(open(__file__.replace('stitch.py', 'finish2.py')).read().split("d = json.load(open(DRC))")[0])
import math

def plane_has(x, y):
    for z in board.Zones():
        if not z.GetIsRuleArea() and z.GetNetname() == 'GND' and z.IsOnLayer(pcbnew.In1_Cu):
            if z.GetFilledPolysList(pcbnew.In1_Cu).Contains(V(x, y), -1, MM(0.35)): return True
    return False

placed = []
def spot_near(pad, fcells, vb, max_off_fill=0.9):
    px, py = TO(pad.GetX()), TO(pad.GetY())
    pi, pj = cell(px, py)
    for r in range(1, 40):
        cand = []
        for dj in range(-r, r + 1):
            for di in range(-r, r + 1):
                if max(abs(di), abs(dj)) != r: continue
                i, j = pi + di, pj + dj
                if not (0 <= i < NX and 0 <= j < NY): continue
                k = j * NX + i
                if any(vb[L][k] for L in LAYERS): continue
                x, y = pos(i, j)
                in_fill = (i, j) in fcells
                if not in_fill and r * G > max_off_fill: continue
                if not plane_has(x, y): continue
                cand.append((math.hypot(di, dj) * G, x, y, in_fill))
        if cand: return min(cand)
    return None
for rnd in range(40):
    items = copper_items()
    parts, groups = pieces('GND', items)
    main = max(groups, key=lambda g: sum(1 for k in g if parts[k][0] == pcbnew.In1_Cu))
    loose = [g for g in groups if g is not main]
    if not loose: print('all GND pieces reach the plane'); break
    g = min(loose, key=len) if rnd % 2 else max(loose, key=len)
    vb = {L: blocked('GND', L, VIA_D / 2, items, True) for L in LAYERS}
    fcells = cells_of(parts, [k for k in g if parts[k][2]], pcbnew.F_Cu, 0.30)   # inside this piece's F fill
    pads = [parts[k][3] for k in g if parts[k][3] is not None and parts[k][3].Type() == pcbnew.PCB_PAD_T]
    best = None
    for pad in pads:
        s_ = spot_near(pad, fcells, vb)
        if s_ and (best is None or s_[0] < best[0]): best = (*s_, pad)
    if not best: print('no spot for piece with', [p.GetParentFootprint().GetReference() + '.' + p.GetNumber() for p in pads]); break
    dist, x, y, in_fill, pad = best
    add_via('GND', x, y)
    if not in_fill: add_track('GND', pcbnew.F_Cu, [(TO(pad.GetX()), TO(pad.GetY())), (x, y)], TW_DEF)
    placed.append((x, y))
    print('via at (%.2f, %.2f) for %s.%s (%.2f mm, %s)' % (x, y, pad.GetParentFootprint().GetReference(), pad.GetNumber(), dist, 'in fill' if in_fill else 'track'))
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
# phase 2 - decoupling quality: every GND pad of a capacitor / IC / crystal gets its own via within
# ~1.2 mm (the fill alone is a long, thin, high-inductance path around other parts' pads)
items = copper_items()
gvias = [(TO(t.GetX()), TO(t.GetY())) for t in board.GetTracks() if t.Type() == pcbnew.PCB_VIA_T and t.GetNetname() == 'GND']
for fp in board.GetFootprints():
    ref = fp.GetReference()
    if not ref.startswith(('C', 'U', 'Y', 'Q', 'LED', 'R')): continue
    for pad in fp.Pads():
        if pad.GetNetname() != 'GND' or not pad.IsOnLayer(pcbnew.F_Cu) or pad.GetNumber() == '': continue
        px, py = TO(pad.GetX()), TO(pad.GetY())
        if any(math.hypot(px - x, py - y) < 1.2 for x, y in gvias): continue
        if ref == 'U1': continue                        # exposed pad already has its 2x2 via array
        items = copper_items()
        parts, groups = pieces('GND', items)
        g = next(g for g in groups if any(parts[k][3] is not None and parts[k][3].m_Uuid.AsString() == pad.m_Uuid.AsString() for k in g))
        vb = {L: blocked('GND', L, VIA_D / 2, items, True) for L in LAYERS}
        fcells = cells_of(parts, [k for k in g if parts[k][2]], pcbnew.F_Cu, 0.30)
        s_ = spot_near(pad, fcells, vb, 0.7)
        if not s_ or s_[0] > 1.6: print('  %s.%s: no via spot within 1.6 mm' % (ref, pad.GetNumber())); continue
        d, x, y, in_fill = s_
        add_via('GND', x, y); gvias.append((x, y))
        if not in_fill: add_track('GND', pcbnew.F_Cu, [(px, py), (x, y)], TW_DEF)
        print('  decoupling via (%.2f, %.2f) for %s.%s, %.2f mm' % (x, y, ref, pad.GetNumber(), d))
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(PCB, board)

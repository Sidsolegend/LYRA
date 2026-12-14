# Give every unconnected 3V3 / GND pad its own via to the inner plane (In1 = GND plane, In2 = 3V3 fill): try spots on
# rings around the pad, take the closest one whose via (and the short F.Cu stub to it) clears all other-net copper.
#   KPY nrf_stitch.py board.kicad_pcb drc.json        (in place; KiCad's DRC decides afterwards)
import sys, json, math, pcbnew
MM, TO = pcbnew.FromMM, pcbnew.ToMM
b = pcbnew.LoadBoard(sys.argv[1]); d = json.load(open(sys.argv[2]))
VD, VH, CLR, HCLR, W = 0.45, 0.3, 0.11, 0.26, 0.2
ol = pcbnew.SHAPE_POLY_SET(); b.GetBoardPolygonOutlines(ol, False)
keep = [z for z in list(b.Zones()) + [z for f in b.GetFootprints() for z in f.Zones()] if z.GetIsRuleArea()]   # stay out of every rule area
CU = [pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu]
items = []
for f in b.GetFootprints():
    for p in f.Pads():
        for L in CU:
            if p.IsOnLayer(L) and p.FlashLayer(L): items.append((p.GetNetname(), L, p.GetEffectiveShape(L), p))
for t in b.GetTracks():
    if t.Type() == pcbnew.PCB_VIA_T:
        for L in CU: items.append((t.GetNetname(), L, t.GetEffectiveShape(L), t))
    else: items.append((t.GetNetname(), t.GetLayer(), t.GetEffectiveShape(t.GetLayer()), t))
holes = [(TO(t.GetPosition().x), TO(t.GetPosition().y), VH / 2) for t in b.GetTracks() if t.Type() == pcbnew.PCB_VIA_T]
def ok(net, x, y, px, py):
    v = pcbnew.SHAPE_CIRCLE(pcbnew.VECTOR2I(MM(x), MM(y)), MM(VD / 2))
    seg = pcbnew.SHAPE_SEGMENT(pcbnew.VECTOR2I(MM(px), MM(py)), pcbnew.VECTOR2I(MM(x), MM(y)), MM(W))
    if not ol.Contains(pcbnew.VECTOR2I(MM(x), MM(y))) or ol.Outline(0).PointInside(pcbnew.VECTOR2I(MM(x), MM(y)), MM(0.3 + VD / 2)) is False: return False
    for z in keep:
        if z.Outline().Contains(pcbnew.VECTOR2I(MM(x), MM(y))): return False
    for n, L, sh, it in items:
        if n == net: continue
        if sh.Collide(v, MM(CLR)): return False
        if L == pcbnew.F_Cu and sh.Collide(seg, MM(CLR)): return False
        if sh.Collide(pcbnew.SHAPE_CIRCLE(pcbnew.VECTOR2I(MM(x), MM(y)), MM(VH / 2)), MM(HCLR)): return False
    for hx, hy, hr in holes:
        if math.hypot(hx - x, hy - y) < VH + 0.26: return False
        # stub vs other vias' holes (point-to-segment distance)
        dx, dy = x - px, y - py; L2 = dx * dx + dy * dy or 1e-9
        u = max(0, min(1, ((hx - px) * dx + (hy - py) * dy) / L2))
        if math.hypot(px + u * dx - hx, py + u * dy - hy) < hr + 0.26 + W / 2 and math.hypot(hx - x, hy - y) > 1e-6: return False
    # edge clearance
    return ol.Outline(0).PointInside(pcbnew.VECTOR2I(MM(x), MM(y)), 0) and \
        min(math.hypot(TO(ol.Outline(0).CPoint(i).x) - x, TO(ol.Outline(0).CPoint(i).y) - y) for i in range(ol.Outline(0).PointCount())) > 0.26 + VD / 2
pads = {}
for u in d['unconnected_items']:
    for it in u['items']:
        de = it['description']
        if 'Pad' not in de or '[' not in de: continue
        n = de.split('[')[1].split(']')[0]
        if n in ('3V3', 'GND'): pads[it['uuid']] = n
done = 0
for f in b.GetFootprints():
    for p in f.Pads():
        if p.m_Uuid.AsString() not in pads: continue
        n = pads[p.m_Uuid.AsString()]; px, py = TO(p.GetPosition().x), TO(p.GetPosition().y)
        best = None
        for r in (0.45, 0.55, 0.65, 0.8, 0.95, 1.1, 1.3):
            for k in range(24):
                a = 2 * math.pi * k / 24; x, y = px + r * math.cos(a), py + r * math.sin(a)
                if ok(n, x, y, px, py): best = (x, y); break
            if best: break
        if not best: print('no spot for', f.GetReference(), p.GetNumber(), n); continue
        v = pcbnew.PCB_VIA(b); v.SetPosition(pcbnew.VECTOR2I(MM(best[0]), MM(best[1]))); v.SetWidth(MM(VD)); v.SetDrill(MM(VH)); v.SetNet(b.FindNet(n)); b.Add(v)
        t = pcbnew.PCB_TRACK(b); t.SetStart(p.GetPosition()); t.SetEnd(v.GetPosition()); t.SetWidth(MM(W)); t.SetLayer(pcbnew.F_Cu); t.SetNet(b.FindNet(n)); b.Add(t)
        sh = v.GetEffectiveShape(pcbnew.F_Cu)
        for L in CU: items.append((n, L, v.GetEffectiveShape(L), v))
        items.append((n, pcbnew.F_Cu, t.GetEffectiveShape(pcbnew.F_Cu), t)); holes.append((best[0], best[1], VH / 2))
        done += 1; print(f'{f.GetReference()} pad {p.GetNumber()} {n}: via at ({best[0]:.2f},{best[1]:.2f})')
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
pcbnew.SaveBoard(sys.argv[1], b)
print('stitched', done)

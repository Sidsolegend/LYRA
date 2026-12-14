"""Independent check of lyra_ring.kicad_pcb + JLC order files (own parser, shapely geometry, no KiCad code).

usage: python board_check.py <board.kicad_pcb> <jlc dir>
Sections: inventory vs BOM/CPL, CPL position vs pad centroid, pin->net dumps, copper rules vs JLC limits,
board outline, drills, gerber cross-check (F.Paste flashes, drill hits, outline extents).
"""
import csv, math, re, sys, os, collections, itertools
from shapely.geometry import Polygon, Point, LineString, box
from shapely.ops import unary_union, polygonize
from shapely import affinity
from shapely.strtree import STRtree
sys.path.insert(0, os.path.dirname(__file__))
from sexp import parse, kids, kid, val, floats

PCB, JLC = sys.argv[1], sys.argv[2]
B = parse(open(PCB).read())
CU = ["F.Cu", "In1.Cu", "In2.Cu", "B.Cu"]
fails = []
def FAIL(msg): fails.append(msg); print("  FAIL:", msg)

def xform(fx, fy, fa, px, py):
    a = math.radians(fa)
    return fx + px * math.cos(a) + py * math.sin(a), fy - px * math.sin(a) + py * math.cos(a)

def place(poly, x, y, ang):
    # KiCad: positive angle = CCW on screen with y down -> clockwise in maths coords of the file
    return affinity.translate(affinity.rotate(poly, -ang, origin=(0, 0)), x, y)

def pad_shape(p):
    shape = p[3]; w, h = floats(p, "size")[:2]
    if shape == "circle": return Point(0, 0).buffer(w / 2, 32)
    if shape == "rect": return box(-w / 2, -h / 2, w / 2, h / 2)
    if shape == "roundrect":
        r = float(val(p, "roundrect_rratio", default=0.25)) * min(w, h)
        return box(-w / 2 + r, -h / 2 + r, w / 2 - r, h / 2 - r).buffer(r, 16)
    if shape == "oval":
        d = min(w, h); L = (max(w, h) - d) / 2
        ln = LineString([(-L, 0), (L, 0)]) if w >= h else LineString([(0, -L), (0, L)])
        return ln.buffer(d / 2, 16)
    if shape == "custom":
        opt = kid(p, "options"); anc = val(opt, "anchor") if opt else "rect"
        geo = [Point(0, 0).buffer(w / 2, 16) if anc == "circle" else box(-w / 2, -h / 2, w / 2, h / 2)]
        for prim in kid(p, "primitives")[1:]:
            if prim[0] == "gr_poly":
                pts = [(float(x[1]), float(x[2])) for x in kid(prim, "pts")[1:]]
                g = Polygon(pts); wd = float(val(prim, "width", default=0))
                geo.append(g.buffer(wd / 2) if wd else g)
            elif prim[0] == "gr_circle":
                c = floats(prim, "center"); e = floats(prim, "end")
                geo.append(Point(c).buffer(math.dist(c, e), 32))
            else:
                print("  note: custom primitive", prim[0], "not modelled")
        return unary_union(geo)
    raise ValueError(shape)

# ---------------- footprints ----------------
fps = {}
for f in kids(B, "footprint"):
    at = floats(f, "at"); fx, fy = at[:2]; fa = at[2] if len(at) > 2 else 0.0
    props = {p[1]: p[2] for p in kids(f, "property")}
    attr = kid(f, "attr"); attrs = set(attr[1:]) if attr else set()
    pads = []
    for p in kids(f, "pad"):
        pa = floats(p, "at"); px, py = pa[:2]; pang = pa[2] if len(pa) > 2 else 0.0
        ax, ay = xform(fx, fy, fa, px, py)
        layers = kid(p, "layers")[1:]
        geom = place(pad_shape(p), ax, ay, pang)
        drill = kid(p, "drill")
        pads.append(dict(num=p[1], kind=p[2], shape=p[3], x=ax, y=ay, ang=pang, layers=layers, net=val(p, "net", default=""),
                         geom=geom, size=floats(p, "size"), drill=float(drill[1]) if drill else 0.0))
    fps[props["Reference"]] = dict(ref=props["Reference"], lib=f[1], layer=val(f, "layer"), x=fx, y=fy, rot=fa,
                                    value=props.get("Value"), lcsc=props.get("LCSC", ""), attrs=attrs, pads=pads, props=props)

print("== 1. inventory ==")
top = sorted(r for r, f in fps.items() if f["layer"] == "F.Cu" and "exclude_from_bom" not in f["attrs"])
bot = sorted(r for r, f in fps.items() if f["layer"] == "B.Cu" and "exclude_from_bom" not in f["attrs"])
other = sorted(r for r, f in fps.items() if "exclude_from_bom" in f["attrs"])
print(f"  top BOM parts {len(top)}: {' '.join(top)}")
print(f"  bottom BOM parts {len(bot)}: {' '.join(bot)}")
print(f"  excluded (pads/test points/graphics) {len(other)}: {' '.join(other)}")

bom = {}
for r in csv.DictReader(open(f"{JLC}/lyra_ring_v15_bom_jlc.csv")):
    for d in r["Designator"].split(","):
        bom[d.strip()] = r
cpl = {r["Designator"]: r for r in csv.DictReader(open(f"{JLC}/lyra_ring_v15_cpl_jlc.csv"))}
hand = {}
for r in csv.DictReader(open(f"{JLC}/hand_parts_lcsc.csv")):
    for d in r["Refs"].split(","): hand[d.strip()] = r

print("== 2. BOM / CPL vs board ==")
if set(bom) != set(top): FAIL(f"BOM designators != top parts: only BOM {set(bom)-set(top)}, only board {set(top)-set(bom)}")
else: print(f"  BOM designators == top parts ({len(bom)})")
if set(cpl) != set(top): FAIL(f"CPL designators != top parts: only CPL {set(cpl)-set(top)}, only board {set(top)-set(cpl)}")
else: print(f"  CPL designators == top parts ({len(cpl)})")
if set(hand) != set(bot): FAIL(f"hand-part list != bottom parts: {set(hand)} vs {set(bot)}")
else: print(f"  hand-solder list == bottom parts ({' '.join(sorted(hand))})")
for r in top:
    f = fps[r]; b = bom.get(r, {}); c = cpl.get(r)
    if b and b["LCSC"] != f["lcsc"]: FAIL(f"{r}: BOM LCSC {b['LCSC']} != board field {f['lcsc']}")
    if b and b["Footprint"] != f["lib"].split(":")[-1]: FAIL(f"{r}: BOM footprint {b['Footprint']} != board {f['lib']}")
    if b and b["Comment"].split()[0] != f["value"].split()[0]: print(f"  note {r}: BOM comment '{b['Comment']}' vs value '{f['value']}'")
    if c:
        cx, cy = float(c["Mid X"][:-2]), float(c["Mid Y"][:-2]); crot = float(c["Rotation"])
        if abs(cx - f["x"]) > 1e-3 or abs(cy + f["y"]) > 1e-3: FAIL(f"{r}: CPL ({cx},{cy}) != footprint origin ({f['x']},{-f['y']})")
        if abs(((crot - f["rot"]) + 180) % 360 - 180) > 1e-3: FAIL(f"{r}: CPL rot {crot} != board {f['rot']}")
        if c["Layer"] != "Top": FAIL(f"{r}: CPL layer {c['Layer']}")
        # centroid of the copper pads vs the placement point
        u = unary_union([p["geom"] for p in f["pads"] if any(l.endswith(".Cu") for l in p["layers"])])
        bx = (u.bounds[0] + u.bounds[2]) / 2; by = (u.bounds[1] + u.bounds[3]) / 2
        off = math.hypot(bx - f["x"], by - f["y"])
        if off > 0.05: print(f"  WARN {r}: placement point is {off:.3f} mm from the pad-pattern centre ({bx-f['x']:+.3f},{by-f['y']:+.3f})")
for r in bot:
    if fps[r]["lcsc"] != hand.get(r, {}).get("LCSC"): FAIL(f"{r}: hand list LCSC {hand.get(r,{}).get('LCSC')} != board {fps[r]['lcsc']}")
print("  values:", ", ".join(f"{r}={fps[r]['value']}" for r in sorted(fps) if r[0] in "RCL" and r in top + bot))

print("== 3. pin -> net (compare with datasheets) ==")
for r in ["U1", "U2", "U3", "U5", "U6", "Q1", "Y1", "D1", "D2", "LED1", "AE1", "L3"]:
    f = fps[r]
    print(f"  {r} {f['value']} ({f['lib'].split(':')[-1]}, {f['layer']}, rot {f['rot']}):")
    print("     " + "  ".join(f"{p['num']}:{p['net']}" for p in sorted(f["pads"], key=lambda p: (len(p['num']), p['num']))))
nets_to_pads = collections.defaultdict(list)
for f in fps.values():
    for p in f["pads"]:
        if p["net"]: nets_to_pads[p["net"]].append(f"{f['ref']}.{p['num']}")
print("  nets:")
for n in sorted(nets_to_pads):
    print(f"     {n:14s} {' '.join(sorted(nets_to_pads[n]))}")
single = [n for n, v in nets_to_pads.items() if len(v) == 1 and not n.startswith("unconnected")]
if single: print("  WARN single-pad nets:", single)
unc = [f"{f['ref']}.{p['num']}" for f in fps.values() for p in f["pads"] if not p["net"] and any(l.endswith('.Cu') for l in p['layers'])]
print("  pads with no net:", unc)

# polarity / pin-1 report for JLC preview
print("== 4. pin-1 / cathode positions (board view, +x right, +y UP) ==")
for r in ["U1", "U2", "U3", "U6", "Q1", "Y1", "D1", "LED1", "AE1", "U5", "D2"]:
    f = fps[r]; p1 = [p for p in f["pads"] if p["num"] == "1"][0]
    dx, dy = p1["x"] - f["x"], -(p1["y"] - f["y"])
    quad = ("left" if dx < -0.05 else "right" if dx > 0.05 else "centre") + "/" + ("top" if dy > 0.05 else "bottom" if dy < -0.05 else "middle")
    print(f"  {r:5s} {f['layer']} rot {f['rot']:6.1f}: pad 1 at ({dx:+.2f},{dy:+.2f}) -> {quad}, net {p1['net']}")

# ---------------- copper items ----------------
items = []  # (layer, net, kind, geom, extra)
for f in fps.values():
    for p in f["pads"]:
        for l in p["layers"]:
            if l in CU: items.append((l, p["net"], "pad", p["geom"], f"{f['ref']}.{p['num']}"))
            if l == "*.Cu":
                for L in CU: items.append((L, p["net"], "pad", p["geom"], f"{f['ref']}.{p['num']}"))
segs = kids(B, "segment"); arcs = kids(B, "arc"); vias = kids(B, "via")
widths = collections.Counter()
for s in segs:
    a = floats(s, "start"); e = floats(s, "end"); w = float(val(s, "width")); widths[w] += 1
    items.append((val(s, "layer"), val(s, "net"), "track", LineString([a, e]).buffer(w / 2, 12) if a != e else Point(a).buffer(w / 2), f"seg@{a}"))
for s in arcs:
    a = floats(s, "start"); m = floats(s, "mid"); e = floats(s, "end"); w = float(val(s, "width")); widths[w] += 1
    items.append((val(s, "layer"), val(s, "net"), "track", LineString([a, m, e]).buffer(w / 2, 12), f"arc@{a}"))
via_list = []
for v in vias:
    at = floats(v, "at"); d = float(val(v, "size")); h = float(val(v, "drill")); ly = kid(v, "layers")[1:]
    via_list.append((at, d, h, val(v, "net"), ly))
    for l in CU:  # through vias: annulus on every copper layer (no remove-unused-layers flag in this file)
        items.append((l, val(v, "net"), "via", Point(at).buffer(d / 2, 24), f"via@{at[0]:.3f},{at[1]:.3f}"))
zones = 0
for z in kids(B, "zone"):
    net = val(z, "net")
    for fp_ in kids(z, "filled_polygon"):
        l = val(fp_, "layer"); pts = [(float(x[1]), float(x[2])) for x in kid(fp_, "pts")[1:] if x[0] == "xy"]
        if len(pts) > 2:
            items.append((l, net, "zone", Polygon(pts).buffer(0), f"zone {net}")); zones += 1
print("== 5. copper vs JLC 4-layer limits ==")
print(f"  {len(segs)} segments, {len(arcs)} arcs, {len(via_list)} vias, {zones} zone fills; track widths {dict(sorted(widths.items()))}")
if min(widths) < 0.09: FAIL(f"track narrower than 0.09 mm: {min(widths)}")
vd = collections.Counter((d, h) for _, d, h, _, _ in via_list)
print(f"  via (diameter, drill): {dict(vd)}")
for (d, h), n in vd.items():
    if h < 0.3: FAIL(f"via drill {h} < 0.3 (costs extra)")
    if d < 0.45: print(f"  WARN via diameter {d} < 0.45 with drill {h}: JLC prices 0.2/0.25 holes with <0.45 pads extra; 0.3 is the free drill")
    if (d - h) / 2 < 0.075: FAIL(f"via annular {(d-h)/2:.3f} < 0.075")

# Edge
edge = []
for g in kids(B, "gr_line") + kids(B, "gr_arc") + kids(B, "gr_poly") + kids(B, "gr_rect") + kids(B, "gr_circle"):
    if val(g, "layer") != "Edge.Cuts": continue
    if g[0] == "gr_line": edge.append(LineString([floats(g, "start"), floats(g, "end")]))
    elif g[0] == "gr_arc": edge.append(LineString([floats(g, "start"), floats(g, "mid"), floats(g, "end")]))
    elif g[0] == "gr_poly": pts = [(float(x[1]), float(x[2])) for x in kid(g, "pts")[1:]]; edge.append(LineString(pts + pts[:1]))
    else: print("  note: edge primitive", g[0])
outline = list(polygonize(unary_union(edge)))
outline.sort(key=lambda p: -p.area)
board = outline[0]
holes_in_outline = [p for p in outline[1:] if board.contains(p)]
bx0, by0, bx1, by1 = board.bounds
print(f"  outline: {len(edge)} edge pieces -> {len(outline)} closed loops; board {bx1-bx0:.3f} x {by1-by0:.3f} mm, area {board.area:.1f} mm2; cut-outs {len(holes_in_outline)}")
if bx1 - bx0 < 10 or by1 - by0 < 10: FAIL("board smaller than 10x10 (Economic PCBA minimum)")
edge_line = board.exterior

# per-layer clearances
rules = {("pad", "pad"): 0.15, ("pad", "track"): 0.10, ("pad", "via"): 0.10, ("pad", "zone"): 0.10,
         ("track", "track"): 0.09, ("track", "via"): 0.09, ("track", "zone"): 0.09, ("via", "via"): 0.09,
         ("via", "zone"): 0.09, ("zone", "zone"): 0.09}
worst = {}
for L in CU:
    li = [it for it in items if it[0] == L]
    geoms = [it[3] for it in li]; tree = STRtree(geoms)
    mind = 9; nviol = 0
    for i, it in enumerate(li):
        for j in tree.query(it[3].buffer(0.2)):
            if j <= i: continue
            jt = li[j]
            if it[1] == jt[1] and it[1]: continue
            d = it[3].distance(jt[3])
            k = tuple(sorted((it[2], jt[2]))); lim = rules[k]
            mind = min(mind, d)
            if d < lim - 1e-4:
                nviol += 1
                if nviol <= 8: FAIL(f"{L} {k} clearance {d:.3f} < {lim}: {it[4]} [{it[1]}] vs {jt[4]} [{jt[1]}]")
    # copper to edge
    ed = min(g.distance(edge_line) if board.contains(g) else -g.difference(board).area for g in geoms)
    outside = [it[4] for it in li if not board.buffer(1e-6).contains(it[3])]
    print(f"  {L}: {len(li)} items, min different-net gap {mind:.3f} mm, violations {nviol}, min copper-to-edge {ed:.3f} mm")
    if outside: FAIL(f"{L}: copper outside the outline: {outside[:5]}")
    elif ed < 0.2: FAIL(f"{L}: copper {ed:.3f} mm from the board edge (< 0.2)")

# holes
hl = [(Point(a), h, n) for a, d, h, n, _ in via_list] + [(Point(p['x'], p['y']), p['drill'], p['net']) for f in fps.values() for p in f['pads'] if p['drill']]
mh = 9
for (a, h1, n1), (b, h2, n2) in itertools.combinations(hl, 2):
    g = a.distance(b) - h1 / 2 - h2 / 2; mh = min(mh, g)
    if g < 0.2: FAIL(f"hole-to-hole {g:.3f} at {a.coords[0]}")
print(f"  min hole-to-hole (edge to edge) {mh:.3f} mm (JLC via 0.2)")
mhc = 9
for a, h, n in hl:
    for it in items:
        if it[1] != n and it[3].distance(a) - h / 2 < mhc:
            mhc = it[3].distance(a) - h / 2
print(f"  min drill-edge to other-net copper {mhc:.3f} mm (JLC 'via hole to track' 0.2)")
if mhc < 0.2: FAIL(f"hole to other-net copper {mhc:.3f} < 0.2")
mhe = min(edge_line.distance(a) - h / 2 for a, h, n in hl)
print(f"  min drill-edge to board edge {mhe:.3f} mm")

# mask openings between different-net pads (solder-mask dam)
dams = []
for side, mask in (("F", "F.Mask"), ("B", "B.Mask")):
    mp = [(p['geom'], p['net'], f"{f['ref']}.{p['num']}") for f in fps.values() for p in f['pads'] if mask in p['layers']]
    for (g1, n1, r1), (g2, n2, r2) in itertools.combinations(mp, 2):
        if n1 != n2 and g1.distance(g2) < 0.25:
            dams.append((round(g1.distance(g2), 3), r1, r2))
dams.sort()
print(f"  tightest different-net pad gaps (mask dam; JLC green min 0.10): {dams[:6]}")

# ---------------- gerber cross-check ----------------
print("== 6. gerbers vs board ==")
G = f"{JLC}/gerbers"
def gerber_flashes(path):
    txt = open(path).read(); fmt = re.search(r"%FSLAX(\d)(\d)Y", txt); dec = int(fmt.group(2))
    out = []; x = y = 0; cur = None
    for cmd in re.split(r"\*\s*", txt):
        cmd = cmd.lstrip("%\n\r ")
        m = re.match(r"^(?:G0?1)?(?:X(-?\d+))?(?:Y(-?\d+))?D0?([123])$", cmd)
        if re.match(r"^D(\d{2,})$", cmd): cur = cmd
        elif m:
            if m.group(1): x = int(m.group(1)) / 10 ** dec
            if m.group(2): y = int(m.group(2)) / 10 ** dec
            if m.group(3) == "3": out.append((x, -y, cur))
    return out
paste = gerber_flashes(f"{G}/lyra_ring-F_Paste.gtp")
paste_pads = [(p['x'], p['y'], f"{f['ref']}.{p['num']}") for f in fps.values() for p in f['pads'] if "F.Paste" in p['layers']]
pp = STRtree([Point(x, y) for x, y, _ in paste])
miss = [r for x, y, r in paste_pads if Point(x, y).distance(pp.geometries[pp.nearest(Point(x, y))]) > 0.01]
print(f"  F.Paste: {len(paste)} flashes in gerber, {len(paste_pads)} pads with paste on board; pads with no flash at their centre: {miss}")
txt = open(f"{G}/lyra_ring-F_Paste.gtp").read()
print(f"  F.Paste regions (G36, e.g. split paste on exposed pads): {txt.count('G36')}")
drl = open(f"{G}/lyra_ring-PTH.drl").read()
tools = dict(re.findall(r"^T(\d+)C([\d.]+)", drl, re.M))
hits = []; cur = None
for line in drl.splitlines():
    if re.match(r"^T\d+$", line): cur = line[1:]
    m = re.match(r"^X(-?[\d.]+)Y(-?[\d.]+)$", line)
    if m: hits.append((float(m.group(1)), -float(m.group(2)), float(tools[cur])))
print(f"  PTH drill: tools {tools}, {len(hits)} hits; board vias {len(via_list)} + PTH pads {sum(1 for f in fps.values() for p in f['pads'] if p['drill'])}")
vt = STRtree([Point(a) for a, *_ in via_list])
bad = [(x, y) for x, y, d in hits if Point(x, y).distance(vt.geometries[vt.nearest(Point(x, y))]) > 0.002]
if bad or len(hits) != len(via_list): FAIL(f"drill hits do not match vias: {len(hits)} vs {len(via_list)}, unmatched {bad[:5]}")
else: print("  every drill hit sits on a via and every via has a hit")
npth = open(f"{G}/lyra_ring-NPTH.drl").read()
print(f"  NPTH file has hits: {bool(re.search(r'^X', npth, re.M))}")
gm = open(f"{G}/lyra_ring-Edge_Cuts.gm1").read()
co = re.findall(r"^X(-?\d+)Y(-?\d+)D0[12]", gm, re.M); xs = [int(a) / 1e6 for a, b in co]; ys = [int(b) / 1e6 for a, b in co]
print(f"  Edge_Cuts gerber extents {max(xs)-min(xs):.3f} x {max(ys)-min(ys):.3f} mm (board file {bx1-bx0:.3f} x {by1-by0:.3f})")
for fn, want in [("F_Cu.gtl", "Copper,L1,Top"), ("In1_Cu.g1", "Copper,L2,Inr"), ("In2_Cu.g2", "Copper,L3,Inr"), ("B_Cu.gbl", "Copper,L4,Bot")]:
    t = open(f"{G}/lyra_ring-{fn}").read()
    ff = re.search(r"%TF.FileFunction,([^*]*)\*%", t).group(1)
    print(f"  {fn}: FileFunction {ff}", "" if ff.startswith(want) else "  <-- UNEXPECTED")
# what is on In1 / In2
for L in ("In1.Cu", "In2.Cu"):
    zl = collections.Counter(it[1] for it in items if it[0] == L and it[2] == "zone")
    tl = collections.Counter(it[1] for it in items if it[0] == L and it[2] == "track")
    za = sum(it[3].area for it in items if it[0] == L and it[2] == "zone")
    print(f"  {L}: zone fill {za:.1f} mm2 of {board.area:.1f} by net {dict(zl)}; tracks by net {dict(tl)}")

print("\nRESULT:", "PASS" if not fails else f"{len(fails)} FAIL(s)")
for f in fails: print("  -", f)

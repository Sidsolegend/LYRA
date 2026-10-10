#!/bin/bash
# Full pre-order audit of the LYRA ring board. Every check is an independent tool, so a mistake
# in one (e.g. the generator) is caught by another (KiCad's own netlist / DRC / Gerber reader).
#   1 schematic regenerated from gen_sch.py PARTS        5 JLC export: Gerbers (all 4 copper layers),
#   2 KiCad netlist == PARTS, pin for pin                  drill, BOM, CPL; BOM refs == CPL refs ==
#   3 ERC (schematic rules)                                board parts; every LCSC code exists at JLC
#   4 DRC + schematic parity on the board                6 3D fit of the real board in the ring
set -e
cd "$(dirname "$0")"
K=/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli
KPY=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3
TMP=$(mktemp -d)
echo "== 1 schematic"; $KPY gen_sch.py 2>&1 | grep -v "assert\|leak"
echo "== 2 netlist";   $K sch export netlist -o lyra_ring.net lyra_ring.kicad_sch >/dev/null 2>&1; $KPY check_netlist.py 2>&1 | tail -1
echo "== 3 ERC";       $K sch erc --severity-error -o $TMP/erc.rpt lyra_ring.kicad_sch >/dev/null 2>&1; grep "ERC messages" $TMP/erc.rpt
echo "== 4 DRC";       $K pcb drc --severity-all --schematic-parity --format json -o $TMP/drc.json lyra_ring.kicad_pcb >/dev/null 2>&1
python3 -c "
import json; d=json.load(open('$TMP/drc.json'))
print('violations', len(d['violations']), '| unconnected', len(d['unconnected_items']), '| schematic parity', len(d['schematic_parity']))
for v in d['violations'] + d['unconnected_items'] + d['schematic_parity']: print('  ', v['severity'], v['type'], v['description'][:90])"
echo "== 5 JLC files"; bash export_jlc.sh >/dev/null
python3 - <<'E'
import csv, zipfile, json, urllib.request
z = zipfile.ZipFile('jlc/lyra_ring_gerbers.zip'); names = z.namelist()
need = ['F_Cu', 'In1_Cu', 'In2_Cu', 'B_Cu', 'F_Mask', 'B_Mask', 'F_Paste', 'Edge_Cuts', 'PTH.drl', 'NPTH.drl']
print('gerber zip has', len(names), 'files; missing:', [n for n in need if not any(n in x for x in names)] or 'none')
job = json.loads(z.read([n for n in names if n.endswith('gbrjob')][0]))
print('job file: layers', job['GeneralSpecs']['LayerNumber'], ', thickness', job['GeneralSpecs'].get('BoardThickness'), 'mm, size',
      job['GeneralSpecs']['Size'])
bom = list(csv.DictReader(open('jlc/lyra_ring_bom_jlc.csv'))); cpl = list(csv.DictReader(open('jlc/lyra_ring_cpl_jlc.csv')))
brefs = sorted(r for b in bom for r in b['Designator'].split(',')); crefs = sorted(c['Designator'] for c in cpl)
print('BOM refs', len(brefs), '| CPL refs', len(crefs), '| match:', brefs == crefs, '| all top side:', all(c['Layer'] == 'Top' for c in cpl))
URL = 'https://jlcpcb.com/api/overseas-pcb-order/v1/shoppingCart/smtGood/selectSmtComponentList'
bad = []
for b in bom:
    body = json.dumps({"keyword": b['LCSC'], "currentPage": 1, "pageSize": 5}).encode()
    r = urllib.request.Request(URL, data=body, headers={'Content-Type': 'application/json', 'User-Agent': 'Mozilla/5.0'})
    hit = [x for x in json.load(urllib.request.urlopen(r, timeout=30))['data']['componentPageInfo']['list'] or [] if x['componentCode'] == b['LCSC']]
    need_n = 3 * len(b['Designator'].split(','))
    if not hit or hit[0]['stockCount'] < need_n: bad.append((b['LCSC'], b['Comment'], hit[0]['stockCount'] if hit else 'NOT FOUND'))
print('LCSC parts found at JLC with stock for 3 boards:', len(bom) - len(bad), '/', len(bom), bad or '')
E
echo "== 6 3D fit"; $K pcb export glb --subst-models -o $TMP/board.glb lyra_ring.kicad_pcb >/dev/null 2>&1
# python with trimesh + manifold3d (set VENV to a virtualenv that has them; default: python3 on PATH)
PY=${VENV:+$VENV/bin/python}; PY=${PY:-python3}
(cd .. && $PY check_board_3d.py $TMP/board.glb | tail -6)
rm -rf $TMP

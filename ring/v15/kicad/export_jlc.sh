#!/bin/bash
# export_jlc.sh [board.kicad_pcb] : final JLCPCB order files for v1.5 into ./jlc/
#   Gerbers (no bottom paste: JLC assembles the top only, Economic PCBA) + drill + BOM + top-side CPL, zipped.
#   Refuses to export unless DRC shows 0 unconnected, 0 copper errors and 0 schematic-parity issues
#   (courtyard-overlap notices are allowed: they are placement-spacing hints, not copper rules).
set -e
cd "$(dirname "$0")"
PCB=${1:-lyra_ring.kicad_pcb}
K=/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli
$K pcb drc --severity-all --schematic-parity --format json -o jlc_drc.json "$PCB" >/dev/null 2>&1 || true
python3 - <<'EOF'
import json, sys
d = json.load(open('jlc_drc.json'))
bad = [v for v in d['violations'] if v['severity'] == 'error' and v['type'] != 'courtyards_overlap']
print('DRC: %d copper/other errors, %d unconnected, %d parity issues' % (len(bad), len(d['unconnected_items']), len(d['schematic_parity'])))
for v in bad[:10]: print('  ', v['type'], v['description'][:90])
if bad or d['unconnected_items'] or d['schematic_parity']: sys.exit('not exporting: fix the board first')
EOF
rm -rf jlc && mkdir -p jlc/gerbers
$K pcb export gerbers --layers "F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts" \
   --subtract-soldermask -o jlc/gerbers/ "$PCB" >/dev/null
$K pcb export drill --format excellon --excellon-separate-th --generate-map --map-format gerberx2 -o jlc/gerbers/ "$PCB" >/dev/null
rm -f jlc/gerbers/*.gbrjob
$K pcb export pos --format csv --units mm --side front -o jlc/pos_front.csv "$PCB" >/dev/null
cp lyra_ring_bom_jlc.csv jlc/lyra_ring_v15_bom_jlc.csv
python3 - <<'EOF'
import csv
bom = {r for b in csv.DictReader(open('jlc/lyra_ring_v15_bom_jlc.csv')) for r in b['Designator'].split(',')}
rows = list(csv.DictReader(open('jlc/pos_front.csv'))); seen = set()
with open('jlc/lyra_ring_v15_cpl_jlc.csv', 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['Designator', 'Mid X', 'Mid Y', 'Layer', 'Rotation'])
    for r in rows:
        if r['Ref'] in bom: w.writerow([r['Ref'], r['PosX'] + 'mm', r['PosY'] + 'mm', 'Top', r['Rot']]); seen.add(r['Ref'])
missing = sorted(bom - seen)
print('CPL: %d parts on top; missing from CPL: %s' % (len(seen), missing or 'none'))
if missing: raise SystemExit('BOM part not on the top side: ' + ', '.join(missing))
EOF
rm jlc/pos_front.csv
cp hand_parts_lcsc.csv jlc/ 2>/dev/null || true
(cd jlc/gerbers && zip -q ../lyra_ring_v15_gerbers.zip *)
grep -h "^T[0-9]*C" jlc/gerbers/*PTH.drl | sort -u | sed 's/^/drill sizes: /'
ls jlc

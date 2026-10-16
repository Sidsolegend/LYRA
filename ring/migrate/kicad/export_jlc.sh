#!/bin/bash
# Export JLCPCB order files from lyra_ring.kicad_pcb into ./jlc/:
#   lyra_ring_gerbers.zip (Gerbers + Excellon drill), lyra_ring_bom_jlc.csv, lyra_ring_cpl_jlc.csv
# Run after route.py and a clean DRC. Check part rotations in JLC's 3D preview before paying.
set -e
cd "$(dirname "$0")"
K=/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli
OUT=jlc; rm -rf "$OUT"; mkdir -p "$OUT/gerbers"
$K pcb export gerbers --layers "F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts" \
   --subtract-soldermask --no-x2 --use-drill-file-origin -o "$OUT/gerbers/" lyra_ring.kicad_pcb >/dev/null
$K pcb export drill --format excellon --excellon-separate-th --drill-origin plot --excellon-units mm \
   --generate-map --map-format gerberx2 -o "$OUT/gerbers/" lyra_ring.kicad_pcb >/dev/null
(cd "$OUT/gerbers" && zip -q ../lyra_ring_gerbers.zip *)
$K pcb export pos --side front --format csv --units mm --exclude-dnp -o "$OUT/pos_raw.csv" lyra_ring.kicad_pcb >/dev/null
cp lyra_ring_bom_jlc.csv "$OUT/"
python3 - "$OUT" <<'E'
# KiCad pos -> JLC CPL (Designator, Mid X, Mid Y, Layer, Rotation); skip bare pads (no LCSC part)
import csv, sys
out = sys.argv[1]
bom_refs = set()
for r in csv.DictReader(open(f'{out}/lyra_ring_bom_jlc.csv')):
    bom_refs.update(x.strip() for x in r['Designator'].split(','))
rows = list(csv.DictReader(open(f'{out}/pos_raw.csv')))
with open(f'{out}/lyra_ring_cpl_jlc.csv', 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['Designator', 'Mid X', 'Mid Y', 'Layer', 'Rotation'])
    n = 0
    for r in rows:
        if r['Ref'] not in bom_refs: continue
        w.writerow([r['Ref'], r['PosX'] + 'mm', r['PosY'] + 'mm', 'Top' if r['Side'] == 'top' else 'Bottom', r['Rot']]); n += 1
missing = bom_refs - {r['Ref'] for r in rows}
print('CPL rows', n, '| BOM refs without a footprint:', sorted(missing) or 'none')
E
rm "$OUT/pos_raw.csv"
ls -la "$OUT"

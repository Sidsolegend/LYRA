#!/bin/bash
# v2 manufacturing files -> jlc/: island (4-layer 0.6 mm, both sides assembled), lens disc (4-layer 0.6 mm,
# LED on top), flex tail (no parts). Island BOM/CPL from gen_sch.py's BOM (both sides in the CPL).
set -e; cd "$(dirname "$0")"
K=/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli
rm -rf jlc; mkdir -p jlc
for b in lyra_ring lyra_disc lyra_tail; do
  d=jlc/$b; mkdir -p $d
  L="F.Cu,B.Cu,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts"
  [ $b != lyra_tail ] && L="F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts"
  $K pcb export gerbers --layers "$L" --subtract-soldermask --no-x2 -o $d/ $b.kicad_pcb >/dev/null
  $K pcb export drill --format excellon --excellon-separate-th -o $d/ $b.kicad_pcb >/dev/null
  (cd $d && zip -q ../${b}_gerbers.zip *)
done
cp lyra_ring_bom_jlc.csv jlc/
$K pcb export pos --side both --format csv --units mm --exclude-dnp -o jlc/pos_raw.csv lyra_ring.kicad_pcb >/dev/null
python3 - <<'P'
import csv
refs = {r.strip() for b in csv.DictReader(open('jlc/lyra_ring_bom_jlc.csv')) for r in b['Designator'].split(',')}
rows = [r for r in csv.DictReader(open('jlc/pos_raw.csv')) if r['Ref'] in refs]
with open('jlc/lyra_ring_cpl_jlc.csv', 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['Designator', 'Mid X', 'Mid Y', 'Layer', 'Rotation'])
    for r in rows: w.writerow([r['Ref'], r['PosX'] + 'mm', r['PosY'] + 'mm', 'Top' if r['Side'] == 'top' else 'Bottom', r['Rot']])
print('island CPL', len(rows), 'parts (top %d, bottom %d) | BOM refs %d' % (sum(r['Side'] == 'top' for r in rows), sum(r['Side'] != 'top' for r in rows), len(refs)))
P
rm jlc/pos_raw.csv
# lens disc: one part (LED1, centre, top)
$K pcb export pos --side front --format csv --units mm -o jlc/disc_pos.csv lyra_disc.kicad_pcb >/dev/null
python3 - <<'P'
import csv
r = [x for x in csv.DictReader(open('jlc/disc_pos.csv')) if x['Ref'] == 'LED1'][0]
csv.writer(open('jlc/lyra_disc_bom_jlc.csv', 'w', newline='')).writerows([['Comment', 'Designator', 'Footprint', 'LCSC'], ['KT-0805G green', 'LED1', 'LED_0805_2012Metric', 'C2297']])
csv.writer(open('jlc/lyra_disc_cpl_jlc.csv', 'w', newline='')).writerows([['Designator', 'Mid X', 'Mid Y', 'Layer', 'Rotation'], ['LED1', r['PosX'] + 'mm', r['PosY'] + 'mm', 'Top', r['Rot']]])
P
rm jlc/disc_pos.csv
ls jlc

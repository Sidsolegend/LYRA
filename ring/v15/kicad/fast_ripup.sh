#!/bin/bash
# one quick rip-up pass over every open net (coarser 0.05 mm grid), keeping only improvements
cd "$(dirname "$0")"
K=/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli
$K pcb drc --severity-all --schematic-parity --format json -o drc.json lyra_ring.kicad_pcb >/dev/null 2>&1
nets=$(python3 -c "import json;d=json.load(open('drc.json'));print(' '.join(sorted(set(i['description'].split('[')[1].split(']')[0] for u in d['unconnected_items'] for i in u['items'] if '[' in i['description']))))")
echo "open nets: $nets"
for n in $nets; do echo "== $n"; GRID=0.05 ./try.sh $n 4 2>&1 | grep -E "before|KEPT"; done
$K pcb drc --severity-all --schematic-parity --format json -o drc.json lyra_ring.kicad_pcb >/dev/null 2>&1
python3 -c "import json;d=json.load(open('drc.json'));e=[v for v in d['violations'] if v['severity']=='error'];print('FINAL errors',len(e),'| unconnected',len(d['unconnected_items']))"

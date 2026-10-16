#!/bin/bash
# v2 island finishing pass after route.py: widen necked tracks, close leftover connections (finish2.py A*),
# stitch GND fills to the In1 plane, drop dangling stubs, re-check. Rules: 0.1 mm clearance/track, 0.45/0.2 vias.
set -e
cd "$(dirname "$0")"
KPY=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3
K=/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli
export TW_POWER=0.2 TW_DEF=0.1 VIA_D=0.45 VIA_H=0.3 HOLE_CLR=0.25 ONLY_LAYERS=${ONLY_LAYERS:-}
drc() { $K pcb drc --severity-all --schematic-parity --format json -o drc.json lyra_ring.kicad_pcb >/dev/null 2>&1 || true
        python3 -c "import json;d=json.load(open('drc.json'));e=[v for v in d['violations'] if v['severity']=='error'];print('  DRC errors',len(e),'| unconnected',len(d['unconnected_items']),'| parity',len(d['schematic_parity']))"; }
$KPY widen.py lyra_ring.kicad_pcb 0.09 2>&1 | grep -v "wxApp\|stdpbase"
drc
for pass in 1 2 3; do
  $KPY finish2.py lyra_ring.kicad_pcb drc.json 0.115 2>&1 | grep -v "wxApp\|stdpbase" | tail -3
  drc
done
$KPY stitch.py lyra_ring.kicad_pcb 2>&1 | grep -v "wxApp\|stdpbase" | tail -3
drc
$KPY cleanup.py lyra_ring.kicad_pcb drc.json 2>&1 | grep -v "wxApp\|stdpbase" | tail -3
drc

#!/bin/bash
# Full nRF board flow: strip + place -> route (VCHG last) -> clean dangling + stitch 3V3/GND -> route -> VCHG -> report.
cd "$(dirname "$0")"
KPY=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3; K=/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli
PY=../../.venv/bin/python
q() { grep -v -i "wx\|fontconfig\|memory leak\|stdpbase\|image handler"; }
drc() { cp lyra_ring.kicad_pro ${1%.kicad_pcb}.kicad_pro; cp lyra_ring.kicad_sch ${1%.kicad_pcb}.kicad_sch; $K pcb drc --severity-all --schematic-parity --format json -o $2 $1 >/dev/null 2>&1; }
dangle() { for i in 1 2 3 4 5 6 7 8; do drc nrf_routed.kicad_pcb cl.json; n=$(python3 -c "import json;d=json.load(open('cl.json'));print(sum(v['type'] in ('track_dangling','via_dangling') for v in d['violations']))"); [ "$n" = 0 ] && break; $KPY cleanup.py nrf_routed.kicad_pcb cl.json 2>&1 | q >/dev/null; done; echo "dangling left: $n"; }
[ "$1" = "keep" ] || { ./nrf_make.sh; rm -f nrf_routed.kicad_pcb; }
SKIP=VCHG GRID=0.025 $PY -u nrf_route.py 6
for k in 1 2; do
  dangle; drc nrf_routed.kicad_pcb r0.json
  $KPY nrf_stitch.py nrf_routed.kicad_pcb r0.json 2>&1 | q | grep -c "via at" | sed 's/^/stitch vias: /'
  $KPY gnd_stitch.py nrf_routed.kicad_pcb 2>&1 | q | tail -1
  $KPY gnd_stitch2.py nrf_routed.kicad_pcb nrf_routed.kicad_pcb 2>&1 | q | tail -1
  SKIP=VCHG GRID=0.025 $PY -u nrf_route.py 4
done
ONLY=VCHG GRID=0.025 $PY -u nrf_route.py 2
dangle; drc nrf_routed.kicad_pcb r0.json
python3 -c "
import json,collections;d=json.load(open('r0.json'))
print('FINAL errors',collections.Counter(v['type'] for v in d['violations'] if v['severity']=='error'))
print('FINAL open',collections.Counter(u['items'][0]['description'].split('[')[1].split(']')[0] for u in d['unconnected_items']), 'parity', len(d.get('schematic_parity',[])))"

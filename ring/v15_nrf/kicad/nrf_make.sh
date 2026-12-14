#!/bin/bash
# strip v1.5's MCU corner -> place the nRF section -> clear colliding old copper. Output: nrf_stage1.kicad_pcb
cd "$(dirname "$0")"
KPY=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3; K=/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli
q() { grep -v -i "wx\|fontconfig\|memory leak\|stdpbase"; }
$KPY nrf_board.py strip v15_original.kicad_pcb nrf_strip.kicad_pcb 2>&1 | q
$KPY nrf_board.py build nrf_strip.kicad_pcb place_nrf.json nrf_stage1.kicad_pcb 2>&1 | q
cp lyra_ring.kicad_pro nrf_stage1.kicad_pro; cp lyra_ring.kicad_sch nrf_stage1.kicad_sch
for i in 1 2 3 4; do
  $K pcb drc --severity-all --schematic-parity --format json -o d1.json nrf_stage1.kicad_pcb >/dev/null 2>&1
  r=$($KPY nrf_clean.py nrf_stage1.kicad_pcb d1.json 2>&1 | q); echo "clean $i: $r"; [ "$r" = "removed 0" ] && break
done
python3 -c "
import json,collections;d=json.load(open('d1.json'))
print('errors',collections.Counter(v['type'] for v in d['violations'] if v['severity']=='error'))
print('unconnected',len(d['unconnected_items']), 'parity',collections.Counter(v['type'] for v in d.get('schematic_parity',[])))
for v in d.get('schematic_parity',[])[:8]: print('  ',v['description'][:110])"

#!/bin/bash
# try.sh NET [penalty]: rip-up attempt from nrf_routed.kicad_pcb; keep it only if unconnected drops and errors don't rise
cd "$(dirname "$0")"
KPY=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3
K=/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli
export TW_POWER=${TW_POWER:-0.2} TW_DEF=0.1 VIA_D=0.45 VIA_H=0.3 HOLE_CLR=0.25 GRID=${GRID:-0.025} EDGE=0.26 CLR=0.104 VIA_PAD_OVERLAP=${VIA_PAD_OVERLAP:-0.15}
score() { $K pcb drc --severity-all --format json -o $2 $1 >/dev/null 2>&1; python3 -c "
import json;d=json.load(open('$2'));print(len([v for v in d['violations'] if v['severity']=='error']),len(d['unconnected_items']))"; }
cp lyra_ring.kicad_pro cand.kicad_pro; cp lyra_ring.kicad_sch cand.kicad_sch; cp lyra_ring.kicad_pro nrf_routed.kicad_pro; cp lyra_ring.kicad_sch nrf_routed.kicad_sch
read e0 u0 < <(score nrf_routed.kicad_pcb base.json)
RR_PCB=nrf_routed.kicad_pcb $KPY ripup.py $1 cand.kicad_pcb ${2:-4} 2>&1 | grep -v "wxApp\|stdpbase\|Fontconfig"
[ -f cand.kicad_pcb ] || { echo "no candidate"; exit 1; }
read e1 u1 < <(score cand.kicad_pcb cand.json)
echo "before: $e0 err / $u0 open   after: $e1 err / $u1 open"
if [ "$u1" -lt "$u0" ] && [ "$e1" -le "$e0" ]; then cp cand.kicad_pcb nrf_routed.kicad_pcb; echo KEPT; else echo REJECTED; fi
mv cand.kicad_pcb last_cand.kicad_pcb
python3 -c "
import json
a=json.load(open('base.json'));b=json.load(open('cand.json'))
f=lambda d:sorted(set(i['description'].split('[')[1].split(']')[0] for u in d['unconnected_items'] for i in u['items'] if '[' in i['description']))
from collections import Counter
ca=Counter(u['items'][0]['description'].split('[')[1].split(']')[0] for u in a['unconnected_items']);cb=Counter(u['items'][0]['description'].split('[')[1].split(']')[0] for u in b['unconnected_items'])
print('open nets before',dict(ca));print('open nets after ',dict(cb))
ea=Counter(v['type'] for v in a['violations'] if v['severity']=='error');eb=Counter(v['type'] for v in b['violations'] if v['severity']=='error');print('new errors',dict(eb-ea))
for v in b['violations']:
  if v['severity']=='error' and v['type'] not in ('courtyards_overlap','starved_thermal'): print('  ',v['type'],[(i['description'][:40],round(i['pos']['x'],2),round(i['pos']['y'],2)) for i in v['items']])"

#!/bin/bash
# Rip-up rounds over every open net (ripup.py via nrf_try.sh): keeps a change only if open count drops and errors don't rise.
cd "$(dirname "$0")"
K=/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli
for round in 1 2 3; do
  cp lyra_ring.kicad_pro nrf_routed.kicad_pro; cp lyra_ring.kicad_sch nrf_routed.kicad_sch
  $K pcb drc --severity-all --format json -o rr.json nrf_routed.kicad_pcb >/dev/null 2>&1
  nets=$(python3 -c "import json;d=json.load(open('rr.json'));print(' '.join(sorted(set(i['description'].split('[')[1].split(']')[0] for u in d['unconnected_items'] for i in u['items'] if '[' in i['description']))))")
  echo "round $round open nets: $nets"; [ -z "$nets" ] && break
  for n in $nets; do for pen in 4 2; do echo "== $n pen $pen"; ./nrf_try.sh $n $pen 2>&1 | grep -E "before|KEPT|REJECTED|no candidate|already"; done; done
done
cp lyra_ring.kicad_pro nrf_routed.kicad_pro; $K pcb drc --severity-all --schematic-parity --format json -o r0.json nrf_routed.kicad_pcb >/dev/null 2>&1
python3 -c "
import json,collections;d=json.load(open('r0.json'))
print('RIPUP FINAL errors',collections.Counter(v['type'] for v in d['violations'] if v['severity']=='error'))
print('RIPUP FINAL open',collections.Counter(u['items'][0]['description'].split('[')[1].split(']')[0] for u in d['unconnected_items']), 'parity', len(d.get('schematic_parity',[])))"

#!/bin/bash
# v1.5: generate -> Freerouting -> finishing passes -> rip-up/re-route loop on what is left
cd "$(dirname "$0")"
KPY=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3
$KPY gen_pcb.py 2>&1 | grep -v "wxApp\|stdpbase\|Fontconfig" | tail -2
$KPY route.py ~/Desktop/LYRA/ring/kicad/tools/freerouting-2.5.0.jar 80 2>&1 | grep -v WARNING | tail -1
./finish_v2.sh 2>&1 | grep "DRC errors" | tail -1
open_nets() { python3 -c "import json;d=json.load(open('drc.json'));print(' '.join(sorted(set(i['description'].split('[')[1].split(']')[0] for u in d['unconnected_items'] for i in u['items'] if '[' in i['description']))))"; }
for round in 1 2; do for pen in 4 1.5; do
  for n in $(open_nets); do echo "== $n pen $pen"; ./try.sh $n $pen 2>&1 | grep -E "before|KEPT"; done
done; done
/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli pcb drc --severity-all --schematic-parity --format json -o drc.json lyra_ring.kicad_pcb >/dev/null 2>&1
python3 -c "import json;d=json.load(open('drc.json'));e=[v for v in d['violations'] if v['severity']=='error'];print('FINAL errors',len(e),'| unconnected',len(d['unconnected_items']))"

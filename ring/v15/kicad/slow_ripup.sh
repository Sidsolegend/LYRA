#!/bin/bash
# full-resolution rip-up (0.025 mm grid), 2 rounds x 2 penalties over every open net, keeping only improvements
cd "$(dirname "$0")"
K=/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli
drc() { $K pcb drc --severity-all --schematic-parity --format json -o drc.json lyra_ring.kicad_pcb >/dev/null 2>&1; }
open_nets() { python3 -c "import json;d=json.load(open('drc.json'));print(' '.join(sorted(set(i['description'].split('[')[1].split(']')[0] for u in d['unconnected_items'] for i in u['items'] if '[' in i['description']))))"; }
step=0
for round in 1 2; do for pen in 4 1.5; do
  drc; nets=$(open_nets); n=$(echo $nets | wc -w | tr -d ' ')
  echo "### round $round pen $pen: $n nets: $nets"
  i=0; for net in $nets; do i=$((i+1))
    echo "== $net"; GRID=0.025 ./try.sh $net $pen 2>&1 | grep -E "before|KEPT"; done
done; done
drc; python3 -c "import json;d=json.load(open('drc.json'));e=[v for v in d['violations'] if v['severity']=='error'];print('FINAL errors',len(e),'| unconnected',len(d['unconnected_items']))"

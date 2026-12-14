#!/bin/bash
# variant.sh DIR PASSES : full route of the placed board in DIR (Freerouting, finishing, GND stitch, 3 rip-up passes)
cd "$1"
KPY=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3
K=/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli
$KPY route.py ~/Desktop/LYRA/ring/kicad/tools/freerouting-2.5.0.jar $2 2>&1 | grep -E "Auto-routing stage|routed \+"
./finish_v2.sh 2>&1 | tail -1
$K pcb drc --severity-all --schematic-parity --format json -o drc.json lyra_ring.kicad_pcb >/dev/null 2>&1
$KPY solid_starved.py lyra_ring.kicad_pcb drc.json 2>&1 | grep pads
$KPY gnd_stitch2.py lyra_ring.kicad_pcb lyra_ring.kicad_pcb 2>&1 | grep "added"
cp lyra_ring.kicad_pcb routed.kicad_pcb
for i in 1 2 3; do ./fast_ripup.sh | grep -E "FINAL"; done

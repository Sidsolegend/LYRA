#!/bin/bash
# Route N times (Freerouting + finisher) and keep the board with the fewest unconnected items
# and no copper violations as lyra_ring_best.kicad_pcb.   usage: ./best_of.sh [N]
cd "$(dirname "$0")"
KP=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3
K=/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli
N=${1:-2}; BEST=999
[ -f best_score.txt ] && BEST=$(cat best_score.txt)
for run in $(seq 1 $N); do
  $KP gen_pcb.py >/dev/null 2>&1
  $KP route.py tools/freerouting-2.5.0.jar 150 >/dev/null 2>&1
  $KP route.py tools/freerouting-2.5.0.jar 100 --keep >/dev/null 2>&1
  for i in 1 2; do $K pcb drc --refill-zones -o drc.rpt lyra_ring.kicad_pcb >/dev/null 2>&1; $KP finish.py >/dev/null 2>&1; done
  $K pcb drc --refill-zones -o drc.rpt lyra_ring.kicad_pcb >/dev/null 2>&1
  U=$(grep -c "^\[unconnected_items\]" drc.rpt)
  V=$(grep -c -E "^\[(clearance|shorting_items|hole_clearance|hole_to_hole|tracks_crossing|copper_edge_clearance|track_width)\]" drc.rpt)
  echo "run $run: unconnected $U, copper violations $V"
  if [ "$V" -eq 0 ] && [ "$U" -lt "$BEST" ]; then
    BEST=$U; echo $BEST > best_score.txt; cp lyra_ring.kicad_pcb lyra_ring_best.kicad_pcb; cp drc.rpt drc_best.rpt; echo "  -> new best"
  fi
done
echo "best: $BEST unconnected (lyra_ring_best.kicad_pcb)"

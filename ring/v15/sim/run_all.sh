#!/bin/bash
# LYRA ring v1.5: run every simulation / check, print one summary.
#   bash sim/run_all.sh            (PY=/path/to/python if your python3 lacks manifold3d: pip install manifold3d)
# 1 electrical + energy (sim_power.py)  2 firmware logic on the host (fw_test.cpp)  3 ring build + assembly
# checks (build_ring.py)  4 real routed board in the ring (check_board_3d.py)  5 full assembly with solder, wires and
# tape (fit_assembly.py)  6 lantern dock + bayonet (build_dock.py)
cd "$(dirname "$0")/.." || exit 1
PY=${PY:-python3}
K=/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli
TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT
declare -a NAMES RESULTS
step() {   # step NAME command...
  echo; echo "=== $1"
  if "${@:2}" > "$TMP/out" 2>&1; then r=PASS; else r=FAIL; fi
  grep -vE "RuntimeWarning|center_mass|^\s*$" "$TMP/out" | grep -E "PASS|FAIL|WARN|INFO|RESULT|collision|twist|bayonet|contacts|joint|ring vs|Error|Traceback" | grep -v "STL is a clean solid" | sed 's/^/  /'
  NAMES+=("$1"); RESULTS+=("$r")
}
step "electrical + energy" "$PY" sim/sim_power.py
step "firmware logic" bash -c "c++ -std=c++17 -Wall -Isim/fw_mock -o '$TMP/fw_test' sim/fw_test.cpp && '$TMP/fw_test'"
step "ring build + assembly" env VARIANT=A "$PY" build_ring.py
step "board in the ring (3D)" bash -c "'$K' pcb export glb --subst-models -o kicad/board.glb kicad/lyra_ring.kicad_pcb >/dev/null 2>&1 && '$PY' check_board_3d.py kicad/board.glb"
step "full assembly (solder, wires)" bash -c "/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 sim/dump_pads.py kicad/lyra_ring.kicad_pcb kicad/pads.json >/dev/null 2>&1 && '$PY' sim/fit_assembly.py kicad/board.glb"
step "lantern dock + bayonet" bash -c "cd ../lantern && RING=v15 '$PY' build_dock.py"
echo; echo "=== SUMMARY"
for i in "${!NAMES[@]}"; do printf '  %-26s %s\n' "${NAMES[$i]}" "${RESULTS[$i]}"; done
[[ " ${RESULTS[*]} " != *" FAIL "* ]]

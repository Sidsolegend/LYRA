#!/bin/bash
# Re-runs every 3D check; each writes its own .out/.log in ring/v15/audit/. Safe to re-run (OpenSCAD skips finished jobs).
cd /Users/sidsolegend/Desktop/LYRA/ring
PY=.venv/bin/python; A=v15/audit
$PY -u $A/b3d_check.py $A/step/board.step $A/step/board_only.step v15/out/A > $A/b3d_check.out 2>&1 &
$PY -u $A/mesh_check.py v15/print_A/[1-6t]*.stl lantern/v15/*_PRINT.stl lantern/v15/lantern_base_60.stl lantern/v15/lantern_body_hollow_60.stl lantern/v15/lantern_top_60.stl lantern/v15/lantern_handle_60.stl > $A/mesh_check.out 2>&1 &
$PY -u $A/peg_check.py > $A/peg_check.out 2>&1 &
$A/scad_check.sh > $A/scad_run.log 2>&1 &
wait
echo "ALL 3D CHECKS FINISHED $(date)"

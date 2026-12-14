#!/bin/bash
# OpenSCAD (CGAL) checks: render every part alone, then intersect assembled pairs. Output STLs + logs in audit/scad/.
R=/Users/sidsolegend/Desktop/LYRA/ring; A=$R/v15/out/A; L=$R/lantern/v15; O=$R/v15/audit/scad
mkdir -p $O; rm -f $O/ALLDONE; C=$R/lantern/v15  # peg/plug: OpenSCAD rejects them (3 non-manifold vertices each); jobs expected to fail
for p in band face_plate diffuser gems lens motor_lid; do echo "difference(){import(\"$A/$p.stl\");translate([999,999,999])cube(1);}" > $O/solo_$p.scad; done
echo "difference(){import(\"$L/lantern_center_socket_60.stl\");translate([999,999,999])cube(1);}" > $O/solo_lantern_center_socket_60.scad
for p in lantern_peg_removable lantern_display_plug; do echo "difference(){import(\"$C/$p.stl\");translate([999,999,999])cube(1);}" > $O/solo_$p.scad; done
for pr in band:face_plate band:diffuser band:lens band:gems band:motor_lid face_plate:diffuser face_plate:lens face_plate:gems face_plate:motor_lid diffuser:lens gems:lens diffuser:gems; do
  a=${pr%%:*}; b=${pr##*:}; echo "intersection(){import(\"$A/$a.stl\");import(\"$A/$b.stl\");}" > $O/x_${a}__$b.scad; done
echo "intersection(){import(\"$C/lantern_peg_removable.stl\");import(\"$L/lantern_center_socket_60.stl\");}" > $O/x_peg__socket.scad
echo "intersection(){import(\"$C/lantern_display_plug.stl\");import(\"$L/lantern_center_socket_60.stl\");}" > $O/x_plug__socket.scad
for f in $O/*.scad; do grep -q '^exit=' ${f%.scad}.log 2>/dev/null || echo $f; done | xargs -P 6 -I{} bash -c 'f={}; b=${f%.scad}; start=$(date +%s); openscad -o $b.stl $f > $b.log 2>&1; echo "exit=$? secs=$(( $(date +%s)-start ))" >> $b.log'
echo ALLDONE > $O/ALLDONE

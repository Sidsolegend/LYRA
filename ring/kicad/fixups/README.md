# Board fix pass (2026-10-10)

Applied in this order to the autorouted board (`lyra_ring_best.kicad_pcb` = the board before
this pass). Routing steps between them used `finish2.py`, `cleanup.py` and `stitch.py`.

1. `01_e1` R1 down 0.3 mm + 3V3 via in the TP_3V3 pad (pad was boxed in, no connection)
2. `02_e2` U6 3V3 track tangle replaced (clearance to VBAT pad), TPAD_R stub shortened
   (clearance to U4 pin 1), U5/U6 GND pads solid zone connection (starved thermals), PROG stub
3. `03_e3` stray PROG via removed
4. `04_e4` C7 (VDD_SPI 1 uF) moved from the far corner to right below ESP32 pin 18
5. `05_e5` C2 (VDD3P3 100 nF) moved right next to ESP32 pins 2/3
6. `06_e6` VDD3P3 via next to C2
7. `07_e7` C41 removed (no room next to U3; also removed from gen_sch.py)
8. rip-up RF_CHIP / XTAL_P / XTAL_N; `08_e11` crystal fan-out stubs + vias; RF_CHIP re-routed
   on F.Cu only (`ONLY_LAYERS=F finish2.py`), then XTAL_P, XTAL_N, CHRG_N, VDD3P3 (`finish2.py`)
9. `cleanup.py` (dangling via/stub), `stitch.py` (GND vias: every F-fill patch reaches the
   In1 plane; a via within ~1.2 mm of each cap/IC GND pad where there is room)
10. `09_e12` silkscreen moved to Fab (board is sealed in the ring; JLC places from the CPL)
11. `10_e13` custom footprints exported to `lyra.pretty` (+ `fp-lib-table`)
12. `11_e14` NC pins get KiCad's `unconnected-(...)` nets (exact schematic parity)

13. `12_r31_pullup` R31 10k CHRG_N pull-up (audit 2026-10-10: TP4054 leaves an 8-35 uA pull-down
    after charging; with only the ESP32's 45k pull-up GPIO20 sits below VIH -> 'charging' forever)
14. `13_polarity_marks` +/- marks on the bottom silkscreen for battery, charge and motor pads
15. `14_vias_out_of_pads` vias removed from C8 pad 1 and U4 pad 3 (solder wicking); redundant GND
    star between U4's pins removed (each pad has its own GND via); 3V3 / TPAD_R re-routed by finish2.py

Result: DRC 0 errors / 0 warnings / 0 unconnected, schematic parity 0, 3D fit PASS.
`lib_footprint_mismatch` is set to ignore in the project: the only difference from the KiCad
library is the silkscreen removed in step 10 (pad geometry of all 45 library footprints
checked identical to the library).

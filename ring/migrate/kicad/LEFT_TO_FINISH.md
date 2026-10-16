## PCB status (2026-10-10): DONE, ready to order

All items from the 2026-10-09 list are fixed (see `fixups/README.md`). Checks:
KiCad DRC 0 errors / 0 warnings / 0 unconnected, schematic parity 0, netlist check 162 pins 0
mismatches, 3D fit PASS, all 45 library footprints' pads identical to KiCad's library.

Left (on JLC's site, by you):
1. Upload `jlc/lyra_ring_gerbers.zip`: 4 layers, 0.8 mm, check the viewer shows 4 copper layers.
   Surface finish: **ENIG** (~+US$5): battery, motor and charge contacts are bare pads pressed by
   springs/pins, gold doesn't oxidise like HASL tin.
2. PCB Assembly: Economic, top side, 3 boards; upload `jlc/lyra_ring_bom_jlc.csv` + `jlc/lyra_ring_cpl_jlc.csv`.
3. In the placement preview, check every part's pin-1 dot / orientation (JLC's part models
   sometimes need +90/180: fix in their preview). Most important: U1 (ESP32), U2 (IMU),
   U3/U4/U5/U6 (SOT-23 parts), Y1, LED1 (cathode = pad 1, GND side), D1/D2 (cathode bar).

# LYRA ring v2 (HBO ring): status and checks (2026-10-11)

NOT ready to order. What is checked, what is open, and how to re-run.

## Re-run
1. `python3 build_ring.py` (venv with trimesh, manifold3d, shapely, matplotlib, rtree): ring STLs +
   `out/island.json` + `out/fit_check.png`; exits 1 if a check fails.
2. In `kicad/` (KiCad's Python = KPY, see gen_pcb.py header):
   `KPY gen_sch.py` -> `kicad-cli sch export netlist -o lyra_ring.net lyra_ring.kicad_sch` ->
   `KPY dump_courtyards.py` -> `python3 legalize.py` (placement.png) -> `KPY gen_pcb.py` ->
   `KPY route.py <freerouting jar> 80` -> `./finish_v2.sh` ; `KPY gen_disc.py` (lens disc) ; `KPY gen_tail.py`
   (flex tail) ; `./export_v2.sh` (Gerbers / BOM / CPL for all three boards -> `kicad/jlc/`).

## Ring geometry - PASS (build_ring.py checks)
- frame size unchanged 22.59 x 21.18 x 4.25; gems unchanged 19.57 x 19.16 x 2.06
- nothing inside the 19.8 mm bore; band wall >= 0.6 mm away from the rims (0.6 = skin over the finger
  and over the tail groove, by design); rims taper to ~0.45 mm at the very edge
- pogo pins at 2.45 mm working height (free 3.0, solid 2.0)
- bottom-part height map over the finger exported for placement
- outside changes vs the designer's band: palm +1.7 mm (cell saddle), shoulder flush with the frame,
  +0.08 mm at the motor side, 0.77 mm lower top (hidden alignment ridges removed)

## Schematic - PASS
ERC 0 errors / 0 warnings, 60 parts, 32 nets, single-pin nets none. Board-vs-schematic parity 0.
New pinouts checked against datasheets: TPS7A20 X2SON (TI SBVS338H: 1 OUT, 2 GND, 3 EN, 4 IN, pad GND),
DMN2300UFB4 DFN1006-3 (1 G, 2 S, 3 D = KiCad footprint pad 3 is the drain tab), SOD-882 pad 1 = cathode.

## Placement - PASS
All 60 parts legal: inside the outline, no courtyard overlaps (except L3, tucked between the ESP32 and
the antenna on purpose), antenna keep-out clear, every bottom part short enough for its x position over
the finger, ESP32 fan-out ring reserved. Top 61 %, bottom 38 % courtyard fill (placement.png).

## Island routing - OPEN
14 of 120 connections still open after Freerouting + the A* finisher (best of 7 runs; each a different
net: VBAT_SENSE, TPAD_L/R, 3V3 x2, VCHG, PROG, EN, IMU_INT1, MOTOR_PWM, SDA, VDD_SPI, USB_DP, one GND fill).
Tried and rejected: 3V3 plane on In2 (32 left: two signal layers too few), longer router runs (same
result), smaller antenna keep-out (no change). Moving the ESP32 inward, a reserved fan-out ring and
placing parts next to what they connect to took it from 21 to 14. The rest needs interactive routing in
KiCad (open lyra_ring.kicad_pro -> PCB Editor). DRC of what is routed: 0 errors except the 2 deliberate
L3 courtyard overlaps and two thin thermal spokes.

## Lens disc - DONE
lyra_disc.kicad_pcb: R 4.2 mm, LED + two half-ring touch pads on top, four landing pads (1.4 mm) under
the pogo pins (positions read from gen_pcb.py PLACE). LED nets run on the bottom copper to vias beside
the LED, so no via pierces a touch ring. DRC: 0 errors, 0 unconnected (2 cosmetic warnings).

## Flex tail - BUILT
lyra_tail.kicad_pcb: straight 27.3 x 4.0 mm strip (widens to 7.3 mm at the cell), no parts, all pads on
one face. Path (build_ring.py, all folds along y): island ledge (3 pads clamped under the island's
TP_FG/FV/FM on a 1.3 mm ledge) -> down the motor pocket's inner wall -> pocket floor under the motor's
spring contacts (2 pads at the motor's +y end) -> closed channel inside the band's side wall (band grows
~0.35 mm outside it) -> bore groove under the liner -> cell + / - pads. Assembly: thread it from the bore
up through the channel. Stiffeners 0.2 mm behind the island-end and motor pads. DRC: 0 / 0.
To confirm with real parts: motor contact position (from the drawing only), cell tab positions.

## Must still be checked with real parts
cell (size, pulse current, protection, tab positions), motor contact positions (datasheet drawing only),
pogo pin force vs the glued lens, touch through 1.6 mm of lens, BLE range with the finger 0.6 mm under
the board, the 0.6 mm FDM skin over the finger.

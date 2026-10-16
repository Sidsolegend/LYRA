# LYRA ring v2 plan: HBO "Lanterns" ring (migration from v1)

v1 (Guardians of Oa model, rigid board in a 28 x 30 mm face, 9 mm above the finger) stays untouched in
`ring/` and `../lyra-ring-plan.md`. Everything for v2 lives in `ring/migrate/`. Started 2026-10-11.

## Why v2
v1's face was the source model's own size (28.2 x 29.7 mm, 32.4 mm top to bottom): too big on a hand.
v2 uses the HBO-style ring (Yosh Studios, MakerWorld; Standard Digital File License: personal use, modified
files may not be shared -> all derived STLs go to `migrate/out/`, git-ignored). The .3mf is read straight
from `~/Downloads/Green_Latern_Ring_Colored_3mf.3mf`.

## Rules (decided with the user)
- Frame and gems keep the designer's print size (x1.3) EXACTLY. Only the band may change.
- US 10 straight bore (19.8 mm).
- Band may widen at its top to sit flush with the frame's footprint (more board room); may grow at the
  palm for the battery.
- Battery life: ~30 min active use a day is enough (smaller cell).
- Electronics: rigid island + flex (no hand soldering).

## Ring geometry (build_ring.py, all checks pass)
| | v1 | v2 |
|---|---|---|
| Face | 28.2 x 29.7 mm | 22.6 x 21.2 mm (frame, unchanged) |
| Face top above the finger | 9.0 mm | 7.6 mm |
| Bore | 19.8 straight | 19.8 straight (original was a barrel ~18.5) |
| Band growth | none | palm saddle +1.7 mm, shoulder flush with the frame, +0.08 mm at the motor |

- Straight bore cut; wall thickened only where the bore would leave < 1.0 mm (rims taper ~0.45 mm at the
  very edge: chamfer if sharp).
- Electronics cavity in the band's solid shoulder (under the frame). The two hidden alignment ridges on
  the seat were removed (frame is glued on the flat seat instead).
- Cavity floor follows the finger's curve: bottom-side parts may be taller away from the centre line
  (0.54 mm on the centre line, 1.0 mm at x=+-3, 1.4 mm at +-4, 2.6 mm at x=-6).
- Lens gem: 0.4 mm recess + LED pocket on its underside (outside unchanged). Touch pads sit under
  <= 1.6 mm of lens plastic (v1: 3 mm diffuser).
- Palm: curved cell pocket (opened toward the finger, closed by a 0.5 mm printed liner that also covers
  the flex-tail groove).
- Motor pocket beside the island (4.5 x 4.5 x 11.6 motor, axis along the finger).
Outputs: `out/hbo_band_US10.stl`, `hbo_frame.stl`, `hbo_gems.stl` (lens modified), `hbo_liner.stl`,
`ring_size_test_US10.stl`, `fit_check.png`, `island.json` (board outline + height map for KiCad).

## Electronics architecture
- ISLAND: 4-layer, 0.6 mm rigid board, ~14.6 x 18.7 mm, parts on BOTH sides (top 61 %, bottom 38 %
  courtyard fill). Same circuit as v1 except: R30 100k (10 mA charge for a ~15 mAh cell), low-profile
  parts so most of them fit under the board:
  TPS7A20L33 LDO (X2SON 1x1, 6.5 uA), DMN2300UFB4 MOSFET (DFN1006), BAS16L / PMEG3005EL (SOD-882),
  10 uF 0402 / 22 uF 0603 bulk caps, 0402 ferrite.
- LENS DISC: round 0.6 mm board (R 4.2) glued in the lens recess: LED + two half-ring touch pads on top,
  four landing pads underneath.
- 4 pogo pins on the island (BWCD-L3W2.0H1.0, C2988082: 3 mm, 1 mm travel) press up on the disc
  (working height 2.45 mm = mid travel) and carry TPAD_L, TPAD_R, LED_A, GND. They also push the island
  down onto its ledge (~4 N).
- FLEX TAIL (no parts): its near end lies on the cavity ledge under the island's +x edge, pads up, clamped
  by the island against three gold pads (GND / VBAT / MOTOR_N). It runs into the motor pocket (the motor's
  spring contacts press on two of its pads) and down a groove in the bore to the curved cell at the palm
  (two pads under the cell tabs, pressed by the liner).
- Charging: two brass rods through the skin at (+-1.6, -6.4) to D2.5 pads under the island.

## Parts chosen (JLC/LCSC, stock checked 2026-10-11)
Motor LCM04084521-B1 (C2992359, 4.5x4.5x11.6, spring contacts, 3 V 80 mA). Pogo pin C2988082.
LDO C22445532, MOSFET C154728, diodes C99382 / C282565, ferrite C88970, caps C15525 / C59461.
Cell: NOT chosen. Curved smart-ring cells (Grepow ~15 mAh, 1.7 mm thick) are made to order; ask for
pulse rating (the radio + motor draw ~190 mA bursts), protection, and exact size. build_ring.py has
CELL_T/W/L to update.

## Firmware
The island keeps v1's ESP32 pin map exactly (LED 10, motor 5, touch 0/1, VBAT 4, CHRG 20, IMU INT 3,
I2C 6/7), so firmware/lyra_ring runs unchanged. Only its comments assume 21 mA / 30 mAh; the dock
behaviour (sleep while charging) matters more now: the awake ESP32 (13-23 mA) out-draws the 10 mA charger.

## Status (2026-10-11) - see AUDIT.md
Done: ring geometry (all checks pass), schematic (ERC 0, parity 0), placement, lens disc (DRC clean),
flex tail (DRC clean), manufacturing export for all three boards (kicad/export_v2.sh).
Open: 14 island connections to route by hand in KiCad; cell choice; confirm motor contact and cell tab
positions with real parts; JLC quotes (4-layer 0.6 mm double-sided assembly + disc + flex).

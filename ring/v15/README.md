# LYRA ring v1.5 - HBO face (v2 size), one board, 4 hand-soldered parts

**Status: board done and order-ready** (2026-10-16). DRC: 0 unconnected, 0 copper errors, schematic matches.
3D fit check against the ring: PASS.

HBO "Lanterns" face 22.6 x 21.2 mm, US 10 bore, one 19.7 x 19.3 mm **4-layer 1.0 mm** board right under the
face, battery hidden under the board (layout A).

| | v1.5 | v1 |
|---|---|---|
| overall | 24.4 x 21.2 x 29.2 mm | 26.4 x 29.7 x 29.6 mm |
| face above the finger | 7.9 mm | 7.7 mm |
| under the palm | 1.4 mm | 2.0 mm |

**Before ordering: run the tests in `TESTING.md`** (prints, touch, IMU, cell, motor, soldering).

## Order (JLCPCB, ~$58 total)
Upload the files from `kicad/jlc/`:

1. Gerbers: `lyra_ring_v15_gerbers.zip`
2. BOM: `lyra_ring_v15_bom_jlc.csv`
3. CPL: `lyra_ring_v15_cpl_jlc.csv`

| Section | Settings |
|---|---|
| PCB | 4 layers, **1.0 mm**, green, **HASL (with lead)** (LeadFree drops the $2 offer: +$11; the board is fully enclosed, so leaded is fine), min via hole **0.3 mm** (the free size; the board only uses 0.3 mm drills), 4-wire Kelvin test **No**, material / via plating on the $0 defaults, qty 5 |
| Stackup | **JLC04101H-3313** (it may only be selectable with impedance control on). Check the price doesn't change. |
| Assembly | **Economic**, **top side only**, qty 2, confirm parts placement: Yes |

- Economic needs 4 layers max and at least 1.0 mm on 4 layers.
- **Stackup:** the 0.2 mm antenna feed is ~45–50 Ω only over 3313's thin (~0.1 mm) prepreg. On 7628 it's ~70 Ω.
- **Surface finish:** ENIG gives flatter pads for the 0.5 mm-pitch ESP32, the IMU and the 1 × 1 mm regulator. Take it if it keeps the total under $70; otherwise HASL is fine.
- Before paying, check the placement preview: the LED and diode polarity, the pin-1 dots, and U2 (rotated 90° on the board).
- In JLC's gerber viewer, check the layer order: inner layer 1 is the solid ground plane (`In1_Cu.g1`), inner layer 2 has tracks (`In2_Cu.g2`).
- The board is 20 mm and full of copper. If the order page offers tooling holes / edge rails, choose **edge rails added by JLCPCB**
  and write in the remark: "No tooling holes inside the board outline."

The 4 bottom parts you solder (`kicad/jlc/hand_parts_lcsc.csv`) and the motor come from LCSC, in the same
checkout. See `PARTS_TO_BUY.md`.

## What changed from v1's circuit (all for space / cost on this small board)
- **One touch pad** (22.5 mm², 6 mm wide, over the lens): tap / double / long. Swipe was dropped, so U4 is gone.
- **Motion sensor: LSM6DSV** (C41785564). The LSM6DS3TR-C is "Standard only" at JLC.
  - Same pins.
  - The firmware detects which chip it has.
- **Regulator: TPS7A2033PDQNR** (C2871641): it's in stock.
- **Removed:**
  - FB1: VDD3P3 is fed straight from 3V3.
  - C9: one 22 µF cap is enough.
  - R4: GPIO9 has an internal pull-up.
- **Charger status (CHRG_N) on GPIO1**, which the one-pad touch freed. The firmware switches pins by itself.
- **Crystal pads swapped** (XTAL_P on pad 3, XTAL_N on pad 1). A crystal has no polarity; the swap stops its
  two traces crossing.
- **C12 moved 0.22 mm** (2026-10-16): its XTAL_P pad was 0.16 mm from the crystal's GND pad (solder-bridge
  risk). It's now 0.25 mm. Further moves are blocked by the antenna feed.
- **Q1 (motor FET)** is placed by JLC on top. It's a basic part, with no extra fee.
- **Touch keep-out:**
  - no copper pour under the pad on any layer;
  - no tracks or vias on In1 / In2;
  - on B.Cu, one 0.6 mm slot (x 1.95..2.55), where only CHRG_N (a DC status line) runs, 1 mm below the pad.

## Board files (kicad/)
- `lyra_ring.kicad_pcb` is the finished board, also saved as `lyra_ring_FINAL.kicad_pcb`.
- **It is hand-finished.** The generator scripts (`gen_sch.py` -> `legalize.py` -> `gen_pcb.py` -> `route.py` ->
  `finish_v2.sh` -> `fast_ripup.sh`) make the placement and most of the routing. The rest was done with
  `crystal_fix.py`, `transplant.py`, `hand_edit.py` and `touch_slot.py`, so re-running the generator
  does **not** reproduce this board. Edit the .kicad_pcb in KiCad instead.
- `export_jlc.sh` rebuilds `jlc/`. It refuses to export unless DRC is clean.
- `check_board_3d.py` (in this folder) is the 3D fit check:
  1. `kicad-cli pcb export glb --subst-models -o kicad/board.glb kicad/lyra_ring.kicad_pcb`
  2. `python check_board_3d.py kicad/board.glb`
- `kicad_attempts/` (git-ignored) holds every routing attempt and its boards.

### The 4 bottom parts you solder
| Ref | Part | LCSC | Package |
|---|---|---|---|
| U5 | TP4054 charger | C32574 | SOT-23-5 |
| D2 | B5819WS diode | C64886 | SOD-323 |
| C30 | 1 µF | C116352 | 0805 |
| C31 | 10 µF | C15850 | 0805 |

All 4 sit on the strips round the battery (none under it). The ring leaves 2.0 mm under the board, and the
tallest of them stands 1.64 mm (from the 3D check).

### Build order
1. **Bottom parts:** U5, D2, C30, C31.
   - D2's stripe (cathode) goes on pad 1, the VCHG side.
   - Use flux, keep every joint low, and press each part flat while it cools.
2. **First flash, on USB power (before the battery):** the 6 programming pads (TP_3V3 … TP_BOOT) end up **under the battery**.
   - Wire USB D+ / D− / GND to the pads, and USB **5 V through a B5819WS** (a spare D2; stripe toward the board) to **B+**.
     That puts ~4.7 V on B+, which is fine for the LDO (6 V max), the TP4054 BAT pin and the 1M/1M divider.
   - Let it boot once and connect over BLE. **This first boot runs the radio's full calibration and saves it**.
     The 301012 cell can't supply that burst: it brown-out looped on the bench, 2026-11-26. After this, the firmware
     only starts the radio after a deep-sleep wake, which skips the calibration (BLE started fine after deep-sleep wakes on the same cell).
   - Don't feed 3.3 V into TP_3V3 with no battery: the regulator's output-discharge pulls against it.
   - Later updates go over Bluetooth (`firmware/tools/ota_ring.py`). They keep the saved calibration.
     **Never erase the whole flash** after this step, or redo it on USB power.
3. **Insulate:** unplug USB, then put thin Kapton over the programming pads.
4. **Battery:** lay the cell in its final place under the board first (turned 90°, as in "Wired pads"), and only then
   solder it. Cut the leads to **B+ about 2.5 mm, B− about 4.5 mm** and run each in a gentle S from the cell's end into
   its pad, keeping the joints flat.
   - Don't solder the cell hanging off the edge and fold it under afterwards. The fold bends each lead into a tight
     U (0.6 mm radius; silicone wire needs at least 1.2 mm) that sticks out past the pad and hits the band's ledge
     (`audit/INSERTION_CHECK.md`).
5. **Motor:** solder the motor wires to M+ / M−. Keep **every wire joint under 0.8 mm** tall (stripped copper lying
   flat on the pad; the M+ joint sits over the motor). Put Kapton on the motor's top. Its leads leave the motor's
   end into a 1.2 mm space at the end of the pocket and bend straight up to the pads.
6. **Charge rods:** solder the 2 mm brass rods onto the charge pads. The ring's 2.1 mm holes are loose, so the solder is what holds them. Each hole has a 3.2 mm × 1 mm relief under the board for the solder ring; keep the joint inside it. Leave the rod ends long for now; file them flush with the finger hole after step 8.
   - Before step 8, run the `t5` hole test and drill both rod holes in the band to 2.1 mm. If they print 0.15 mm
     small, the rods jam about 2 mm before the board seats.
7. **Magnet:** glue the 3 × 1 mm magnet into its hole in the face plate, under the +y gem.
8. **Into the band:** lower the board straight down, with the battery soldered in place under it and the motor
   hanging on its wires. The battery goes into its pocket under the board, and the motor goes straight down
   through its slot beside the face. The board
   rests on its ledge, and the rods drop into their holes.
   - Test-fit the bare board first. It has 0.15 mm per side nominally, so a slightly small print makes it a
     zero-clearance fit; sand the band's opening lightly if it's tight.
   - Hold the motor square while lowering: its slot has 0.2 mm of side clearance.
   - Then file the rod ends flush with the finger hole.
9. **Motor lid:** glue `6_motor_lid` over the motor: its plug drops into the slot, and its cap sits on the housing's
   walls, flush on top and on the outside. Use a few spots of glue, not a full bead, so it can come off for repairs.
10. **Face:** only after the lid, fit the face plate (with its magnet), diffuser, gems and lens. With the face plate
    already on, the lid can't be lowered in. Again use spots of glue. To open the ring for rework, take off the face
    plate, then the lid, then lift out the board; the cell, motor and rods come out with it.

### Wired pads (bottom side)
- **B+ / B−** to the battery: 301012, turned 90°.
- **M+ / M−** to the motor: LCM04084521-B1 (LCSC C2992359). Only about 60 are in stock.
- **+ / −** charge pads: these meet the dock's pogo pins through **2.0 mm brass rods** in the ring.

## Print (print_A/, PLA, 0.2 mm layers)
| File | Notes |
|---|---|
| t1_profile_slice_wearable | **print first**: 5 mm slice through the middle; wear it to feel above / below the finger |
| 1_band_PRINT | finger hole vertical; tree supports everywhere + brim |
| 2_face_plate_PRINT | face down, no supports |
| 3_diffuser_PRINT | white/natural, plug down |
| 4_gems_PRINT, 5_lens_PRINT | translucent green, flat side down |
| 6_motor_lid_PRINT | flat top on the bed, no supports (small: 3.6 x 14.4 x 2.7 mm) |
| t2_board_dummy_tallest_parts | 1.0 mm board + 1.54 mm tallest-part envelope |
| t3_battery_dummy_301012, t4_motor_dummy | stand-ins |
| t5_hole_test_v15 | brass rod 2.0 / 2.1 / 2.2, pogo 1.5 / 1.6 / 1.7, magnet 3.1 / 3.2 / 3.3 (see `TESTING.md`) |

There's 3.3 mm of plastic over the touch pad (diffuser + lens). Test the v1 `b1` touch coupon (3.3 mm) with a
TTP223 module first. The board has no sensitivity capacitor, so it's already at full sensitivity: if 3.3 mm is
too much, only thinner plastic helps.

Ring pockets (all checked by `build_ring.py` and `check_board_3d.py`):
- **2.0 mm** under the board for the bottom parts.
- **Solder-joint pockets** under the four wire pads.
- **Motor** sits 1.0 mm below the board, so the M+ joint fits over it.
- **3 × 1 mm magnet** hole in the face plate under the +y gem: it triggers the lantern's hall sensor when you press the ring to it.
- **Battery pocket** is 12.4 × 10.4 mm: check the real cell (including its protection board) against `t3` before printing the band.
- **Motor housing** runs up to the face plate, mirrored as solid plastic on the other side, so the shoulders are
  symmetric. The motor is wider than the face outline on its side, so it drops in through a slot that the
  glue-in **motor lid** closes. `build_ring.py` checks that the battery, motor and board each go straight down
  into place, and that the lid closes the pocket.

## Lantern dock
Use `../lantern/v15/` (`RING=v15 python build_dock.py`).
Print the peg (`lantern_peg_removable_PRINT`) with **tree supports, build plate only**: its round underside overhangs,
and build-plate-only keeps supports out of the pogo-pin holes. The socket and display plug need no supports.
Assembled view (look only): `RING=v15 python make_lantern_assembled.py` writes `../lantern/v15/view/`
(lantern with the peg, with the display plug, with the ring docked, and the ring on its own).
- Charge pins at x ±3.4, y 7.7.
- Two lugs stop the ring twisting (±5°; the 2 mm rods allow ±5.8°).
- Zero collisions.
- **Ring charge pogos (in the peg):** each pin drops in tip-first through an access hole in the peg's back and sits
  on a step, with its tip 0.8 mm proud. Solder its wire first, then fill the hole with epoxy.
- **Hall sensor (A3144, in the peg tip):** the pocket's front wall is 0.5 mm. With the ring's face on the emblem, the
  magnet is still ~3.8 mm from the sensor (the emblem's rim stands 1.8 mm proud), which is about 15 mT from a 3 x 1 mm
  magnet. An A3144 may need up to 35 mT, so run TESTING.md 2.8 before gluing anything.
  - The A3144 only reacts to **one pole**: find which magnet face switches it, and glue the magnet into the ring that way up.
  - Touch the ring's **top green bar** (the magnet is under it) to the emblem's centre, not the ring's middle.
- **Peg joint: pogo contacts + quarter-turn bayonet.** The magnetic connector can't fit the 24 mm centre disc.
  - Plug end: three 2 mm brass rods (3.5 mm long), glued flush: GND in the centre, 5 V at 2.6 mm out, hall
    signal at 5.0 mm out (opposite side).
  - Socket floor: three pogo pins at the same spots, pushed in tip-first from the back, so their collars seat on
    the back face. Epoxy them there.
  - To fit it: push the peg in turned 90° back, then turn it 90° to lock. Each pogo only sweeps its own radius,
    so the contacts never cross while turning; GND makes contact first.
  - The display plug uses the same bayonet.
  - `build_dock.py` checks the slide-in and turn path for both plugs.

## Simulations (`sim/`)
`bash sim/run_all.sh` runs everything (set `PY=` to a python with `manifold3d`):

| Step | What it covers |
|---|---|
| `sim_power.py` | power-up EN timing, 3V3 sag on BLE / motor / boot bursts, motor flyback, LED current, CHRG_N levels, battery ADC, touch signal estimate, battery life, dock charging with the firmware's sleep cycle |
| `fw_test.cpp` | the real `lyra_touch.h` / `lyra_power.h` on the host (`sim/fw_mock/`): tap / double / long / noise, single-pad mode, charge / FULL detection, reserve, wake reasons, what deep sleep arms |
| `build_ring.py`, `check_board_3d.py` | ring fit and assembly order; the real board in the ring |
| `fit_assembly.py` (+ `dump_pads.py`) | the build as it really goes together: hand-soldered parts sitting 0.15 mm high, solder fillets, wire joints, rod solder rings, Kapton, clearance margins against printing tolerance, and the battery / motor leads routed as 0.6 mm wires by a 3D path search |
| `build_dock.py` | dock collisions, twist stop, sliding the ring on, bayonet slide-in and turn path (fails the run on any of them) |
| `thin_walls.py` | printability: finds walls under 0.45 mm in any STL (run it on `out/A/*.stl` and the dock parts after a change) |

Numbers marked "(est.)" at the top of `sim_power.py` are typical values, not the exact parts' datasheets. Measure
them on the first board (the cell's internal resistance matters most) and re-run.

## Rebuild the ring
1. `VARIANT=A python3 build_ring.py`
2. `python3 make_print.py`

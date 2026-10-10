# Lyra ring plan (Lanterns 2026 style)

Previous version (rigid board in the face) saved as `lyra-ring-plan.old.md`.

## Concept
Smart Green Lantern ring that looks like a genuine painted ring. Glowing logo,
IMU gesture control (existing LYRA classifier), touch on the emblem, haptic tap.
No visible tech, no soldering by me, one PCB order.

## Base model
- File: `~/Desktop/Guardians_Of_Oa's_Green_Lantern_Ring_-_MakerWorld_Upload.3mf` (Bambu Studio, MakerWorld)
- MEASURED BY MESH CROSS-SECTION (supersedes earlier vertex-sampling numbers):
  - Band (textured): bores are exactly nominal - US 9 = 18.90 mm, US 11.5 = 21.00 mm.
    Band 28.8 x 29.7 x 25.3 mm. Flat face seat on top (~2.3 mm thick on US 9)
    with a ~15 x 15 mm opening in the centre straight through to the finger.
    Palm side ~4 mm thick, ~13 mm wide.
  - 02 Logo frame = SEPARATE plain (untextured) part, 28.2 x 29.7 x 7.15 mm, sits
    on the band seat. ~66% solid. Central threaded hole ~12.2 mm, top recesses for
    the gems (~1.6 mm deep), 2 corner peg holes (~3.3 mm).
  - 05 Centre window 16.1 x 15.2 x 1.65 mm. 03/04 gem bars 24.1 x 3.9 x 1.7
    (04 has the magnet). 06/07 crescent side gems 4.3 x 15 x 1.65.
    08A/B threaded cover = 14.5 mm dia x 3.25 mm cup (original LED puck holder).
  - Total finger -> top of face ~9.0 mm at size 10. NO face raise needed.

## Fit
- Worn on the MIDDLE finger (canon)
- Size ~US 10 (Oura sizing kit) -> start from US 9 band, open bore 18.90 -> 19.8 mm
  (nominal US 10). Round, not oval. Add ~0.3 mm if it should be looser
- Print a cheap test band first; wide faces fit tighter

## Layout B: RIGID flat PCB in the hollowed logo frame (CURRENT - built + fit-checked)
Files in `~/Desktop/LYRA/ring/` (regenerate: `python build_ring.py`, needs
trimesh + manifold3d + shapely + matplotlib):
- `lyra_band_US10.stl` - US 9 band, bore 19.8 mm, battery floor, pockets, charge holes
- `lyra_logo_frame_hollow.stl` - logo frame hollowed from below, in assembly position
  (gems facing down = cavity up = good FDM orientation; SLA/MJF don't care)
- `lyra_diffuser.stl` (assembly position) / `lyra_diffuser_PRINT.stl` (flat base on bed)
  - solid white/natural PLA plug between PCB and window
- `lyra_pcb_outline.dxf` - KiCad Edge.Cuts (20 x 22 mm, 2 notches for frame posts)
- `pcb_outline.py` - prints KiCad placement zones; `fit_check.png` - sections
Fit check results (all pass): zero collisions for battery, PCB, top parts, socket,
motor, finger; 0.6 mm skin between every pocket and the finger; frame skin >= 0.80 mm,
frame side walls >= 0.79 mm; both meshes watertight.
Heights above finger skin at size 10 (centre column):
  0.0-0.6  floor added under the battery (old 15 mm hole went straight to the finger)
  0.6-3.6  battery 301012 in an 11 x 13 mm pocket (old 15 mm round hole: 10x12 cell
           has a 15.6 mm diagonal, didn't fit)
  1.86     band seat top / frame bottom
  3.6-4.4  PCB 20 x 22 mm, 0.8 mm
  4.4-5.4  top-side parts (max 1.0 mm) - 1.2 mm spare above to the cavity ceiling
  ~5.4-7.35 diffuser + LED gap; 7.35-9.0 centre window (ledge kept)
- Frame cavity 21.2 x 27.6 x 4.75 mm, wider (to +-12.4) at the magnet end;
  2 posts kept around the original peg holes (PCB has notches)
- Magnet end (+Y): the 04 gem's magnet pocket now opens into the cavity (gem covers
  it from outside) -> use the magnet to align the charging dock
- Charge: 2 x 1.5 mm holes inside the ring at the magnet end, under 2 bare PCB pads
  (bottom side); dock post with pogo pins reaches up ~3.6 mm. Nothing extra on ring
- Battery socket: TOP side, part <= 2.0 mm tall (only 2.2 mm above the PCB).
  Battery wires come up through a 1 x 3 mm slot in the PCB (in the DXF).
  All assembled parts on top -> JLC ECONOMIC assembly
  (v1 alt, kept in scratch: socket on bottom in a band pocket, <= 3.0 mm, Standard assembly)
- Motor: 6 mm coin with SPRING CONTACTS (<= 2.7 mm thick) in a band pocket at the
  magnet-end corner, pressing up on 2 bare pads on the PCB bottom (bare copper = no
  bottom assembly cost, no plug, no solder). 8 mm doesn't fit anywhere
- Antenna: chip antenna at the -Y PCB edge (far from magnet, pads, motor), plastic only
- Peg slots in the band plate (|y| > 10.5, x +-2..4) left untouched
- Optional: extra green LEDs under the gem bars/crescents + holes in frame skin
- TOUCH: ESP32-C3 has NO capacitive touch peripheral -> add a touch IC
  (e.g. TTP223 / AT42QT1010). Touch through ~3.6 mm of window + gap: tune pad size
  (applies to the flex layout too)

## Layout A: flex PCB (SUPERSEDED by B; its depth numbers were wrong - kept for history)
- Face (under the logo), top to bottom:
  1. Window/lens, translucent green or frosted (~1.5 mm)
  2. Diffuser disc, white/frosted (~0.5 mm)
  3. Flex tail, WHITE solder mask (~0.1 mm) with green LED (0603) in centre,
     capacitive touch ring around it, chip antenna at the outer edge
  4. Battery 301012, sitting on the band, in a printed pocket (~0.6 mm walls)
  -> face raised ~3 mm total, footprint unchanged
- Band: flex PCB wrapped inside, band printed as inner + outer halves with the
  flex sandwiched between
  - ESP32-C3FH4, crystal, IMU, charger IC, LDO, battery socket on the thick SIDE walls
  - Grow OUTWARD only, never scale the model (would change bore + stretch texture):
    face +3 mm; sides unchanged (~5.5 mm, chips + ~1.5 mm slot fit); bottom
    ~1.5 -> ~2 mm (only bare flex passes, ~0.3 mm slot); bore stays ~18.9 mm
  - Bands print face-down standing like an arch; sides have heavy relief texture
    (44-59k verts). Edit as mesh cuts (Blender/Meshmixer/Bambu cut), not Fusion
    Mesh->Convert; keep cuts/seams off the textured sides
- Motor: in a side wall, away from the IMU (8 mm coin on edge is marginal; 6 mm is safer)
- Antenna must NOT be in the band (finger absorbs 2.4 GHz). Keep it and the IMU
  away from the magnet pocket
- Charge pads: on the INSIDE of the band (hidden while worn)

## Parts
- MCU: ESP32-C3FH4 (bare chip, 4 MB flash in package) + 40 MHz crystal +
  antenna matching network, copied from Espressif reference design
- IMU: LSM6DSO or ICM-42688 (needs a new driver; current lyra_imu.h is MPU-6050)
- Touch: emblem = copper ring on flex around the LED
- Haptic: small coin motor or LRA + MOSFET (or drop haptics for v1)
- LED: green ~520 nm, ~100 Ohm, PWM glow
- Power: small charger IC (charge current ~15-30 mA) + LDO
- Battery: 301012 LiPo, 3.7 V, 30 mAh, 3 x 10 x 12 mm, WITH protection circuit (PCM)
  and JST SH 1.0 mm plug. Total length incl. PCM must be <= 13 mm.
  Backup: 201012 (2 mm thick, ~20 mAh) if the face looks too chunky
  (301015 is too long for the window)
- Battery life (rough, measure on dev board): ~a day mostly asleep with IMU wake,
  ~1-2 h with BLE always connected

## Budget version (DECIDED 2026-10-09): ESP32-C3, whole order under ~$50
- JLC for the PCB only (fab + Economic assembly). I print the ring myself (PLA/PETG)
- 2-layer, 0.8 mm, HASL (ENIG later if pads corrode), no impedance control
  (short antenna feed, JLC trace calculator)
- Keep: haptics (spring-contact coin motor ~$1 + MOSFET/diode/resistor basics),
  touch (TTP223, needed for new gestures), LSM6DS3TR-C IMU (also does tap detection)
- Charge v1 with 2 wires/clips to the pads; real pogo dock later
- Estimate: PCB $2-5, Economic setup+stencil ~$10, extended-part fees ~$3 each
  (ESP32-C3, IMU, TTP223, antenna, maybe socket/charger -> $12-21), parts for 2 boards
  ~$10, cheapest shipping $5-12, 2 batteries ~$5, motors ~$2 => ~$45-60
- DECIDED (revised): PRINTED antenna (TI SWRA117D) - desk range is enough; chip antenna's
  spec assumed a 45 mm board. Crystal + RF series parts = 0R, CLC caps unfitted (footprints kept).
  PCB now 20 x 27 mm (antenna across the -Y end). JLC order ~$45-52 (cost.py, live prices).
  (superseded: keep the CHIP antenna (range).) Parts list: ring/lyra_bom.csv (ring/bom.py)
- To get under $50: new-customer coupons; pick "basic" or "preferred extended" parts
  (no per-part fee); PCB trace antenna instead of chip antenna (saves a fee, more RF
  risk); real quote = upload Gerbers/BOM/CPL before paying

## Real-world fixes (designed in 2026-10-09)
1. Power spikes: ESP32-C3 BLE TX bursts ~100+ mA vs a 30 mAh cell -> brownout resets.
   Bulk caps at the chip (e.g. 3-4 x 22 uF 0603/0805 + 100 nF each pin), BLE TX power
   reduced, NEVER Wi-Fi on battery, don't buzz the motor while transmitting.
   Expect a few hours active, days asleep (deep sleep + IMU / touch wake).
2. Battery connection: USER is finding a battery on AliExpress (2026-10-09). Layout waits on it.
   Recommended: 301012 'no wires, nickel tabs' + PRESSURE CONTACTS (2 bare pads on PCB bottom,
   stack clamps tabs; foam pad under battery; keyed pocket; +/- silkscreen; rib between tabs).
   Alternatives: Molex Pico-EZmate top socket C505023 (1.65 mm mated, plug rare on LiPos);
   JST SH bottom socket in band pocket (needs Standard assembly, ~+$15-25)
3. Touch through plastic, not air: solid DIFFUSER part (ring/lyra_diffuser_PRINT.stl,
   white/natural PLA) fills PCB -> window; it also clamps the PCB onto the battery
   (frame ledge holds it, no glue). Touch pad = top-copper ring r 1.6..6.2 under it.
   TTP223 sensitivity cap (Cs) tunable; IMU tap detection as backup input
4. Sealed ring: programming pads (3V3, GND, USB D+/D-, EN, GPIO9/BOOT), flash BEFORE
   closing; later updates over the air WHILE ON THE CHARGER (not on battery)
5. Reverse-polarity diode on the charge input (wires can be swapped)
6. Check BLE range with the gold-silk frame fitted

## Wearing orientation
Middle finger, logo on the back of the finger facing out. Checked: antenna faces out
(best case for BLE), LED visible, motor felt on top of the finger, charge holes inside.
Thumb reaches the emblem with a slight curl. Pick which end faces the fingertip and keep
it fixed: the IMU axes differ from the old MPU-6050 mounting -> re-collect training data.

## Firmware features
- [DONE 2026-10-10, compiles for ESP32-C3, untested on hardware] optimized/firmware/lyra_ring
  (ring) + lyra_lantern (lantern) + lib/lyra_lsm6.h (LSM6DS3TR-C, +-4 g / 2000 dps like the MPU,
  hardware double-tap = knock on INT1), lyra_touch.h (tap/double/long/swipe/hold), lyra_power.h
  (battery %, charging, 5 % reserve, deep sleep wake on touch/knock), lyra_haptic.h, LED patterns.
  BLE text protocol "LYRA-RING" 6E4002xx (see lyra_ring.ino header). Voice clips:
  firmware/tools/make_voice_clips.sh -> ring/lantern/sd_card (paste the oath text into OATH).
  TODO on real hardware: axis remap (RING_AXES), knock threshold, re-collect gesture data on finger.
- Ideas list (general use): air mouse/presenter, media/volume, silent alarm/timer, notification
  buzz, find my phone/ring, camera shutter, Mac shortcuts/unlock, steps/inactivity, rep counter,
  sleep movement, tap codes, smart home, game controller. (No HR/SpO2/GPS/speaker/NFC.)
- [DONE 2026-10-09] LED glows on every recognised gesture: firmware/lib/lyra_led.h,
  hooked into ev3_bridge, keyboard_hid, daily_hid (glow per gesture, 2 quick glows =
  ARMED, long dim fade = DISARMED). Non-blocking. Compiles for ESP32-C3 (core 3.3.12).
  Dev board: SuperMini on-board LED GPIO8 (active low). Ring: define LYRA_PIN_LED.
- Touch ideas (pick before the PCB if we want 2 pads): hold-to-gesture clutch (replaces
  double-flick arming, no accidental triggers); tap / double-tap / long-press buttons;
  touch+gesture combos (doubles the gesture set); long-press "charge up" glow;
  touch wakes from deep sleep (TTP223 out -> RTC GPIO 0-5); 2 pads + 2 TTP223 = swipe
- DECIDED: TWO touch pads (2 x TTP223, same part = no extra fee) -> tap, double-tap,
  long-press, SWIPE across the finger (silent input: next/prev, volume, mode switch).
  Both outputs on GPIO 0-5 -> touching either pad wakes the ring from deep sleep (fav)
- Existing gestures (flick L/R, twist CW/CCW, pinch, double-flick arm, custom) were
  built for the WRIST. On the middle finger: twist same, flick stronger (more false
  triggers), pinch thumb-middle likely better. Needs axis remap + retrain + re-record
  customs. New finger-only options: table tap, knock, curl

## Lantern charging dock - BUILT 2026-10-10 (ring/lantern/build_dock.py)
- Model: PropCulture3D "John Stewart Power Battery" (ring/Lanterns_Johns_Power_Battery_2026_H2.3mf,
  Standard Digital File License: personal use, don't share/sell the modified files), scaled 60 %.
- lantern_dock_center_60.stl replaces Center + Emblem + Iris: 19.3 mm charging PEG (ring slides on
  face-up, magnet end against the lantern), lantern emblem on the peg tip, key fin (+-7.2 mm, from
  y 8) limits twist to ~+-2 deg, 2 pogo bores under the ring's charge holes, hall-sensor pocket
  behind the emblem, wire channel into the body. Fit-checked vs the ring: 0 collision.
- Contacts: brass pins (1.5 mm rod) glued in the ring's charge holes, + 4.96 mm, - 7.95 mm long,
  touching the PCB pads, flush with the bore. Pogo pins in the peg: plunger out 0.6-1.3 mm.
- Show press (ring worn): hall sensor behind the emblem feels the ring's gem-04 magnet -> lantern
  plays the charge sound/oath, tells the ring (BLE) to do the charge-up glow. Real charge = peg, ~2 h.
- REMOVABLE PEG (2026-10-10): lantern_peg_removable.stl + lantern_center_socket_60.stl. Disc moved
  back 2.4 mm; flat display emblem in front of it with a keyed socket (flat side) in the middle. The
  peg plugs in with a pre-wired 3-pin MAGNETIC pogo connector (5 V / GND / hall OUT; A3144 runs on
  5 V) - magnets hold the peg, pins carry power + hall signal. Pocket 10.6 x 5.2 x 4.6 mm per half
  (adjust MAG in build_dock.py to the connector you buy). Fit: ring/peg/centre all 0 collision.
- Still to do: base enclosure (USB-C cut-out, speaker grille, ESP32 + DFPlayer mounting).
- Other parts exported at 60 %: body_hollow (72 MB STL, 1.4 M triangles), top, handle, base, center_rings.

### (original notes)
User finds a lantern model online (STL) -> the charging hardware is added, positioned from
build_ring.py so it lines up with the ring:
- Post that fits inside the ring with 2 pogo pins under the ring's charge holes (KiCad pads
  (-5.0, 9.0) / (-8.2, 9.0); band holes 1.5 mm), magnet under the ring's gem-04 magnet,
  USB-C 5 V in the base. No soldering: pre-wired 2-pin magnetic pogo connector (~$2) +
  USB-C screw-terminal breakout (~$1-2) + optional pre-wired green LED. ~$3-5, separate from JLC.
- Charging: 5 V -> ring pads -> B5819WS -> TP4054 (~21 mA) -> 301012. ~1.5-2 h full; reverse
  insertion just doesn't charge (diode).
- SPEAKER IN THE LANTERN (not the ring - no height/space/budget in the ring): simplest = a mini
  Bluetooth speaker inside the lantern, phone (LYRA app) plays the lines through it; alternative =
  ESP32 SuperMini + DFPlayer Mini (MP3 + microSD) + speaker on jumper wires, plays on its own when
  the ring is docked.
- Show moments (firmware + app, no ring hardware changes):
  * Say the oath (phone speech recognition) while docked -> ring "charge-up" glow + buzz,
    lantern plays the line. Real charging still takes ~1.5-2 h.
  * Double-knock the ring on a surface (LSM6DS3TR-C hardware tap detect) -> ring reads VBAT_SENSE
    -> logo flashes the level, low-battery buzz; phone/lantern says "Ring at N% charge".
  * While charging (CHRG_N low): slow "recharging" logo pulse, solid when full.

## Chip decision
- v1: ESP32-C3. SuperMini dev board already runs the gesture firmware, so testing
  matches the final ring
- v2 option: nRF52840. Days of battery instead of ~1 day. Port is moderate:
  lyra_features.h + lyra_classifier.h port as-is; NimBLE -> Bluefruit,
  Preferences -> InternalFS, esp_* watchdog/sleep -> nRF equivalents.
  Dev board for the port: Seeed XIAO nRF52840
- nRF52 still needs a battery; it just draws less, so same battery lasts longer
  (or a smaller battery -> thinner face)
- Don't order two PCB designs (~double cost). Compare both chips on cheap dev
  boards, then put ONE chip on the single PCB order

## Charging
- v1: two charge pads (just copper on the flex), dock with pogo pins
- v2: wireless/inductive like Oura (coil as traces on the flex + receiver IC,
  custom dock). Leave room on the flex for it

## Manufacturing (no soldering)
- JLCPCB: flex PCB, fab + assembly of ALL chips and passives, top side only if possible
  - KiCad + Fabrication Toolkit plugin -> Gerbers, BOM, CPL
  - ENIG finish, impedance control (50 Ohm antenna feed), JLC DRC rules
  - Every part needs an LCSC number; prefer basic parts
  - Order 5, assemble 2 (spare)
- JLC3DP: ring parts. Body in SLA resin or MJF nylon, window/gems in clear or
  translucent resin
- Me: plug in battery + motor, assemble band halves, window, cover (~10 min)
- Programming: SWD/UART test pads; Raspberry Pi as programmer (no extra purchase).
  JLC won't install LiPos

## Durability
- Flex is bent once at assembly then static inside rigid plastic -> on/off is fine
  (flex only fails from repeated bending)
- Flex: 2-layer, ~0.1-0.2 mm bare, ~1.2 mm with chips + stiffeners; battery socket
  ~2-3 mm, goes in the thickest side wall near the face
- Band in MJF nylon (tough), not standard resin (brittle). No wall < ~0.6 mm
- Battery wires (~0.6-0.8 mm each): ~1.5 x 1 mm groove from battery pocket into
  the side wall; plug+socket (~4 x 5 x 3 mm) in a side-wall pocket. Run is only
  ~5-10 mm -> ask seller for SHORT leads (15-20 mm); fallback: coil slack in a
  ~6 x 6 x 3 mm shoulder pocket (can't trim without soldering)
- Glue-seal halves (splash-proof, not waterproof). Slack + printed groove for
  battery wires. Round off bezel edges so the face doesn't snag

## Looks
- Pads on the inside of the band, seams on existing edges, sanded
- Paint: NON-metallic (matte/satin gold acrylic). Metallic paint blocks Bluetooth
- Resin print + paint looks like jewellery; grey PLA looks printed

## One-order checklist (check everything before ordering)
- [ ] Every circuit block proven on the SuperMini first (IMU, charger, LED, touch, sleep)
- [ ] ERC clean, DRC clean with JLC rules, JLC DFM check clean
- [ ] KiCad STEP placed in Fusion ring model, everything clears
- [ ] All parts in stock at LCSC, footprints and rotations checked in JLC 3D preview
- [ ] RF section copied exactly from Espressif + antenna maker reference layout
- [ ] Pin assignments reviewed by a second person
- [ ] Test pads for programming/debug
- [ ] Paper/printed mock of the flex wrapped in printed band halves
- [ ] v1 minimal: no wireless charging, nothing optional
- Remaining risk: antenna range (expect shorter, fine for phone in pocket)

## Next steps
0. [DONE] Chip = ESP32-C3 (budget). Touch = 2 x TTP223 (2 pads, swipe). IMU = LSM6DS3TR-C
1. ME: print lyra_band_US10.stl + lyra_logo_frame_hollow.stl in PLA; check size 10
   on the middle finger, test-fit a 10 x 12 x 3 mm dummy (or the real 301012) in the pocket
2. Dev board: new IMU driver, then 180 mAh cell via charger module, measure current
   (30 mAh / measured mA = ring battery life); IMU wake + sleep, LED, TTP223 touch
3. [DONE 2026-10-09] Ring model edits + fit check (ring/build_ring.py)
3b. [DONE 2026-10-09] Schematic: ring/kicad/gen_sch.py -> lyra_ring.kicad_sch (0 ERC errors,
   all pins verified by check_netlist.py), JLC BOM csv, cost.py live pricing
3d. [DONE 2026-10-10] Final 3D fit: ring/check_board_3d.py with the REAL board (KiCad GLB, every
   part's 3D model): frame/band/battery clear; diffuser needed a 1.65 mm underside pocket (SOT-23-6
   ~1.45 mm) and the LED pocket rotated (LED runs along Y) -> now PASS. Tallest part 1.54 mm.
   JLC live quote (2026-10-10): 5 pcs 4-layer 24x27 0.8 mm = $8.00 web / $2.10 via JLCONE app
   (+$5 ENIG if chosen); DHL to SG shown $31.23 (cheaper lines at checkout); coupons $30 + $20 shown.
3c. [IN PROGRESS 2026-10-09] PCB (ring/kicad): option A = chip antenna back (printed one didn't fit,
   top-only assembly). 60 parts, JLC ~$51-58. Board 20x27 + wings to +-12 at the magnet end.
   gen_pcb.py (placement) + legalize.py (no overlaps, 63% fill) -> lyra_ring.kicad_pcb: 0 overlaps,
   0 copper DRC errors before routing. Ring fit re-checked (pocketed diffuser, wider PCB): all clear.
   UPDATE 2026-10-09 pm: now 4-LAYER (Economic PCBA supports it): F / In1 solid GND plane
   (marked power-only in the DSN) / In2 signals / B. Escape channels around the ESP32 in
   legalize.py; LED + touch-pad stubs pre-routed; jar now in ring/kicad/tools/. Best so far:
   ~13 unconnected. NEXT: route.py (fresh 150 passes, then 2x --keep), check, finish leftovers.
   Freerouting runs all CPU cores and makes the Mac hot -> run it when the laptop can cool.
   ROUTING: route.py with freerouting-2.5.0.jar + brew openjdk (native CLI crashes). Test run of
   5 passes left 46 unrouted / 18 violations -> NEXT: run ~60-100 passes, then fix leftovers by hand,
   DRC, export Gerbers/BOM/CPL, STEP fit check. Jar is in the session scratchpad: re-download from
   github.com/freerouting/freerouting/releases v2.5.0 if gone.
   Battery: user still choosing (layout assumes pressure-contact pads J1+/J1- on the bottom).
   Delivery to Singapore: JLC ~4-7 days production + ~7-15 days cheap shipping.
4. KiCad: import ring/lyra_pcb_outline.dxf as Edge.Cuts, zones from pcb_outline.py,
   schematic from reference design, layout
5. Parts list with LCSC numbers (incl. battery socket <= 3.0 mm, SWD pads)
6. STEP -> back into build_ring.py / Fusion fit check, one-order checklist, order

## Also
- Common App essay tweak: not started yet (need file path)

### Order decision (2026-10-10)
- Budget: under S$60 after coupons. Order 5 bare boards, **3 assembled**.
- Live estimate for 3 assembled: parts $19.41 + extended fees $18 (6 parts) + setup/PCB/shipping = US$55-62 (~S$71-80) before coupons.
  With the $30 coupon ~S$32-42; with the $20 coupon ~S$45-55.
- No basic/preferred (fee-free) alternatives on JLC for: ESP32-C3FH4, 40 MHz crystal, 6.8 nH (L3), chip antenna, LSM6DS3TR-C, TTP223. Fees stay at $18.

### PCB finished (2026-10-10)
- Fixed by me (no hand routing needed): 7 open connections, 3 clearance, 2 thermal, dangling items;
  floating GND fill patches (ESP32 decoupling caps, crystal, U4 had NO path to the GND plane) -> GND vias;
  C7 moved next to ESP32 pin 18, C2 next to pins 2/3; C41 removed (no room by U3);
  RF trace now 6.8 mm top layer, no vias (was 7.9 mm + 2 vias); crystal lines 5.1 / 8.0 mm (were 7.1 / 12.2).
- export_jlc.sh bug fixed: inner layers In1/In2 were missing from the Gerbers.
- Checks: DRC 0/0/0, parity 0, netlist 0 mismatches, 3D fit PASS. Details: ring/kicad/fixups/README.md.
- Order: 5 boards, 3 assembled, ~US$55-62 before coupons. Coupon center: no public PCBA coupon fits
  (EasyEDA PCBA $10 = EasyEDA designs only; JLCONE PCBA $20 needs >$100); JLCONE 4-layer PCB $5 applies.
  New-account coupons only visible after sign-up.

### Audit (2026-10-10, user's lead-engineer checklist): see ring/AUDIT.md
- New: R31 10k CHRG_N pull-up (real bug, datasheets), BLE OTA (lib/lyra_ota.h + tools/ota_ring.py),
  bottom +/- marks, lantern_display_plug.stl, dock pogo bore 1.6 / socket clearance 0.25, sliver cleanup.
- ring/kicad/audit.sh re-runs every check (3 passes all clean: DRC 0/0/0, parity 0, netlist 164/164,
  ERC 0, Gerbers 4 layers, BOM=CPL 46 refs, LCSC 23/23 in stock, 3D PASS).
- Known compromises + things only real parts can confirm: listed in ring/AUDIT.md.

# LYRA ring: pre-manufacturing audit (2026-10-10)

Re-run any time: `ring/kicad/audit.sh` (schematic -> netlist -> ERC -> DRC + parity -> JLC files +
LCSC stock -> 3D fit). Last result: everything passes, 3 independent passes.

## Fixed during the audit
1. CHRG_N could read "charging" forever: TP4054 keeps an 8-35 uA pull-down after the charge ends,
   ESP32 internal pull-up is 45k, VIH = 0.75 x 3.3 = 2.475 V -> pin sits at ~1.7-2.9 V. Added R31
   10k to 3V3 (>= 2.95 V). Both numbers from the two datasheets.
2. Export script left out the inner copper layers In1/In2 (4-layer board!). Fixed + checked in the zip.
3. Floating GND fill patches (ESP32 decoupling, crystal, U4) -> GND vias to the In1 plane.
4. BOM had a "TBD" battery line (JLC would flag it) -> J1 is bare pads, no part.
5. Dock: flat display emblem was cut away by the peg cut-out (0.8 mm floating sliver) -> new
   `lantern_display_plug.stl` (emblem on a keyed plug for when the peg is out).
6. Dock fits widened for FDM: pogo bores 1.4 -> 1.6 mm (P100 pins, 1.36 mm barrel), peg plug in
   socket 0.15 -> 0.25 mm clearance.
7. Ring/dock STLs: boolean slivers removed (each print file = one solid).
8. No firmware update path once the ring is sealed -> BLE OTA (`lib/lyra_ota.h`, `tools/ota_ring.py`).
9. Bottom silkscreen polarity marks (+/-) for battery, charge and motor pads.

10. Recommended fixes applied: ring charge holes 1.5 -> 1.6 mm (brass rod glued, FDM holes print
    small), diffuser plug clearance 0.15 -> 0.20 mm, `ring_size_test_US10.stl` (plain band with the
    real bore, ~10 min print: try it on first), ENIG finish added to the order steps, dock
    rotation check now reports the real stop angle (fin stops twist at +-3 deg; contacts allow +-4.3).

## Verified against datasheets (pin by pin)
ESP32-C3FH4 (33 pins; 19-24 NC = in-package flash), TP4054 (1 CHRG 2 GND 3 BAT 4 VCC 5 PROG;
47k -> 21 mA), XC6206 (1 VSS 2 VOUT 3 VIN), TTP223-BA6-TD (1 OUT 2 GND 3 SO 4 SLH 5 VDD 6 STG; SLH/STG
grounded = active-high momentary, must not float), LSM6DS3TR-C (14 pins; SA0=GND -> 0x6A, CS=VDDIO -> I2C,
10/11 NC), AO3400A (1 G 2 S 3 D; Vth 0.65-1.45 V, Rds spec'd at 2.5 V), 40 MHz crystal (1/3 crystal,
2/4 GND; CL 15 pF vs 22 pF caps + stray ~14 pF; +-10 ppm), antenna (Walsin series 6.8 nH = L3).

## Known compromises (not fixed, on purpose)
- ESP32 VDDA (pins 31/32): nearest 100 nF is 8.7 mm away (a 3V3 via to the inner 3V3 fill sits right
  at the pins). Moving C3 next to them was tried: no room next to the RF line. Effect: slightly more
  noise on the radio supply; fine for BLE at desk range.
- Supply: Espressif rates the ESP32-C3 supply at >= 0.5 A (Wi-Fi). XC6206 = 200 mA, the 30 mAh cell
  less. OK for BLE at 0 dBm (firmware); never enable Wi-Fi on the ring.
- No ESD/TVS on the exposed charge contacts (no board area). D2 blocks reverse polarity.
- Antenna footprint pad gap 1.7 mm vs Walsin's suggested 2.3 mm: small detuning.
- Silkscreen reference designators off (board is sealed; JLC places from the CPL).

## Must be checked with real parts (cannot be verified in software)
- Battery: buy it, measure L x W x T INCLUDING the protection board and tab positions. Pocket is
  11 x 13 x 3.9 mm, tab pads at ring-view y = 4.9 mm, x = +-2.6 mm. If different, update BAT / the J1 pads (build_ring.py, gen_pcb.py) before ordering.
- Brass charge pins: cut 0.1-0.2 mm long (+ 4.96, - 7.95 mm), file to fit with a multimeter
  (continuity bore -> PCB pad) before closing. Pressure contacts (battery, motor, charge) are the
  weakest point: consider ENIG (gold) finish at JLC (~+$5) so bare pads don't oxidise.
- FDM holes print small: holes are now 1.6 mm (charge) / 1.6 mm (pogo) for snug + glue; if still tight, open with a 1.5 / 1.6 mm drill bit.
- Ring size: print `ring_size_test_US10.stl` first and try it on (bores print ~0.1-0.3 mm small; if tight, set Bambu Studio 'X-Y hole compensation' +0.1 mm, or raise BORE_D in build_ring.py).
- Touch through the PLA diffuser, BLE range, battery life, first flash via the bottom pads.

## Functional wiring audit (lifecycle walkthrough, 2026-10-10)
Verified (datasheet / netlist / firmware cross-checked):
- Boot: SPI boot needs GPIO2=1, GPIO9=1 (GPIO8 any; =1 for download). R2/R3/R4 10k pull-ups on
  GPIO2/8/9; BOOT pad pulls GPIO9 low for flashing. EN 10k + 1 uF (~10 ms) vs >= 50 us required.
- I2C: SDA GPIO6 / SCL GPIO7, 4.7k pull-ups, 400 kHz: rise ~80 ns << 300 ns. LSM6 SA0=GND -> 0x6A
  (datasheet 1101010b) = firmware LSM_ADDR. CS tied high -> I2C mode.
- Every firmware pin = netlist: LED 10, touch 0/1, motor 5, VBAT 4, CHRG 20, IMU INT1 3.
- Wake: GPIO0/1/3 are in the VDD3P3_RTC domain (deep-sleep wake capable); TTP223 out and LSM6
  INT1 are push-pull, active high = ESP_GPIO_WAKEUP_GPIO_HIGH.
- Motor: low-side AO3400A (G1 S2 D3), gate 100R + 10k pull-down (off during boot/sleep), flyback
  1N4148WS cathode at VBAT. Vth 0.65-1.45 V, Rds spec'd at 2.5 V gate -> fully on at 3.3 V.
- Charger: 5 V -> B5819WS (reverse-polarity block) -> TP4054 VCC (>= 4.0 V min, ~4.6 V after diode)
  -> BAT; 47k -> 21 mA; CHRG with R31 pull-up reads LOW charging / HIGH done.

Logic traps found and fixed (firmware):
1. Dock: firmware never slept while charging or connected; awake the ESP32 draws 13-23 mA (CPU only,
   datasheet table 5-8) out of the 21 mA charge current -> barely charges, TP4054 never terminates,
   never "FULL". Now: dock mode = deep sleep, timer check-in every 2 min (~6 s awake), FULL detected
   across sleep (RTC memory).
2. Ring never slept while the lantern was connected (always, on the desk) -> ~1.5 h battery. Now
   idle sleep after 5 min regardless; motion / commands count as activity.
3. Lantern: dropped the charging glow and said "connected" on every check-in. Now holds the glow
   (5 min without a report = left the dock) and stays quiet on reconnects within 10 min.

Open risks (need real hardware):
- Peak current: BLE TX bursts + motor (~60-80 mA typical 6 mm coin motor, check yours) from a 30 mAh
  cell whose internal resistance isn't specified. Firmware reserve at 5 % (3.5 V) keeps the LDO in
  regulation; if resets happen: don't buzz while transmitting, lower motor PWM.
- Dead-flat cell on the dock: TP4054 trickle (~5 mA below 2.9 V) may not boot the ESP32 cleanly
  until the cell recovers; it will charge, the ring may just stay silent for the first minutes.
- Lifting the ring off the dock above 4.1 V can make it report "FULL" once (same signal as done).

## Round 3 ("check more", 2026-10-10)
Fixed:
- Vias inside small pads (solder wicking -> weak joint): C8 pad 1 and U4 pad 3 (right touch input).
  Re-routed; only U1's 4 exposed-pad thermal vias remain in a pad (standard).
- Lantern hall sensor: A3144 datasheet = 3.8-40 V supply, open collector, SOUTH pole only. Docs said
  3.3 V. Now: bare A3144 on 5 V, OUT -> GPIO3 with internal pull-up (never sees 5 V), no KY-003
  module (its pull-up goes to 5 V). Ring magnet must face SOUTH side out - test before gluing.
- DFPlayer TX: lantern never reads it -> leave it unconnected (5 V logic risk on the ESP32).
- LSM6 sleep: also reads WAKE_UP_SRC before sleeping (a stuck latched INT1 would wake-loop).
Verified:
- LSM6 register values decode correctly against the register map (CTRL1_XL 0x48 = 104 Hz +-4 g,
  CTRL2_G 0x4C = 104 Hz 2000 dps, TAP_CFG 0x8F, INT_DUR2 0x26, WAKE_UP_THS 0x80, MD1_CFG 0x08).
- Battery ADC: 4.2 V / 2 = 2.1 V inside ATTEN3 range 0-2500 mV (+-35 mV), 100 nF on the input as the
  datasheet's test condition. Touch long-press 700 ms < TTP223 6 s auto-release.
- Standby estimate from datasheets: ESP32-C3 deep sleep 5 uA + 2 x TTP223 3.5 uA + XC6206 1 uA +
  divider 2 uA + LSM6 accel ~40-50 uA (104 Hz; 85 uA at 208 Hz, 9 uA at 12.5 Hz, interpolated)
  = ~60 uA -> ~3 weeks on 30 mAh (sensor dominates; drop the knock ODR if standby matters more).
- JLC limits: 0.3 / 0.5 mm vias, min track 0.097 mm (JLC 4-layer min 0.09 mm).

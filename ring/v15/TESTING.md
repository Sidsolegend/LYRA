# v1.5 - test everything before the board order

Order the LCSC parts first, as a test kit: the motor is low on stock, and these are the same parts you'll solder
on the ring. Order the JLCPCB board only once every test below passes. If one fails, send me the numbers and
I'll fix the design before anything is ordered.

## 0. What you need
- **Have / ordered:** ESP32-C3 SuperMini, Pinecil, 301012 cells, 2 mm brass rod, 30 AWG wire, 3x1 magnets, Kapton,
  TTP223 modules, pogo pins, A3144, USB-C board, multimeter, calipers.
- **LCSC order (now, the complete list):** upload `lcsc_order.csv` (below).
- **What's in it:** everything in `PARTS_TO_BUY.md` (TP4054, B5819WS, 1 µF, 10 µF, **motor C2992359**),
  plus for the test circuits: AO3400A (C20917) x5, 1N4148WS (C2128) x5.
- **Optional:** an LSM6DSV16X breakout (Adafruit: address 0x6A out of the box; SparkFun: set its ADR jumper to 0x6A).
- **Print (PLA, 0.2 mm):** everything in `print_A/`, plus the dock's `_PRINT` files in `../lantern/v15/`.

## 1. Prints and mechanical fit (no electronics)
| # | Test | Pass if |
|---|---|---|
| 1.1 | Wear `t1_profile_slice_wearable` for a few minutes | comfortable; you're happy with the height above the finger |
| 1.2 | `t5_hole_test_v15`: brass rod in 2.0 / 2.1 / 2.2, pogo pin in 1.5 / 1.6 / 1.7, magnet in 3.1 / 3.2 / 3.3 | the rod slides in **2.1**, the pogo is snug in **1.6**, the magnet presses into **3.3**. If your printer needs a different size, tell me which hole worked |
| 1.3 | Print the real band (`1_band_PRINT`); drop `t3` (battery dummy), then a **real cell** into the pocket under the board | the real cell, protection board included, drops in flat and doesn't stick up past the pocket's top |
| 1.4 | Motor dummy `t4`, then the **real motor**, into its slot; glue-in lid `6_motor_lid` in place (not glued). First measure the motor and check how it connects: **wire leads, or spring contacts on a bracket** (my v2 notes say a 4.5 x 4.5 x 11.6 bracket with spring contacts). With spring contacts, solder short 30 AWG wires to the two tabs | the motor drops straight in; the lid sits flush with the housing top; send me its real size and where the contacts / leads are |
| 1.5 | `t2_board_dummy` onto its ledge with the cell and motor in | the dummy sits flat on the ledge, not rocking |
| 1.6 | Face plate, diffuser, lens, gems on top (dry fit) | everything seats; the gems are flush with the rims |
| 1.7 | Brass rods (2 x 4.3 mm) into their holes from the finger side | the rod tops sit level with the ledge under the board; the bottoms are flush with the finger hole (file them) |
| 1.8 | Magnet into its hole in the face plate (under the +y gem) | it presses in, top flush with the slot floor |
| 1.9 | Dock: socket, peg (with 3 rods in the plug end), display plug; pogo pins pushed into the peg from the back | the peg pushes in turned 90° back and locks with a quarter turn; the display plug locks the same way; the ring slides onto the peg and can't twist more than a couple of degrees |

## 2. Electronics on the SuperMini (same chips and pins as the ring)
Wire the modules to the SuperMini: **touch OUT -> GPIO0, IMU SDA/SCL -> GPIO6/7, IMU INT1 -> GPIO3,
motor driver gate -> GPIO5**. Build the ring firmware with `-DLYRA_DEVBOARD` (LED on GPIO8).

| # | Test | Pass if |
|---|---|---|
| 2.1 | **Touch through the real thickness.** Cut aluminium foil or copper tape to the ring's pad size, **6.0 x 3.75 mm**. Wire it with ~3 cm of thin wire to the TTP223 module's pad, and keep the module itself away from your hand. Put `b1_touch_coupon_3.3mm` (from `../v1/0_print_tests/`) on the foil and tap the top | the module LED lights **every** tap, 20 out of 20. Repeat with `b2` (3.0) and `b3` (2.0) so we know the margin |
| 2.2 | **IMU (optional breakout):** flash, open serial | the `# LSM6DSV found (v1.5 board)` line; flicks / twists / knocks give events |
| 2.3 | **Knock wake:** let it deep-sleep (5 min, or send `SLEEP`), then knock twice on the table | it wakes (serial restarts) on the knock, and on a tap of the pad |
| 2.4 | **Cell resistance:** read the cell's voltage (V1), then with one **100 Ω 0805** (from the LCSC order) held across its leads for **no more than 2 s** (V2). R = (V1 - V2) / (V2 / 100). The drop is only ~0.1 V, so read to the millivolt | under **1.9 Ω**: no brown-out risk; 1.9-3.4: fine except a full first-boot calibration at low charge; over 3.4: tell me |
| 2.5 | **Motor:** AO3400A + 1N4148WS on scrap board (gate 100 Ω from GPIO5, 10 kΩ gate-to-GND), motor from the cell | `BUZZ` / taps give a buzz you can feel through the printed band; note the cell voltage while it runs |
| 2.6 | **Runs on the cell:** power the SuperMini from the cell (cell + to 5V, - to GND), connect a phone over BLE, buzz the motor, leave it until the cell is low. **Never plug the SuperMini's USB in while the cell is wired to it: USB's 5 V would go straight into the cell.** Watch over BLE, not serial. (Some SuperMinis have a diode on the 5V pin, which makes this test harsher than the real ring: if it passes here, it passes on the ring) | no resets (LED restart, BLE drops) until the firmware's low-battery reserve |
| 2.7 | **Over-the-air update:** `firmware/tools/ota_ring.py` against the SuperMini | the update completes and it reboots into the new build |
| 2.8 | **Dock hall sensor:** A3144 on the SuperMini (5V supply, 10 kΩ from OUT to 3.3 V). Bring one 3 x 1 magnet up to its **branded (flat, printed) face**, flat on. Try both magnet faces: only one pole switches it. Measure the gap where it switches | it switches with the magnet **4 mm or more** away (that's the real gap in the dock: ~3.8 mm). Mark the magnet face that works: that face goes **up, toward the gem**, in the ring. If it only switches closer than 4 mm, tell me before printing the dock |
| 2.9 | **Charger (the ring's exact circuit, on scrap board):** TP4054 + B5819WS + 1 µF on its input + 10 µF on its output, and **five 10 kΩ in series (50 kΩ)** from PROG to GND. The ring uses 47 kΩ, above the 20 kΩ the datasheet family promises is stable, so this is worth proving. 5 V from the USB-C board, the cell on the output, multimeter (mA) in series with the cell | a steady **18-24 mA** into the cell (not jumping around), falling toward zero as the cell reaches **4.15-4.25 V**, and the TP4054 not hot. If the current is unstable or wrong, replace R30 on the board with **39 kΩ** (C25783), then **33 kΩ** (C25779) if still unstable. **Never lower: 20 kΩ would charge the 30 mAh cell at 50 mA.** If the cell turns out to be rated only 0.5C (15 mA max charge), go the other way: **68 kΩ** (C36871, 14.7 mA). Find the cell's charge rating (listing or seller) before relying on 47 kΩ's 21 mA (0.71C). (Before the board is ordered, just tell me and I'll change it in the design) |

## 3. Soldering practice (scrap board)
| # | Test | Pass if |
|---|---|---|
| 3.1 | Five flat 30 AWG joints on pads (tin pad, tin wire, press flat with the Pinecil's flat face) | every joint **under 0.8 mm** tall (calipers) |
| 3.2 | A SOT-23 and an 0805 by hand | clean fillets, no bridges, parts sitting flat (under 0.15 mm high) |
| 3.3 | A 2 mm brass rod soldered to a 2 mm pad | the solder ring stays within 3.2 mm across and 1 mm tall |

## Then
Send me: the hole sizes that worked (1.2), the cell's size and resistance (1.3, 2.4), the touch results for
3.3 / 3.0 / 2.0 mm (2.1), and anything that didn't fit. If it all passes, order the board from `kicad/jlc/`
with the settings in `README.md`.

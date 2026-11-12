# Building the LYRA glasses

The order matters: each step produces a number the next one needs. Do not print the module before the bench test and the measurements.

1. [Buy](#1-buy)
2. [Electronics on the desk](#2-electronics-on-the-desk)
3. [Optics on the bench jig](#3-optics-on-the-bench-jig)
4. [Measure your glasses](#4-measure-your-glasses)
5. [Print the module](#5-print-the-module)
6. [Assemble](#6-assemble)
7. [Align it on your face](#7-align-it-on-your-face)
8. [Present with it](#8-present-with-it)
9. [When something is wrong](#9-when-something-is-wrong)

## 1. Buy

Prices are rough estimates; check them. Buy two of the fragile parts.

| Part | Qty | Est. | Notes |
| --- | --- | --- | --- |
| Seeed XIAO ESP32-S3 (plain, not Sense) | 1 | $8 | Comes with a stick-on antenna: you need it |
| 0.42" OLED, 72x40, SSD1306, I2C, 4 pins | 2 | $7 | |
| Plano-convex lens, 12 mm diameter, f = 40 mm | 2 | $4 | The one the module uses |
| Plano-convex lens, 12 mm diameter, f = 25 mm | 1 | $3 | Optional: bigger text, but its edges get cut off in the module |
| Beamsplitter plate, 50/50, 15 x 15 x 1.1 mm | 2 | $8 | The combiner |
| Microscope cover slips, 22 x 22 mm | 1 box | $3 | Cheap combiner for the first bench test (dimmer) |
| Acrylic mirror sheet, 1 mm | 1 | $3 | Fold mirror: cut 14 x 10 mm with a craft knife. A 14 x 10 first-surface glass mirror is better if you can get one cut |
| LiPo 3.7 V, size 401530 (4 x 15 x 30 mm), with protection board | 1 | $5 | About 150 mAh: roughly 3.5 h |
| Slide switch SS12D00G3 (3 pins, 3 mm lever) | 2 | $1 | |
| M2 x 10 mm screws | 4 | $1 | Self-tapping, or machine screws driven into the plastic |
| M3 x 8 mm screws | 2 | | Optional: lock the bench jig carriages |
| 1/4"-20 nut | 1 | | Bench jig on a phone tripod |
| 30 AWG silicone wire, 4 colours | | $3 | |
| Black PETG, matte black paint or marker | | $3 | Shiny plastic near the optics reflects |
| Superglue or UV glue, thin double-sided foam tape, black tape | | $3 | |

Tools: soldering iron, calipers, craft knife, small Phillips screwdriver, phone tripod.

## 2. Electronics on the desk

**Wire it** as in [wiring.svg](wiring.svg), with wires about 150 mm long for now (you will shorten them in step 6):

| From | To |
| --- | --- |
| OLED GND | XIAO GND |
| OLED VCC | XIAO 3V3 |
| OLED SDA | XIAO D4 |
| OLED SCL | XIAO D5 |
| LiPo + | switch pin 2 (middle) |
| Switch pin 1 | XIAO BAT+ (pad on the back) |
| LiPo - | XIAO BAT- (pad on the back) |

Check the LiPo's polarity against the pads before soldering. Leave the battery off until the USB test below works. Plug the antenna onto the XIAO's U.FL socket.

**Flash it.** Libraries: Adafruit SSD1306, Adafruit GFX, NimBLE-Arduino 2.x. From `optimized/`:

```bash
arduino-cli compile --fqbn esp32:esp32:XIAO_ESP32S3:CDCOnBoot=cdc firmware/lyra_glasses
```

```bash
arduino-cli upload -p /dev/cu.usbmodem1101 --fqbn esp32:esp32:XIAO_ESP32S3:CDCOnBoot=cdc firmware/lyra_glasses
```

Replace the port with yours (`arduino-cli board list`). `CDCOnBoot=cdc` is required, or the serial commands get no answer.

**Check it.** Open a serial monitor at 115200:

| Do | Expect |
| --- | --- |
| Power on | "No script. Send one over USB." on the OLED, mirrored |
| `MIRROR H 0` | Text reads normally |
| `TEST` | A border and a centre cross. If the border is cut off, try `OFFSET 28 0`, then nudge the numbers |
| `NEXT`, `BACK`, `BLANK` | Cue changes, screen blanks |
| Send the sample (below) | "# script: 8 cues, 5 slides" |

```bash
python3 firmware/tools/glasses_send_script.py /dev/cu.usbmodem1101 glasses/example_talk.txt
```

**Connect the ring.** The ring needs the two-host firmware (`firmware/lyra_ring`, any build after the glasses were added) so it can stay connected to your phone too. Wake the ring: the status line's `?` turns into `-`. Send `RING CLUTCH 1` once: from then on gestures only count while your thumb is on the emblem, which is what you want on stage. Flick: the cue advances and the mark becomes `*`.

Then unplug USB, connect the battery, and switch on: it should run the same from the cell.

## 3. Optics on the bench jig

**Print** (PETG or PLA, 0.2 mm, no supports, as exported): `stl/bench_rail.stl`, `stl/bench_oled_carriage.stl`, `stl/bench_combiner_carriage.stl`, and a holder: `stl/bench_combiner_holder.stl` for a 22 mm cover slip or `stl/bench_combiner_holder_15.stl` for the 15 mm beamsplitter.

Before printing the OLED carriage, measure your OLED module and set `board_w`, `board_h`, `board_t` and `oled_stack_t` (board back to glass front) in `bench_jig.scad`. The scale only reads true if `oled_stack_t` is right.

**Assemble:**

1. Press the f = 40 lens into the rail, **flat face toward the scale**. The curved side rests on the lip.
2. Slide the OLED carriage on from the scale end and push the module into its pocket, glass toward the lens.
3. Slide the combiner carriage on from the other end, press the holder onto the peg, and stand the combiner in its slot (a cover slip needs a bit of tape).
4. Press the 1/4"-20 nut in from below and put the jig on a tripod, combiner level with your right eye, about 15 mm in front of your glasses.

**Test**, wearing your glasses, with `MIRROR H 1` (the jig has one reflection):

1. `TEST`. Slide the OLED carriage until the border is sharp while you look at something across the room. **Read the scale: this is `focus`.** Expect about 38 with the f = 40 lens.
2. `TEST` again for cues. Read them in room light and near a window. Too faint with the cover slip: switch to the beamsplitter.
3. Decide whether 12 characters x 4 lines at this size works for you. If not, stop here: a different display or lens changes everything after this step.

## 4. Measure your glasses

These go into the MEASURE block at the top of `temple_module.scad`.

| Parameter | How |
| --- | --- |
| `arm_t`, `arm_h` | Calipers on the right temple arm, 10 to 60 mm behind the hinge. If it tapers, use the largest value |
| `hinge_to_lens_front` | Hinge pin to the front face of the lens at its outer edge, along the arm |
| `front_clear` | Lay a ruler across the lens front: how far the middle of the lens (or the rim) sits in front of its outer edge, plus 1.5 |
| `end_out` | How far the hinge / end piece sticks out past the arm's outer face |
| `clip_x0` | Where the arm becomes a plain bar behind the hinge |
| `pupil_in` | Half the distance across both arms' outer faces, minus your right monocular PD (on your prescription, or half the total PD) |
| `pupil_down` | Wear the glasses, look straight into a mirror, dot the lens over your pupil with a marker: height from the arm's centre line down to the dot |
| `eye_relief` | Lens front face to your eye: about 14 (12 mm from eye to lens, plus the lens) |
| `focus` | The scale reading from step 3 |
| `board_w`, `board_h`, `oled_stack_t` | Your OLED module, as in step 3 |
| `sw_l`, `sw_w`, `sw_h` | Your switch's body |

`image_out` and `image_up` (10 degrees each) set where the text appears. Leave them for the first build.

Then run the checks. They must all say ok:

```bash
python3 glasses/verify.py
```

It also prints how much of the screen you will see ("deg of view vs deg of screen": view must be the larger number) and rewrites the STLs in `stl/`. If an assert stops it, the message says which measurement the layout cannot fit.

## 5. Print the module

Print the small parts first. Each takes minutes and saves a failed 3-hour print.

| Order | STL | Check |
| --- | --- | --- |
| 1 | `temple_clip_coupon.stl` | Snaps onto your temple arm from above and holds. Too tight or loose: change `arm_t`, `arm_h` or `snap` |
| 2 | `temple_head_top.stl` + `temple_head_bottom.stl` | The OLED drops into its pocket, the mirror into its slot, both halves close flat, two M2 screws bite |
| 3 | `temple_cage.stl` | The lens presses into its ring, the combiner slides into the groove from the open edge, the rails slide into the head's slots |
| 4 | `temple_top.stl` + `temple_bottom.stl` | The full housing |

Black PETG, 0.2 mm layers, 3 walls, no supports, every part exactly as exported (split faces are already down; the cage lies on its rib). Paint or marker the inside of the light channel and the cage's inner faces matte black.

The head from row 2 with the cage from row 3 is a working optical test on its own: hold it to your glasses, power the OLED, and you should see text. Do this before printing row 4.

## 6. Assemble

![bottom half](renders/module_open.png)

The bottom half, split face up: light channel and OLED pocket at the left, then the battery bay and the XIAO bay, with a screw post between and after them.

1. **Mirror.** Cut the acrylic mirror to 14 x 10 mm. Peel the film. Stand it in the diagonal slot of the bottom half, mirror side toward the OLED and the opening.
2. **OLED.** Glass forward, into its pocket. Run its four wires through the notch in the wall behind it into the battery bay.
3. **Switch.** In the top half, push the switch up into its pocket at the top of the battery bay, lever through the slot, pins toward you. A dab of glue holds it.
4. **XIAO.** Shorten the wires and solder as in [wiring.svg](wiring.svg), leaving about 30 mm of slack on the switch wires so the halves can open. The XIAO stands in its bay with the USB-C socket down through the floor opening. Wires between the bays run along the floor, through the notch under the screw post.
5. **Antenna.** Lead it out through the small window at the top of the XIAO bay and stick the antenna on the housing's outer face. Cover it with black tape.
6. **Battery.** Into the bottom of its bay, held with foam tape. Switch and solder joints sit above it.
7. **Close** with four M2 x 10 screws from the top. Switch on: text on the OLED.
8. **Cage.** Press the lens into the ring, **flat face toward the housing**. Slide the combiner into the groove from the open (front) edge. Do not glue yet. Slide the cage's two tongues into the slots on the housing's inner face.
9. **Clip** the module onto the right temple arm from above. The glasses will not fold with it on.

## 7. Align it on your face

Send `MIRROR H 0` (the module has two reflections), then `TEST`.

| You see | Do |
| --- | --- |
| A sharp border, 10 degrees up and to the right | Done. Go to the last row |
| A blurry border | Slide the cage in or out of the housing (1.5 mm each way) until it is sharp |
| Sharp, but part of the border missing | Your pupil is off the beam. Slide the module along the arm, or bend the arm in or out slightly. If it stays cut, re-measure `pupil_in` / `pupil_down` and reprint only the cage |
| Text in the wrong place but complete | Change `image_out` / `image_up` and reprint only the cage |
| Nothing | Look into the cage from the front with the OLED on: you should see the lit lens. If not, the mirror is in backwards or the OLED is off |
| Text mirrored or upside down | `MIRROR H 1` / `MIRROR V 1` |
| A faint second copy of the text | The acrylic mirror's front surface. Live with it, or fit a first-surface mirror |
| It is right | A drop of glue on the combiner in its groove, and one on each rail tongue |

## 8. Present with it

**Write** the script as plain text: `## Title` starts a slide, a blank line ends a cue, and each cue must fit 12 characters x 4 lines. See [example_talk.txt](example_talk.txt).

**Preview** it. Every cue is drawn as the glasses will show it, and cut ones are marked:

```bash
python3 firmware/tools/glasses_preview.py talk.txt
```

**Send** it over USB (it stays in the glasses until you send another):

```bash
python3 firmware/tools/glasses_send_script.py /dev/cu.usbmodem1101 talk.txt
```

**On stage:**

| Gesture (thumb on the emblem) | Does |
| --- | --- |
| Flick | Next cue. The timer starts on the first one |
| Twist | Previous cue |
| Pinch | Blank the screen; the next flick or twist brings the cue back |
| Swipe on the touch pad | Next / previous |
| Double tap | Restart the timer |

The bottom line shows slide number, ring state and time: `S3/5  *04:12`. `*` ring ready, `-` connected but not armed yet, `?` no ring.

**Before a talk:** charge it (USB-C on the underside, switch on while charging), send the script, wake the ring and check for `*`, flick through once, send `RESET`. With no ring for 10 minutes the glasses switch themselves off; switch off and on to wake them.

Check the event's rules first: some require presenting without notes or devices.

## 9. When something is wrong

| Problem | Likely cause |
| --- | --- |
| Serial commands get no answer | Built without `CDCOnBoot=cdc` |
| "! OLED not found on D4/D5" | SDA and SCL swapped, or VCC not on 3V3 |
| Border cut off on the OLED itself | Panel offset: `OFFSET 28 0`, then adjust |
| `?` never changes | Ring asleep (tap it), antenna not plugged in, or the ring is on old firmware and already connected to your phone |
| `-` but gestures do nothing | Ring not armed: `RING CLUTCH 1`, then hold the emblem while gesturing |
| Text too faint | Cover slip combiner: use the beamsplitter. `CONTRAST 255` is already the default |
| Glasses off after a break | Auto-off after 10 minutes without the ring: switch off and on |
| Will not charge | The switch must be on: it sits between the cell and the XIAO |
| Module slides on the arm | Thin foam tape inside the channel |
| Image shakes when you move | Cage tongues not glued, or the module is loose on the arm |

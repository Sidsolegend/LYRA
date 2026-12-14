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
10. [Optional: battery gauge](#10-optional-battery-gauge)
11. [The vision version](#11-the-vision-version)
12. [Show Jarvis 2 on the glasses](#12-show-jarvis-2-on-the-glasses)

## 1. Buy

Prices are rough estimates; check them. Buy two of the fragile parts.

| Part | Qty | Est. | Notes |
| --- | --- | --- | --- |
| Seeed XIAO ESP32-S3 (plain, not Sense) | 1 | $8 | Comes with a stick-on antenna: you need it |
| 0.42" OLED, 72x40, SSD1306, I2C, 4 pins | 2 | $7 | |
| Plano-convex lens, **10 mm** diameter, f = 40 mm, 2.3 mm thick | 2 | $4 | The one the module uses. A 12 mm f = 40 also works: set `lens_d = 12` and `lens_edge_t = 2.0` in both .scad files. Smaller than 10 mm does not fit |
| Watch crystal, flat round, **1 mm**, **15 mm** diameter, clear glass | 1 lot | $2 | Cheap starter combiner for the module and the 15 mm jig holder: dim (about 8 % reflection) but fine for the first build |
| Beamsplitter plate, 50/50, 15 x 15 x 1.1 mm | 2 | $8 | The brighter combiner, for when the glass one is too dim. It dims your view of the room by half in that corner |
| Microscope cover slips, 18 x 18 or 22 x 22 mm | 1 box | $3 | Cheap combiner for the first bench test only (dimmer, and too thin for the module: it is about 0.15 mm in a 1.4 mm slot) |
| Acrylic mirror sheet, **1.6 mm**, silver, one-sided | 1 | $3 | Fold mirror: score and snap to 14 x 10 mm with a craft knife. 1.6 mm is what the slot is cut for; a thinner one would rattle. A first-surface mirror removes the faint second copy of the text, but is hard to find at this size |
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

**Print** (PETG or PLA, 0.2 mm, no supports, as exported): `stl/bench_rail.stl`, `stl/bench_oled_carriage.stl`, `stl/bench_combiner_carriage.stl`, and a holder: `stl/bench_combiner_holder.stl` for a 22 mm cover slip, `stl/bench_combiner_holder_18.stl` for an 18 mm one, or `stl/bench_combiner_holder_15.stl` for the 15 mm beamsplitter or watch glass.

Before printing the OLED carriage, measure your OLED module and set `board_w`, `board_h`, `board_t` and `oled_stack_t` (board back to glass front) in `bench_jig.scad`. The scale only reads true if `oled_stack_t` is right.

**Assemble:**

1. Press the 10 mm f = 40 lens into the rail, **flat face toward the scale**. The curved side rests on the lip.
2. Slide the OLED carriage on from the scale end and push the module into its pocket, glass toward the lens.
3. Slide the combiner carriage on from the other end, press the holder onto the peg, and stand the combiner in its slot (a cover slip needs a bit of tape).
4. Press the 1/4"-20 nut in from below and put the jig on a tripod, combiner level with your right eye, about 15 mm in front of your glasses.

**Test**, wearing your glasses, with `MIRROR H 1` (the jig has one reflection):

1. `TEST`. Slide the OLED carriage until the border is sharp while you look at something across the room. **Read the scale: this is `focus`.** Expect about 38 with the f = 40 lens (the module shows about 20 degrees of view for a 13 degree screen).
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
3. **Switch.** In the top half, push the switch up into its pocket at the top of the battery bay, lever through the slot, pins toward you. A piece of foam tape holds it, not glue.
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
| It is right | Tape the combiner into its groove with a small piece of tape, and each rail tongue to the housing with a strip of foam tape. Nothing is glued: every printed part and every bought part can come out again |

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

Or over Bluetooth from a laptop, with the glasses switched on nearby and no cable:

```bash
python3 firmware/tools/glasses_send_script.py --ble talk.txt
```

Anything in Bluetooth range can send the glasses a script or a command; there is no pairing. Switch them off when you are not using them.

**On stage:**

| Gesture (thumb on the emblem) | Does |
| --- | --- |
| Flick | Next cue. The timer starts on the first one |
| Twist | Previous cue |
| Pinch | Blank the screen; the next flick or twist brings the cue back |
| Swipe on the touch pad | Next / previous |
| Double tap, left pad | Restart the timer |
| Double tap, right pad | Switch between the teleprompter and the Jarvis cards (section 12) |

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
| Image shakes when you move | Cage tongues not taped, or the module is loose on the arm |

## 10. Optional: battery gauge

Two 220k resistors and one wire, as on the left of [wiring_vision.svg](wiring_vision.svg): the resistors in series from the switched battery + (switch pin 1) to GND, their midpoint to D0. They fit in the space above the battery. Then send `BATT 1` once.

| With the gauge | |
| --- | --- |
| `INFO` | Shows the battery in mV and percent |
| Under 10 % | The ring mark on the bottom line flashes `!` |
| Empty | "Battery empty." and the glasses switch off before the cell's own cut-off |

Without the resistors leave it off (`BATT 0`, the default): the unconnected pin reads nonsense and the glasses would switch off.

## 11. The vision version

A pinch takes a photo, a server on your laptop asks a vision model what it shows, and the answer appears on the OLED and is spoken through a bone-conduction speaker. Build and wear the teleprompter first: this adds a camera, Wi-Fi and audio on top of the same optics, and every one of those is easier to debug when the display already works.

![vision module](renders/vision_outside.png)

### Extra parts

| Part | Qty | Est. | Notes |
| --- | --- | --- | --- |
| Seeed XIAO ESP32-S3 **Sense** | 1 | $14 | Replaces the plain XIAO. Comes with the camera board and camera |
| MAX98357A I2S amplifier board | 1 | $4 | About 18 x 18 mm |
| Bone-conduction transducer, 8 ohm | 1 | $7 | About 22 x 14.5 x 8 mm: measure yours |
| *Alternative to the transducer:* 16 mm, 1 W, 8 ohm speaker (SP10-16mm-1W8R) | 1 | $1 | Same MAX98357A wiring. It is air-conducted, so it is audible to people next to you, and it is round (16 mm), so the transducer pocket in the print does not fit it: measure it and change the pocket before printing. Fine for the desk test of the audio path |
| 3 mm LED + 220 ohm resistor | 1 | $1 | The capture light. Not optional |
| LiPo 3.7 V, size 602030 (6 x 20 x 30 mm) | 1 | $6 | About 300 mAh, replaces the 401530 |
| OV2640 camera on a longer flex (optional) | 1 | $5 | Only if the stock camera's flex does not reach the turret |

### Server

On a laptop on the same Wi-Fi as the glasses (a phone hotspot works):

```bash
pip install flask anthropic
```

Test the plumbing first, with no model and no cost. It answers with the photo's size:

```bash
python3 glasses/server/vision_server.py --backend echo
```

Then the real thing. It needs an Anthropic API key, and each look is one paid API call:

```bash
ANTHROPIC_API_KEY=sk-ant-... LYRA_VISION_MODEL=<model id> python3 glasses/server/vision_server.py
```

Set `LYRA_VISION_MODEL` to the id of a vision-capable model from the model list in your API console (the server exits with a message if it is unset), and `ANTHROPIC_API_KEY` to your key. Photos are held in memory for the one request and never written to disk. Speech comes from macOS `say` (or `espeak-ng` on Linux).

### Firmware

Same sketch, built with the vision flag and PSRAM on:

```bash
arduino-cli compile --fqbn esp32:esp32:XIAO_ESP32S3:CDCOnBoot=cdc,PSRAM=opi --build-property "compiler.cpp.extra_flags=-DLYRA_VISION" firmware/lyra_glasses
```

```bash
arduino-cli upload -p /dev/cu.usbmodem1101 --fqbn esp32:esp32:XIAO_ESP32S3:CDCOnBoot=cdc,PSRAM=opi firmware/lyra_glasses
```

**Leave the microSD slot empty.** On the Sense board it shares D8, D9 and D10 with the capture LED and the amplifier's SD pin, and a card in it would fight them. Nothing in this build uses the card.

**Solder the battery wires first.** The BAT+ and BAT- pads are on the back of the XIAO, and the Sense's camera board mounts on that side: solder the two wires to the pads, then attach the camera board, and check that nothing presses on the joints.

Wire the LED, amplifier and transducer as on the right of [wiring_vision.svg](wiring_vision.svg):

| From | To |
| --- | --- |
| XIAO D8 | 220 ohm, then LED +; LED - to GND |
| XIAO D1 | Amp BCLK |
| XIAO D2 | Amp LRC |
| XIAO D3 | Amp DIN |
| XIAO D9 | Amp SD |
| XIAO 3V3, GND | Amp VIN, GND |
| Amp + / - | Transducer |

Then, over serial or Bluetooth:

| Send | Does |
| --- | --- |
| `WIFI <ssid>,<password>` | The network the laptop is on |
| `SERVER http://<laptop ip>:8000` | Where the server runs |
| `LOOK` | Take a photo now and answer "What am I looking at?" |
| `LOOK what does the label say` | Ask something else |
| `VOLUME 70`, `SOUND 0` | Speech volume; speech off |

A pinch on the ring does the same as `LOOK`; as with the teleprompter, the ring must be armed or in clutch mode. The answer replaces the cue for 12 seconds, or until your next flick or twist. In this build a pinch no longer blanks the screen; send `BLANK` for that.

### Module

The same `temple_module.scad` with `vision = true`. `verify.py` exports these alongside the teleprompter parts; the cage is the same part for both.

| STL | What changed |
| --- | --- |
| `temple_vision_top.stl` | XIAO Sense bay at the front with the camera turret on top (lens and LED holes), a longer battery bay behind it |
| `temple_vision_bottom.stl` | Matching bottom half |
| `temple_vision_ear_pod.stl` | Clips onto the arm near your ear and holds the transducer under the arm, facing your head. Prints standing on one end |

Set `sense_t`, `amp_*`, `cam_*` and `trans_*` in the .scad to your parts first: the defaults are typical sizes, not measurements.

![ear pod](renders/ear_pod.png)

The ear pod: the temple arm snaps into the channel at the top, the transducer sits in the cup below it.

Assembly differs from section 6 in four places:

1. The XIAO Sense stands in the **front** bay, USB-C down. Lead the camera up into the turret, lens through the round hole, and hold it with foam tape. If the flex does not reach, fit the longer one.
2. The LED goes in the small hole beside the lens, facing forward.
3. The battery lies against the inner wall of the rear bay with the amplifier against the outer wall. The switch sits past the battery's end, at the top.
4. Lead the two transducer wires out through the notch at the back of the housing and along the arm to the ear pod. Stick the transducer into the pod's cup with double-sided tape, face toward your head, and slide the pod along the arm until it rests on the bone just in front of or above your ear.

### C3 build (before the Sense arrives)

The same housing with `vision = true, c3 = true, round_speaker = true`, exported as `temple_c3_*.stl`. Every part comes out again: the housing closes with the 4 M2x10 screws, and nothing is glued.

| Part | How it is held |
| --- | --- |
| C3 SuperMini | Stands in the front bay, USB-C down through the floor. `c3_spacer` goes behind it and `c3_shim` in front. Both cover only the middle of the board, so both pad rows stay free for solder joints and wires. Take both out when the Sense goes in |
| OLED | Pocket between the halves; two ribs behind the board's side edges stop it sliding back. **Clip the header pins to about 1 mm** and solder the wires straight on: there is 2 mm behind the board at the header rows, not room for a plug |
| Amp (MAX98357A) | Its two side edges slide into slots on the outer wall and sit on a ledge 3.5 mm above the floor. Its parts face the battery. Keep the outer 0.5 mm of each side edge free of parts. Wire it with no terminal block. If your board is a different size, set `amp_guides_on = false` and hold it with foam tape |
| Battery (602030) | Lies against the inner wall, leads at the back end, pointing up. Lift it out through the roof hatch. A floor rib stops it sliding back, and the lid presses it down and holds it against the wall |
| Battery lid | Press it into the roof slot until the two bumps click under the roof. Lift it out with a nail under the flange's back end |
| Battery plug | A mated JST-PH 2.0 pair stands behind the amp, under the hatch, so you can unplug the cell without opening the housing |
| Lens | Presses into its ring past three crush ribs |
| Cage | A low bump on its upper tongue pinches it in the slot: push the cage in or out to focus, and it stays where you leave it. Too stiff or too loose: print a spare with `cage_pinch` 0.15 or 0.35 |
| Slide switch | Push it up into the top half between the inner wall and the wedge until it clicks past the ridge under it. Its lever goes through the roof slot |
| Lens and LED plugs | Press in from outside. Prise them out for the Sense |
| 16 mm speaker | Snaps into the ear pod's cup past a lip on its front edge |

Wires run along the floor under the amp, under the screw post between the bays, and through the back wall from the OLED. The speaker wires go over the amp, round the far end of the battery under the switch, and out of the notch at the back. `verify.py` checks these runs and the solder-joint room as keep-outs, and `b3d_check.py` (run it with `ring/.venv/bin/python`) checks the assembly again in OpenCascade: each part is held within 0.6 mm in every direction, and each one slides in and out along its way with only the pieces that are already in place.

Print everything **without supports**, in the orientation exported. The spots the overhang check flags are bridges (the roof, the slot ceilings and the screw counterbores), and the P1S bridges them. Supports inside the rail, mirror and amp slots would be very hard to get out.

### Before you wear it around people

- The LED is lit whenever the camera is powered. Do not cover it or remove it.
- Ask before you point it at someone, and do not use it where cameras are not allowed.
- Photos go to the vision service you configure. Do not photograph anything you would not send there.

### Not verified yet

The firmware compiles and the server's tests pass, but none of this has run on hardware, and the real model call has not been made from this repo (there was no API key on the machine it was written on). Expect to adjust: whether the stock camera flex reaches the turret, the speech volume, and how firmly the ear pod presses.

## 12. Show Jarvis 2 on the glasses

The same firmware has a second view for Jarvis 2: a title bar, three lines of text and a status
strip (`14:05 THNK 2`: the time, Jarvis's state, the card number). Jarvis sends the cards (what is next,
tasks, the last reply, which devices are on, notes), the state and alerts. Display only: the glasses
cannot approve or run anything.

**Link.** The glasses' Bluetooth cannot reach the Pi directly, so a page on your phone carries it:
glasses to phone (Bluetooth) to Jarvis (Tailscale). That page is `web/pwa/glasses.html` in the Jarvis 2
repo: open it in **Chrome on Android** or **Bluefy on iPhone** (Safari has no Bluetooth), tap CONNECT
GLASSES, and keep it open while you wear them. Setup, what each card shows and the config:
`~/Desktop/jarvis2/docs/glasses.md`.

**Views.** Ring double tap on the right pad switches teleprompter and Jarvis; in the Jarvis view flick and
twist page through the cards, and a pinch dismisses an alert. From the keyboard, `MODE` does the same.
Every ring gesture is also sent to Jarvis as an event.

**Bench test without the phone.** Over USB serial, send the same lines Jarvis would:

```
J CLOCK 1700000000 480
J STATE thinking
J CARD 0 JARVIS|desk ON. 1 job running
J CARD 1 NEXT|Physics paper 1 at 9am in room 204
J MODE jarvis
J ALERT APPROVE? print the bracket (on phone)
```

You should see the title bar and text on the glass, then the alert for 8 seconds. Send `INFO` for the
mode and card count. `J CARD 1` (no text) clears a card, `J CLEAR` clears all.

**If Jarvis shows "offline" on the page,** its app lock is on and Bluefy cannot scan Face ID. Type
Jarvis's glasses token (`GLASSES_TOKEN` in its `.env`) once into the TOKEN box on the page and tap SAVE;
the page keeps only a key derived from it. Details: `~/Desktop/jarvis2/docs/glasses.md`.

**No glasses needed to try Jarvis's side:** `uv run python scripts/glasses_sim.py` in the Jarvis 2 repo
draws the screen in the terminal.

Not verified on hardware: the link has never run against real glasses.


## Talking to Jarvis (optional)

With `JARVIS <url>` and `TOKEN <token>` set (see `docs/glasses.md` in the jarvis2 repo), a long-press on
the ring's right pad (or `TALK`) records from the Sense board's own microphone (the capture LED is
lit while it is open) and plays Jarvis's answer through the speaker, and `LOOK` asks Jarvis instead of
`server/vision_server.py`. `https://` addresses use the roots in `lyra_roots.h` and sync the clock first.
Compiled only: not yet tried on real glasses.

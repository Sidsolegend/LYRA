# Glasses: bench jig and temple module

`bench_jig.scad` is a small optical rail for finding where the OLED, lens and combiner must sit. `temple_module.scad` is the first draft of the clip-on module built around those numbers. Firmware: `firmware/lyra_glasses/`.

## Optics bench jig

![assembly](renders/assembly.png)

### Print

| Part | STL | Notes |
| --- | --- | --- |
| Rail (lens fixed in it) | `stl/bench_rail.stl` | 1/4"-20 nut pressed in from below for a tripod |
| OLED carriage, 0.42" | `stl/bench_oled_carriage.stl` | |
| OLED carriage, 0.91" | `stl/bench_oled_carriage_091.stl` | top bar is a 29 mm bridge: keep bridging on |
| Combiner carriage | `stl/bench_combiner_carriage.stl` | |
| Combiner holder | `stl/bench_combiner_holder.stl` | |

PETG or PLA, 0.2 mm layers, no supports, every part as exported. Matte black if you have it: shiny plastic near the combiner makes stray reflections.

`print_check.py` flags the roof over each carriage's dovetail channel as a cantilever. It is a 12.4 mm bridge held by both channel walls; the checker only counts a region as a bridge when it is closed on every side, and the channel is open at both ends.

Measure your OLED module first and set `board_w`, `board_h`, `board_t` and `oled_stack_t` (board back to glass front) in the .scad. The scale only reads true if `oled_stack_t` is right.

### Assemble

1. Press the 12 mm lens into the rail, **flat face toward the scale** (the OLED side). The curved side rests on the lip.
2. Slide the OLED carriage on from the scale end and push the module into its pocket, glass toward the lens.
3. Slide the combiner carriage on from the other end, press the holder onto the peg, and stand the combiner in its slot (a cover slip needs a bit of tape).
4. Optional: M3 screws in the 2.6 mm holes lock the carriages.

### Bench test

Flash `lyra_glasses`, power it, and put the jig on a tripod so the combiner is level with your right eye, about 15 mm in front of your glasses. Then over serial:

1. `TEST`: border and centre cross. If the border is cut off, adjust with `OFFSET <x> <y>`.
2. Slide the OLED carriage until the border is sharp while you look at something across the room. **Read the scale.** That is the lens-to-OLED distance for the CAD.
3. If the text reads backwards or upside down, use `MIRROR H 1` / `MIRROR V 1`.
4. Turn the holder until the image sits in the upper outer corner of your view. **Read the angle.**
5. `TEST` again to go back to cues. Check the text in room light and near a window. If it is too faint, switch the cover slip for the beamsplitter.

Write down the OLED module, lens focal length, scale reading and plate type. The scale reading is `focus` in the temple module. Then take the glasses measurements below.

## Temple module (v0 draft)

![module from above](renders/module_top.png)

A clip-on box for the right temple arm. The OLED faces forward. A fold mirror at the front corner turns the light inward along a short arm that crosses in front of the glasses lens. The lens sits in that arm, and the combiner at its end sends the image back through your glasses lens into your pupil. Every dimension marked MEASURE in the .scad is a guess until you measure, so print v0 to check fit and the light path, not to wear.

**Two reflections, so the image is not mirrored.** Send `MIRROR H 0` for the module (the bench jig, with one reflection, needs `MIRROR H 1`).

**Use the f=40 lens in the module.** The arm crossing in front of the lens makes the lens-to-eye path long, and that path limits how much of the screen you can see. `openscad` prints it when the file renders (default measurements):

| Lens | `focus` | You see | Screen width | Result |
| --- | --- | --- | --- | --- |
| f=25 | 23 | 16 deg | 21 deg | edges of each line cut off |
| f=40 | 38 | 23 deg | 13 deg | whole screen, with room to spare |

The f=40 text is smaller but fully visible, and the spare angle makes alignment forgiving.

### Measure (sets the MEASURE parameters)

| Parameter | How |
| --- | --- |
| `arm_t`, `arm_h` | Calipers on the temple arm, 10 mm behind the hinge |
| `hinge_to_lens_front` | Hinge pin to the front face of the lens, along the arm |
| `end_out` | How far the hinge / end piece sticks out past the arm's outer face |
| `pupil_in` | Half the distance across both arms' outer faces, minus your right monocular PD (on your prescription, or half the total PD) |
| `pupil_down` | Wear the glasses, look straight into a mirror, dot the lens over your pupil with a marker: hinge centre height to the dot |
| `eye_relief` | Lens front face to the eye; about 14 mm (12 mm vertex distance plus the lens) |
| `focus` | Bench jig scale reading with the lens you'll use |

`image_out` / `image_up` (default 10 deg each) place the text; the combiner's position and tilt are computed from them and your pupil.

### Print

| Part | STL | Notes |
| --- | --- | --- |
| Top half | `stl/temple_top_print.stl` | split face down |
| Bottom half | `stl/temple_bottom_print.stl` | split face down |
| Combiner holders | `stl/temple_comb_print.stl` | two flat slabs, slots up; reprint them to change the angle |

No supports. `print_check.py` flags the roofs of the optics channels, the battery and XIAO bays, and the combiner-holder slots. All of them are bridges across their width (12.4 mm at most, 20 mm for the holder slots), reported as cantilevers because the checker counts open-ended tunnels that way.

### Assemble

1. Bottom half: drop in the 12 mm lens (flat face toward the fold), the fold mirror (14 x 12 mm first-surface mirror, cut down, coated face toward the OLED) and the OLED module (glass forward), and wire the OLED through the back wall.
2. Battery and XIAO in their bays, USB-C to the back opening.
3. Close with the top half: 2 x M2 x 10 from the top (front corner, behind the OLED), 1 x M2 x 8 from below (between battery and XIAO).
4. Push the combiner into the two holder slabs, then plug the slabs into the slots at the arm end.
5. Snap the module onto the temple arm from above.

### New parts for the module

- 15 x 15 mm first-surface mirror (cut to 14 x 12): a normal back-silvered mirror gives a double image.
- f=40 mm, 12 mm plano-convex lens (you have one from the bench kit).
- 401530-size LiPo (about 4 x 15 x 30 mm, 150 mAh): about 3.5 h at the glasses' roughly 40 mA. The XIAO sets the module height either way.
- M2 screws: 2 x 10 mm, 1 x 8 mm.

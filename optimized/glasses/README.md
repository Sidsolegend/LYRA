# Glasses: optics bench jig

`bench_jig.scad` is a small optical rail for finding where the OLED, lens and combiner must sit before the temple module is designed. Firmware: `firmware/lyra_glasses/`.

![assembly](renders/assembly.png)

## Print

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

## Assemble

1. Press the 12 mm lens into the rail, **flat face toward the scale** (the OLED side). The curved side rests on the lip.
2. Slide the OLED carriage on from the scale end and push the module into its pocket, glass toward the lens.
3. Slide the combiner carriage on from the other end, press the holder onto the peg, and stand the combiner in its slot (a cover slip needs a bit of tape).
4. Optional: M3 screws in the 2.6 mm holes lock the carriages.

## Bench test

Flash `lyra_glasses`, power it, and put the jig on a tripod so the combiner is level with your right eye, about 15 mm in front of your glasses. Then over serial:

1. `TEST`: border and centre cross. If the border is cut off, adjust with `OFFSET <x> <y>`.
2. Slide the OLED carriage until the border is sharp while you look at something across the room. **Read the scale.** That is the lens-to-OLED distance for the CAD.
3. If the text reads backwards or upside down, use `MIRROR H 1` / `MIRROR V 1`.
4. Turn the holder until the image sits in the upper outer corner of your view. **Read the angle.**
5. `TEST` again to go back to cues. Check the text in room light and near a window. If it is too faint, switch the cover slip for the beamsplitter.

Write down: OLED module, lens focal length, scale reading, combiner angle and plate type, plus your glasses' arm width/thickness and the hinge to upper-outer-lens-corner distance. Those numbers drive the temple module CAD.

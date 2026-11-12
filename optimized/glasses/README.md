# LYRA glasses

A clip-on teleprompter for your own glasses, driven by the LYRA ring: a flick shows the next cue, a twist goes back, a pinch blanks the screen. **[BUILD.md](BUILD.md) is the step-by-step guide**, from the parts order to presenting with it. This page is the map.

![module from outside](renders/module_outside.png)

## What is here

| File | What it is |
| --- | --- |
| [BUILD.md](BUILD.md) | The whole build: buy, print, wire, flash, bench-test, measure, assemble, align, use |
| [wiring.svg](wiring.svg) | Wiring diagram: OLED, XIAO, switch, battery |
| `bench_jig.scad`, `stl/bench_*.stl` | Optics bench jig: finds the focus distance before anything is built around it |
| `temple_module.scad`, `stl/temple_*.stl` | The module: housing (top + bottom), cage, and fit coupons |
| `verify.py` | Exports the module STLs and runs every fit check |
| `example_talk.txt` | A sample script in the glasses' format |
| `../firmware/lyra_glasses/` | Firmware (XIAO ESP32-S3) |
| `../firmware/tools/glasses_preview.py` | Shows a script exactly as the glasses will wrap it, no hardware needed |
| `../firmware/tools/glasses_send_script.py` | Sends a script to the glasses over USB |
| `../tests/test_glasses_cues.py` | Tests for the script parser the firmware uses |

## How it works

![module from above](renders/module_top.png)

Seen from above: the housing (green) sits on the outside of the right temple arm. Inside it the OLED faces forward and a fold mirror at the front corner turns the light inward. The cage (yellow) crosses in front of your glasses lens: it carries the 12 mm lens, which makes the light parallel so the text looks far away, and the combiner, a half-mirror that sends the image back through your glasses lens into your pupil (the grey ball) while you still see the room through it. Your prescription corrects the text the same way it corrects the room.

Two reflections cancel, so the module needs `MIRROR H 0`. The bench jig has one reflection and needs `MIRROR H 1`.

## Status

Everything here compiles, renders and passes its checks. Nothing has been built or worn yet, so the first prints are for finding what is wrong.

- Firmware: compiles for both OLED sizes; the script parser has 15 host tests.
- Bench jig: five parts, all single closed solids.
- Module: `verify.py` exports six parts and confirms, for four different sets of glasses measurements, that printed plastic does not intersect the bought parts, your frame, or the light path.
- Every dimension marked MEASURE in `temple_module.scad` is a guess until you measure your glasses.

Not built: the camera / vision version, sending scripts from the phone, and a battery gauge.

## Checks

```bash
python3 verify.py
```

```bash
python3 -m pytest ../tests/test_glasses_cues.py -q
```

`print_check.py` (in the CANIS repo) flags some roofs in these parts as cantilevers: the light channel, the bays, the rail slots and the jig's dovetail channels. They are bridges held on both sides, 15 mm at most; the checker only counts a region as a bridge when it is closed on every side, and these are open at one end.
